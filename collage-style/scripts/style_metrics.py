"""提取可重复的图像风格指标。"""

import argparse
import sys
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

from style_common import analysis_image, lab_to_srgb, load_image, srgb_to_lab


def _round(value):
    return round(float(value), 4)


def _distances(points, centers):
    # 小批量计算，避免整张图与全部中心的三维临时数组常驻内存。
    return np.sum((points[:, None, :] - centers[None, :, :]) ** 2, axis=2)


def _palette(lab, k):
    points = lab.reshape(-1, 3)
    if k < 1:
        raise ValueError("palette-k 必须大于 0")
    rng = np.random.default_rng(0)
    count = min(len(points), 12000)
    sample = points[rng.choice(len(points), count, replace=False)]
    k = min(k, count)
    centers = np.empty((k, 3), dtype=np.float64)
    centers[0] = sample[rng.integers(count)]
    nearest = np.sum((sample - centers[0]) ** 2, axis=1)
    for index in range(1, k):
        total = nearest.sum()
        chosen = rng.choice(count, p=nearest / total) if total > 0 else 0
        centers[index] = sample[chosen]
        nearest = np.minimum(nearest, np.sum((sample - centers[index]) ** 2, axis=1))

    for _ in range(50):
        distances = _distances(sample, centers)
        labels = np.argmin(distances, axis=1)
        updated = centers.copy()
        for index in range(k):
            members = sample[labels == index]
            if len(members):
                updated[index] = members.mean(axis=0)
        if np.max(np.abs(updated - centers)) < 1e-5:
            centers = updated
            break
        centers = updated

    counts = np.zeros(k, dtype=np.int64)
    for start in range(0, len(points), 65536):
        labels = np.argmin(_distances(points[start:start + 65536], centers), axis=1)
        counts += np.bincount(labels, minlength=k)
    order = np.argsort(-counts, kind="stable")
    result = []
    for index in order:
        rgb = np.clip(np.rint(lab_to_srgb(centers[index])), 0, 255).astype(np.uint8)
        result.append({"hex": "#{:02X}{:02X}{:02X}".format(*rgb),
                       "lab": [_round(v) for v in centers[index]],
                       "weight": _round(counts[index] / len(points))})
    return result


def compute_metrics(img, palette_k=6):
    """接受 PIL 图像或 RGB 数组，返回指定的风格指标字典。"""
    if not isinstance(img, Image.Image):
        img = Image.fromarray(np.asarray(img, dtype=np.uint8)).convert("RGB")
    if img.mode != "RGB":
        img = img.convert("RGB")
    analysed, original_size = analysis_image(img)
    rgb = np.asarray(analysed, dtype=np.float64)
    lab = srgb_to_lab(rgb)
    light = lab[..., 0]
    aa = lab[..., 1]
    bb = lab[..., 2]
    chroma = np.hypot(aa, bb)
    p05, p20, p50, p80, p95 = np.percentile(light, [5, 20, 50, 80, 95])
    shadow = light <= p20
    highlight = light >= p80

    red, green, blue = np.moveaxis(rgb, -1, 0)
    rg = red - green
    yb = (red + green) / 2 - blue
    colorfulness = np.hypot(rg.std(), yb.std()) + 0.3 * np.hypot(rg.mean(), yb.mean())

    gray = 0.299 * red + 0.587 * green + 0.114 * blue
    laplace = ndimage.laplace(gray, mode="reflect")
    sobel_x = ndimage.sobel(gray, axis=1, mode="reflect")
    sobel_y = ndimage.sobel(gray, axis=0, mode="reflect")
    gradient = np.hypot(sobel_x, sobel_y)
    residual = gray - ndimage.median_filter(gray, size=3, mode="reflect")
    flat = gradient < np.median(gradient)
    if not np.any(flat):
        flat = gradient <= np.median(gradient)

    height, width = light.shape
    corner_w, corner_h = max(1, round(width * 0.15)), max(1, round(height * 0.15))
    corners = np.concatenate([
        light[:corner_h, :corner_w].ravel(),
        light[:corner_h, -corner_w:].ravel(),
        light[-corner_h:, :corner_w].ravel(),
        light[-corner_h:, -corner_w:].ravel(),
    ])
    center_w, center_h = max(1, round(width * 0.30)), max(1, round(height * 0.30))
    x0, y0 = (width - center_w) // 2, (height - center_h) // 2
    center_mean = light[y0:y0 + center_h, x0:x0 + center_w].mean()
    vignette = corners.mean() / center_mean if center_mean > 0 else 0.0
    maximum = gradient.max()

    return {
        "size": list(original_size),
        "luminance": {"mean": _round(light.mean()), "std": _round(light.std()),
                      "p05": _round(p05), "p50": _round(p50), "p95": _round(p95)},
        "contrast": {"rms": _round(light.std()), "range": _round(p95 - p05)},
        "saturation": {"mean": _round(chroma.mean()), "std": _round(chroma.std()),
                       "colorfulness": _round(colorfulness)},
        "temperature": {"a_mean": _round(aa.mean()), "b_mean": _round(bb.mean())},
        "split_tone": {"shadow_a": _round(aa[shadow].mean()),
                       "shadow_b": _round(bb[shadow].mean()),
                       "highlight_a": _round(aa[highlight].mean()),
                       "highlight_b": _round(bb[highlight].mean())},
        "palette": _palette(lab, palette_k),
        "sharpness": _round(laplace.var()),
        "grain": _round(residual[flat].std()),
        "vignette": _round(vignette),
        "edge_density": _round(np.mean(gradient > maximum * 0.2) if maximum > 0 else 0),
    }


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image")
    parser.add_argument("--json-out")
    parser.add_argument("--palette-k", type=int, default=6)
    args = parser.parse_args()
    image, _ = load_image(args.image)
    result = json.dumps(compute_metrics(image, args.palette_k), ensure_ascii=False)
    print(result)
    if args.json_out:
        Path(args.json_out).write_text(result + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
