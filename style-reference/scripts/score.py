"""量化结果图的风格接近度与原图结构保真。"""

import argparse
import sys
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage, stats
from scipy.stats import rankdata

from style_common import load_image, srgb_to_lab
from style_metrics import compute_metrics


def _image(value):
    """把 PIL 图像或 RGB 数组统一为 RGB 图像。"""
    if isinstance(value, Image.Image):
        return value.convert("RGB")
    array = np.asarray(value)
    if array.ndim != 3 or array.shape[-1] != 3:
        raise ValueError("输入必须是 RGB 图像")
    return Image.fromarray(np.asarray(array, dtype=np.uint8), "RGB")


def _metric_vector(metrics):
    """按固定量纲提取十三个风格指标。"""
    return np.array([
        metrics["luminance"]["p05"] / 100,
        metrics["luminance"]["p50"] / 100,
        metrics["luminance"]["p95"] / 100,
        metrics["contrast"]["rms"] / 50,
        metrics["saturation"]["mean"] / 50,
        metrics["saturation"]["colorfulness"] / 100,
        metrics["temperature"]["a_mean"] / 30,
        metrics["temperature"]["b_mean"] / 30,
        metrics["split_tone"]["shadow_a"] / 30,
        metrics["split_tone"]["shadow_b"] / 30,
        metrics["split_tone"]["highlight_a"] / 30,
        metrics["split_tone"]["highlight_b"] / 30,
        metrics["vignette"],
        metrics["grain"] / 20,
    ], dtype=np.float64)


def _tonal_vector(metrics):
    """提取亮度、对比度和饱和度的七维影调向量。"""
    return np.array([
        metrics["luminance"]["p05"] / 100,
        metrics["luminance"]["p50"] / 100,
        metrics["luminance"]["p95"] / 100,
        metrics["contrast"]["rms"] / 50,
        metrics["contrast"]["range"] / 100,
        metrics["saturation"]["mean"] / 50,
        metrics["saturation"]["colorfulness"] / 100,
    ], dtype=np.float64)


def _tonal_distance(first, second):
    return float(np.linalg.norm(first - second) / math.sqrt(len(first)))


def _hue_shift(source, result):
    """按双方较低色度加权计算有效彩色像素的环绕色相差。"""
    if result.size != source.size:
        result = result.resize(source.size, Image.Resampling.LANCZOS)
    ratio = 256 / min(source.size)
    size = tuple(max(1, round(side * ratio)) for side in source.size)
    if source.size != size:
        source = source.resize(size, Image.Resampling.LANCZOS)
        result = result.resize(size, Image.Resampling.LANCZOS)
    source_lab = srgb_to_lab(np.asarray(source))
    result_lab = srgb_to_lab(np.asarray(result))
    source_chroma = np.hypot(source_lab[..., 1], source_lab[..., 2])
    result_chroma = np.hypot(result_lab[..., 1], result_lab[..., 2])
    valid = (source_chroma > 10) & (result_chroma > 10)
    if not np.any(valid):
        return 0.0, 0.0
    source_hue = np.degrees(np.arctan2(source_lab[..., 2], source_lab[..., 1]))
    result_hue = np.degrees(np.arctan2(result_lab[..., 2], result_lab[..., 1]))
    difference = np.abs((result_hue - source_hue + 180) % 360 - 180)
    weight = np.minimum(source_chroma[valid], result_chroma[valid])
    return float(np.average(difference[valid], weights=weight)), float(np.mean(valid))


def _sample_lab(image):
    """缩至长边 256 后，用固定种子取至多两万像素。"""
    ratio = 256 / max(image.size)
    size = tuple(max(1, round(side * ratio)) for side in image.size)
    if image.size != size:
        image = image.resize(size, Image.Resampling.LANCZOS)
    points = srgb_to_lab(np.asarray(image)).reshape(-1, 3)
    if len(points) > 20000:
        indices = np.random.default_rng(0).choice(len(points), 20000, replace=False)
        points = points[indices]
    return points


