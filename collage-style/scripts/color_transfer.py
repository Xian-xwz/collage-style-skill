"""在 Lab 空间迁移颜色，并可导出三维 .cube LUT。"""

import argparse
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter1d

from style_common import lab_to_srgb, load_image, srgb_to_lab


def _as_rgb(image):
    if isinstance(image, Image.Image):
        return np.asarray(image.convert("RGB"), dtype=np.uint8)
    array = np.asarray(image)
    if array.ndim != 3 or array.shape[-1] != 3:
        raise ValueError("输入必须是 RGB 图像")
    return array


def _histogram_map(source, reference):
    # 固定 Lab 量程保证源图、对标图及 LUT 网格使用同一映射。
    bounds = [(0, 100), (-128, 128), (-128, 128)]
    maps = []
    for channel, (minimum, maximum) in enumerate(bounds):
        edges = np.linspace(minimum, maximum, 1025)
        src_hist, _ = np.histogram(source[..., channel], bins=edges)
        ref_hist, _ = np.histogram(reference[..., channel], bins=edges)
        # 平滑离散像素造成的 CDF 台阶，使 33 点 LUT 可重现同一映射。
        src_density = gaussian_filter1d(src_hist.astype(np.float64), 24)
        ref_density = gaussian_filter1d(ref_hist.astype(np.float64), 24)
        src_cdf = np.cumsum(src_density) / src_density.sum()
        ref_cdf = np.cumsum(ref_density) / ref_density.sum()
        centers = (edges[:-1] + edges[1:]) / 2
        # 同一个累计概率只保留首次出现的位置，供逆 CDF 插值。
        unique_cdf, indices = np.unique(ref_cdf, return_index=True)
        values = np.interp(src_cdf, unique_cdf, centers[indices])
        maps.append((centers, values))
    return maps


TONAL_KNOTS = np.array([0, 0.02, 0.1, 0.25, 0.5, 0.75, 0.9, 0.98, 1.0])
TONAL_SLOPE_RANGE = (0.5, 2.0)
TONAL_MEDIAN_SHIFT_MAX = 20.0
TONAL_CHROMA_RANGE = (0.4, 1.8)
# 整体冷暖：只取对标“灰白处”的偏色，最多 6（a*b* 平面），越鲜艳的颜色带得越少。
# 用户 2026-12-20 定：允许整体偏暖偏冷，物体本身的颜色不变。
TONAL_CAST_MAX = 6.0
TONAL_CAST_NEUTRAL_CHROMA = 12.0
TONAL_CAST_FADE_CHROMA = 20.0


def _neutral_cast(lab):
    """估计画面的整体偏色：近中性（低色度）且不过暗过亮的像素的平均 a*、b*。"""
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    light = lab[..., 0]
    weight = np.exp(-(chroma / TONAL_CAST_NEUTRAL_CHROMA) ** 2) * ((light > 15) & (light < 95))
    total = float(weight.sum())
    if total <= 1e-9:
        return np.zeros(2)
    return np.array([float((lab[..., 1] * weight).sum()), float((lab[..., 2] * weight).sum())]) / total


def _cast_shift(source_lab, reference_lab):
    """对标与原图的偏色差，模长限在 TONAL_CAST_MAX 以内。"""
    shift = _neutral_cast(reference_lab) - _neutral_cast(source_lab)
    size = float(np.hypot(*shift))
    if size > TONAL_CAST_MAX and size > 0:
        shift = shift * (TONAL_CAST_MAX / size)
    return shift


def _tonal_curve(source_light, reference_light):
    """在少数分位点上把原图亮度对到对标，限斜率、限中间调平移，返回单调分段直线曲线。"""
    xs = np.quantile(source_light, TONAL_KNOTS)
    ys = np.quantile(reference_light, TONAL_KNOTS)
    xs, index = np.unique(xs, return_index=True)
    ys = ys[index]
    if xs.size < 2:
        return lambda light: np.asarray(light, dtype=np.float64)
    slopes = np.clip(np.diff(ys) / np.maximum(np.diff(xs), 1e-6), *TONAL_SLOPE_RANGE)
    curve = np.concatenate(([0.0], np.cumsum(slopes * np.diff(xs))))
    median = float(np.quantile(source_light, 0.5))
    target = median + np.clip(float(np.quantile(reference_light, 0.5)) - median,
                              -TONAL_MEDIAN_SHIFT_MAX, TONAL_MEDIAN_SHIFT_MAX)
    curve = curve - np.interp(median, xs, curve) + target
    # 平移后越出 0..100 就整体收回，宁可少平移也不截平（截平就是暗部压死、高光冲白）。
    if curve.max() > 100:
        curve = curve - (curve.max() - 100)
    if curve.min() < 0:
        curve = curve - curve.min()
    if curve.max() > 100:
        curve = curve * (100 / curve.max())
    # 分位范围以外按斜率 1 延伸到 0 与 100，并截在域内，保证曲线覆盖整个 L* 域（LUT 需要）。
    if xs[0] > 0:
        xs, curve = np.concatenate(([0.0], xs)), np.concatenate(([max(curve[0] - xs[0], 0.0)], curve))
    if xs[-1] < 100:
        xs, curve = np.concatenate((xs, [100.0])), np.concatenate((curve, [min(curve[-1] + 100 - xs[-1], 100.0)]))
    # 分段直线：斜率严格落在限定范围内，不会像样条那样在段间过冲。
    return lambda light: np.interp(light, xs, curve)


def _build_transform(source_lab, reference_lab, method, strength):
    if method == "tonal":
        # 只参照对标的几个关键亮度点，并限制每段拉伸幅度与中间调平移量：
        # 亮度分布很大程度由画面内容决定（大片白墙、大片暗叶），整段硬套会把暗部压死、亮部冲白。
        # 色度等比缩放以保留原图色相角。参数 2026-12-20 用 3 组真实照片看图选定。
        light_curve = _tonal_curve(source_lab[..., 0], reference_lab[..., 0])
        source_chroma = np.hypot(source_lab[..., 1], source_lab[..., 2]).mean()
        reference_chroma = np.hypot(reference_lab[..., 1], reference_lab[..., 2]).mean()
        chroma_scale = 1.0 if source_chroma < 1 else np.clip(
            reference_chroma / source_chroma, TONAL_CHROMA_RANGE[0], TONAL_CHROMA_RANGE[1])
        effective_scale = 1 + strength * (chroma_scale - 1)
        cast = strength * _cast_shift(source_lab, reference_lab)

        def transform(lab):
            result = np.empty_like(lab, dtype=np.float64)
            light = lab[..., 0]
            mapped = np.clip(light_curve(np.clip(light, 0, 100)), 0, 100)
            result[..., 0] = light + strength * (mapped - light)
            result[..., 1:] = lab[..., 1:] * effective_scale
            # 灰白处带满偏色，原色度 20 处带一半，越鲜艳越少：整体有冷暖，物体颜色不变。
            # 按调整前的色度算，鲜艳物体不会因为先被降了饱和而多染偏色。
            chroma = np.hypot(lab[..., 1], lab[..., 2])
            fade = 1 / (1 + (chroma / TONAL_CAST_FADE_CHROMA) ** 4)
            result[..., 1] += fade * cast[0]
            result[..., 2] += fade * cast[1]
            return result
    elif method == "reinhard":
        source_mean = source_lab.reshape(-1, 3).mean(axis=0)
        source_std = source_lab.reshape(-1, 3).std(axis=0)
        reference_mean = reference_lab.reshape(-1, 3).mean(axis=0)
        reference_std = reference_lab.reshape(-1, 3).std(axis=0)

        def transform(lab):
            matched = (lab - source_mean) * (reference_std / np.maximum(source_std, 1e-8)) + reference_mean
            return lab + strength * (matched - lab)
    elif method == "histogram":
        maps = _histogram_map(source_lab, reference_lab)

        def transform(lab):
            matched = np.empty_like(lab, dtype=np.float64)
            for channel, (centers, values) in enumerate(maps):
                matched[..., channel] = np.interp(lab[..., channel], centers, values)
            return lab + strength * (matched - lab)
    else:
        raise ValueError("method 必须是 tonal、reinhard 或 histogram")
    return transform