def _color_distance(first, second):
    """用固定的 64 个 Lab 投影方向计算 sliced Wasserstein-1。"""
    directions = np.random.default_rng(0).normal(size=(64, 3))
    directions /= np.linalg.norm(directions, axis=1)[:, None]
    projected_first = _sample_lab(first) @ directions.T
    projected_second = _sample_lab(second) @ directions.T
    distances = [
        stats.wasserstein_distance(projected_first[:, index], projected_second[:, index])
        for index in range(64)
    ]
    return float(np.mean(distances) / 100)


def _style_distance(first, second, first_vector, second_vector):
    """等权合并归一化指标距离和颜色分布距离。"""
    metric_distance = float(np.linalg.norm(first_vector - second_vector) / math.sqrt(len(first_vector)))
    return 0.5 * metric_distance + 0.5 * _color_distance(first, second)


def _structure_images(source, result):
    """先对齐原图尺寸，再把两张图统一到短边 256，返回秩化后的 L*。"""
    if result.size != source.size:
        result = result.resize(source.size, Image.Resampling.LANCZOS)
    ratio = 256 / min(source.size)
    size = tuple(max(1, round(side * ratio)) for side in source.size)
    if source.size != size:
        source = source.resize(size, Image.Resampling.LANCZOS)
        result = result.resize(size, Image.Resampling.LANCZOS)
    return (_rank_light(srgb_to_lab(np.asarray(source))[..., 0]),
            _rank_light(srgb_to_lab(np.asarray(result))[..., 0]))


def _rank_light(light):
    """把 L* 换成百分位秩（0..100，并列取平均）：单调调色曲线不再被算作结构变化，
    而位移、换图、模糊、高光压死等真实结构损伤仍会拉低 SSIM 与边缘 F1。"""
    ranks = rankdata(light.ravel(), method="average").reshape(light.shape)
    return (ranks - 0.5) / light.size * 100


def _ssim(first, second):
    """对分别标准化的 L* 图计算高斯窗平均 SSIM。"""
    first = (first - first.mean()) / max(float(first.std()), 1e-12)
    second = (second - second.mean()) / max(float(second.std()), 1e-12)
    dynamic_range = max(float(first.max()), float(second.max())) - min(float(first.min()), float(second.min()))
    c1 = (0.01 * dynamic_range) ** 2
    c2 = (0.03 * dynamic_range) ** 2
    mean_first = ndimage.gaussian_filter(first, 1.5, mode="reflect")
    mean_second = ndimage.gaussian_filter(second, 1.5, mode="reflect")
    var_first = ndimage.gaussian_filter(first * first, 1.5, mode="reflect") - mean_first ** 2
    var_second = ndimage.gaussian_filter(second * second, 1.5, mode="reflect") - mean_second ** 2
    covariance = ndimage.gaussian_filter(first * second, 1.5, mode="reflect") - mean_first * mean_second
    numerator = (2 * mean_first * mean_second + c1) * (2 * covariance + c2)
    denominator = (mean_first ** 2 + mean_second ** 2 + c1) * (var_first + var_second + c2)
    return float(np.mean(np.divide(numerator, denominator, out=np.ones_like(numerator), where=denominator != 0)))


def _edges(light):
    """用 Sobel 幅值准确选择最高的百分之十像素。"""
    magnitude = np.hypot(ndimage.sobel(light, axis=0, mode="reflect"),
                         ndimage.sobel(light, axis=1, mode="reflect"))
    count = max(1, math.ceil(magnitude.size * 0.1))
    indices = np.argpartition(magnitude.ravel(), -count)[-count:]
    mask = np.zeros(magnitude.size, dtype=bool)
    mask[indices] = True
    return mask.reshape(magnitude.shape)


def _edge_scores(source_light, result_light):
    """在两像素容差内计算边缘精确率、召回率和 F1。"""
    source_edges, result_edges = _edges(source_light), _edges(result_light)
    footprint = np.ones((3, 3), dtype=bool)
    source_near = ndimage.binary_dilation(source_edges, structure=footprint, iterations=2)
    result_near = ndimage.binary_dilation(result_edges, structure=footprint, iterations=2)
    precision = float(np.mean(source_near[result_edges]))
    recall = float(np.mean(result_near[source_edges]))
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return precision, recall, f1


def _layout_edges(image, size, quantile):
    """在粗尺度上取最强的一部分边缘，忽略细碎纹理。"""
    light = srgb_to_lab(np.asarray(image.resize(size, Image.Resampling.LANCZOS)))[..., 0]
    light = ndimage.gaussian_filter(light, 1.0)
    magnitude = np.hypot(ndimage.sobel(light, 0), ndimage.sobel(light, 1))
    return magnitude >= np.quantile(magnitude, 1 - quantile)


def _layout_recall(source, result):
    """原图主要轮廓在结果中的召回率，扣除风格纹理造成的偶然命中（翻转结果作基线）。"""
    result = result.resize(source.size, Image.Resampling.LANCZOS)
    scale = 128 / min(source.size)
    size = (max(1, round(source.width * scale)), max(1, round(source.height * scale)))
    source_edges = _layout_edges(source, size, 0.10)
    if not source_edges.any():
        return 1.0

    def recall(candidate):
        near = ndimage.binary_dilation(_layout_edges(candidate, size, 0.30), iterations=3)
        return float((source_edges & near).sum() / source_edges.sum())

    actual = recall(result)
    baseline = float(np.mean([recall(result.transpose(Image.Transpose.FLIP_LEFT_RIGHT)),
                              recall(result.transpose(Image.Transpose.FLIP_TOP_BOTTOM)),
                              recall(result.rotate(180))]))
    if baseline >= 1:
        return 0.0
    return (actual - baseline) / (1 - baseline)


LAYOUT_INSETS = (0.0, 0.02, 0.04, 0.06, 0.08, 0.10)


def _layout_recall_inset(source, result):
    """画风级常给整张图加一圈画框，把内容往里缩。按画框宽度 0–10% 往里裁一圈再比，取最高的一档。
    2026-12-21 实测：14 张真实正例 0.47–0.99，10 组张冠李戴 ≤0.27（构图几乎相同的两张镜子自拍 0.40）。"""
    best, best_inset = None, 0.0
    for inset in LAYOUT_INSETS:
        width, height = result.size
        candidate = result.crop((round(width * inset), round(height * inset),
                                 round(width * (1 - inset)), round(height * (1 - inset))))
        value = _layout_recall(source, candidate)
        if best is None or value > best:
            best, best_inset = value, inset
    return best, best_inset


def _clipped_increase(source, result):
    """结果相对原图新增的死黑/死白像素比例。"""
    def clipped(image):
        array = np.asarray(image.resize((256, max(1, round(256 * image.height / image.width)))))
        return float(np.mean(np.any((array <= 2) | (array >= 253), axis=-1)))
    return clipped(result) - clipped(source)


def _thresholds(value):
    """读取默认阈值、传入字典或指定 JSON 文件。"""
    if value is None:
        value = Path(__file__).with_name("thresholds.json")
    if isinstance(value, (str, Path)):
        return json.loads(Path(value).read_text(encoding="utf-8"))
    return value