def _result(lab):
    return np.clip(np.rint(lab_to_srgb(lab)), 0, 255).astype(np.uint8)


def transfer(src_rgb, ref_rgb, method="tonal", strength=1.0):
    """返回与源图同尺寸的 RGB uint8 数组。"""
    if not 0 <= strength <= 1:
        raise ValueError("strength 必须在 0..1 之间")
    source = _as_rgb(src_rgb)
    reference = _as_rgb(ref_rgb)
    if strength == 0:
        return source.copy()
    source_lab = srgb_to_lab(source)
    reference_lab = srgb_to_lab(reference)
    transform = _build_transform(source_lab, reference_lab, method, strength)
    return _result(transform(source_lab))


def _write_cube(path, source, reference, method, strength, size):
    if size < 2:
        raise ValueError("lut-size 必须至少为 2")
    source_lab, reference_lab = srgb_to_lab(source), srgb_to_lab(reference)
    transform = _build_transform(source_lab, reference_lab, method, strength)
    levels = np.linspace(0, 255, size)
    blue, green, red = np.meshgrid(levels, levels, levels, indexing="ij")
    grid = np.stack((red, green, blue), axis=-1).reshape(-1, 3)
    mapped = np.clip(lab_to_srgb(transform(srgb_to_lab(grid))) / 255, 0, 1)
    with Path(path).open("w", encoding="utf-8", newline="\n") as output:
        output.write('TITLE "style-reference color transfer"\n')
        output.write(f"LUT_3D_SIZE {size}\nDOMAIN_MIN 0.0 0.0 0.0\nDOMAIN_MAX 1.0 1.0 1.0\n")
        for row in mapped:
            output.write(f"{row[0]:.8f} {row[1]:.8f} {row[2]:.8f}\n")


def apply_cube(image, cube_path):
    """用三线性插值将 .cube 文件应用到 RGB 图像，返回 uint8 数组。"""
    size = None
    rows = []
    with Path(cube_path).open("r", encoding="utf-8") as cube:
        for raw in cube:
            line = raw.strip()
            if not line or line.startswith("#") or line.startswith(("TITLE", "DOMAIN_")):
                continue
            if line.startswith("LUT_3D_SIZE"):
                size = int(line.split()[1])
            else:
                rows.append([float(part) for part in line.split()])
    if size is None or len(rows) != size ** 3:
        raise ValueError("无效的 3D LUT")
    table = np.asarray(rows, dtype=np.float64).reshape(size, size, size, 3)
    source = _as_rgb(image).astype(np.float64)
    position = source * ((size - 1) / 255)
    lower = np.floor(position).astype(np.intp)
    upper = np.minimum(lower + 1, size - 1)
    fraction = position - lower
    output = np.zeros_like(source)
    for bz in (0, 1):
        b = upper[..., 2] if bz else lower[..., 2]
        bw = fraction[..., 2] if bz else 1 - fraction[..., 2]
        for gy in (0, 1):
            g = upper[..., 1] if gy else lower[..., 1]
            gw = fraction[..., 1] if gy else 1 - fraction[..., 1]
            for rx in (0, 1):
                r = upper[..., 0] if rx else lower[..., 0]
                rw = fraction[..., 0] if rx else 1 - fraction[..., 0]
                output += table[b, g, r] * (bw * gw * rw)[..., None]
    return np.clip(np.rint(output * 255), 0, 255).astype(np.uint8)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--method", choices=("tonal", "reinhard", "histogram"), default="tonal")
    parser.add_argument("--strength", type=float, default=1.0)
    parser.add_argument("--lut-out")
    parser.add_argument("--lut-size", type=int, default=33)
    args = parser.parse_args()
    source, alpha = load_image(args.source)
    reference, _ = load_image(args.reference)
    source_rgb = np.asarray(source)
    reference_rgb = np.asarray(reference)
    result = Image.fromarray(transfer(source_rgb, reference_rgb, args.method, args.strength))
    if alpha is not None:
        result.putalpha(alpha)
    result.save(args.out)
    if args.lut_out:
        _write_cube(args.lut_out, source_rgb, reference_rgb,
                    args.method, args.strength, args.lut_size)


if __name__ == "__main__":
    main()