def score(source_rgb, reference_rgb, result_rgb, tier="render", thresholds=None):
    """返回风格距离、结构分数及指定档位的阈值判定。"""
    limits = _thresholds(thresholds)
    if tier not in ("tone", "render"):
        raise ValueError("tier 必须是 tone 或 render")
    source = _image(source_rgb)
    reference = _image(reference_rgb)
    result = _image(result_rgb)
    source_metrics = compute_metrics(source)
    reference_metrics = compute_metrics(reference)
    result_metrics = compute_metrics(result)
    source_vector = _metric_vector(source_metrics)
    reference_vector = _metric_vector(reference_metrics)
    result_vector = _metric_vector(result_metrics)
    distance_source = _style_distance(source, reference, source_vector, reference_vector)
    distance_result = _style_distance(result, reference, result_vector, reference_vector)
    improvement = (1 - distance_result / distance_source) if distance_source else (1.0 if distance_result == 0 else 0.0)
    reference_tonal = _tonal_vector(reference_metrics)
    tonal_source = _tonal_distance(_tonal_vector(source_metrics), reference_tonal)
    tonal_result = _tonal_distance(_tonal_vector(result_metrics), reference_tonal)
    tonal_improvement = (1 - tonal_result / tonal_source) if tonal_source else (1.0 if tonal_result == 0 else 0.0)
    hue_shift, hue_pixels = _hue_shift(source, result)
    source_light, result_light = _structure_images(source, result)
    ssim = _ssim(source_light, result_light)
    precision, recall, f1 = _edge_scores(source_light, result_light)
    layout_recall, layout_inset = _layout_recall_inset(source, result)
    clipped = _clipped_increase(source, result)
    values = {"improvement": round(float(improvement), 4),
              "tonal_improvement": round(float(tonal_improvement), 4),
              "ssim": round(float(ssim), 4),
              "edge_f1": round(float(f1), 4),
              "hue_shift_deg": round(float(hue_shift), 4),
              "layout_recall": round(float(layout_recall), 4)}
    names = {"improvement": "风格改善", "tonal_improvement": "影调改善",
             "ssim": "结构相似度", "edge_f1": "边缘 F1", "hue_shift_deg": "色相偏移",
             "layout_recall": "轮廓召回"}
    failed = [f"{names[name]} {values[name]:.4f} 低于阈值 {limits[tier][name + '_min']:.4f}"
              for name in values if name + "_min" in limits[tier]
              and values[name] < limits[tier][name + "_min"]]
    failed.extend(f"{names[name]} {values[name]:.4f} 高于阈值 {limits[tier][name + '_max']:.4f}"
                  for name in values if name + "_max" in limits[tier]
                  and values[name] > limits[tier][name + "_max"])
    warnings = []
    if clipped > limits.get("clipped_increase_warn", 0.05):
        warnings.append(f"新增死黑/死白像素 {clipped:.1%}，检查暗部与高光细节是否丢失")
    return {
        "style": {"distance_result_to_reference": round(distance_result, 4),
                  "distance_source_to_reference": round(distance_source, 4),
                  "improvement": values["improvement"],
                  "tonal_distance_result_to_reference": round(tonal_result, 4),
                  "tonal_distance_source_to_reference": round(tonal_source, 4),
                  "tonal_improvement": values["tonal_improvement"]},
        "color": {"hue_shift_deg": values["hue_shift_deg"],
                  "hue_pixels": round(hue_pixels, 4)},
        "structure": {"ssim": values["ssim"],
                      "edge_precision": round(precision, 4),
                      "edge_recall": round(recall, 4),
                      "edge_f1": values["edge_f1"],
                      "layout_recall": values["layout_recall"],
                      "layout_inset": layout_inset,
                      "clipped_increase": round(clipped, 4)},
        "verdict": {"tier": tier, "pass": not failed, "failed": failed, "warnings": warnings},
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    """解析路径、输出稳定 JSON，并可同时写入结果文件。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--result", required=True)
    parser.add_argument("--tier", choices=("tone", "render"), default="render")
    parser.add_argument("--thresholds", default=str(Path(__file__).with_name("thresholds.json")))
    parser.add_argument("--json-out")
    args = parser.parse_args()
    source, _ = load_image(args.source)
    reference, _ = load_image(args.reference)
    result, _ = load_image(args.result)
    output = json.dumps(score(source, reference, result, args.tier, args.thresholds), ensure_ascii=False)
    print(output)
    if args.json_out:
        Path(args.json_out).write_text(output + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
