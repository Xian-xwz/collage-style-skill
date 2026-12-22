import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from style_metrics import compute_metrics
from style_common import (lab_to_linear, lab_to_srgb, linear_to_lab,
                          linear_to_srgb, load_image, srgb_to_lab, srgb_to_linear)


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "style_metrics.py"
PYTHON = sys.executable


def _run(*args):
    return subprocess.run([str(PYTHON), "-B", str(SCRIPT), *map(str, args)],
                          capture_output=True, check=True, env=os.environ.copy())


def test_known_values_and_fields():
    solid = Image.new("RGB", (64, 64), (128, 128, 128))
    metrics = compute_metrics(solid)
    print(f"gray luminance.std={metrics['luminance']['std']}, "
          f"saturation.mean={metrics['saturation']['mean']}, "
          f"colorfulness={metrics['saturation']['colorfulness']}")
    assert metrics["size"] == [64, 64]
    assert metrics["luminance"]["std"] == 0
    assert metrics["saturation"]["mean"] < 0.5
    assert metrics["saturation"]["colorfulness"] == 0
    assert len(metrics["palette"]) == 6
    for key in ("luminance", "contrast", "saturation", "temperature",
                "split_tone", "palette", "sharpness", "grain", "vignette", "edge_density"):
        assert key in metrics
    checker = ((np.indices((64, 64)).sum(axis=0) // 8) % 2 * 255).astype(np.uint8)
    checker_rgb = np.repeat(checker[..., None], 3, axis=-1)
    density = compute_metrics(checker_rgb)["edge_density"]
    print(f"checker edge_density={density}")
    assert density > 0


def test_determinism_and_palette_override(tmp_path, sample_image):
    path = tmp_path / "样图.png"
    sample_image.save(path)
    first = _run(path, "--palette-k", 4).stdout
    second = _run(path, "--palette-k", 4).stdout
    print(f"deterministic JSON bytes={len(first)}, identical={first == second}")
    assert first == second
    assert len(json.loads(first)["palette"]) == 4
    output = tmp_path / "指标.json"
    _run(path, "--json-out", output)
    assert json.loads(output.read_text(encoding="utf-8"))["size"] == [128, 96]


def test_analysis_size_preserves_original_dimensions():
    img = Image.new("RGB", (1200, 800), (80, 90, 100))
    assert compute_metrics(img)["size"] == [1200, 800]


def test_color_space_round_trip_and_image_modes(tmp_path):
    rgb = np.array([[[32, 108, 211], [223, 80, 45]]], dtype=np.uint8)
    normalized = rgb / 255
    assert np.max(np.abs(linear_to_srgb(srgb_to_linear(normalized)) - normalized)) < 1e-10
    lab = srgb_to_lab(rgb)
    assert np.max(np.abs(lab_to_srgb(lab) - rgb)) < 1e-5
    linear = srgb_to_linear(normalized)
    assert np.max(np.abs(lab_to_linear(linear_to_lab(linear)) - linear)) < 1e-10

    rgba = Image.new("RGBA", (2, 1), (20, 30, 40, 0))
    rgba.putpixel((1, 0), (50, 60, 70, 255))
    for mode in ("RGBA", "LA", "P"):
        image = rgba if mode == "RGBA" else rgba.convert(mode)
        path = tmp_path / f"{mode}.png"
        image.save(path)
        loaded, alpha = load_image(path)
        assert loaded.mode == "RGB" and alpha is not None
        assert loaded.getpixel((0, 0)) == (255, 255, 255)
    gray_path = tmp_path / "gray.png"
    Image.new("L", (2, 1), 128).save(gray_path)
    loaded, alpha = load_image(gray_path)
    assert loaded.mode == "RGB" and alpha is None

    oriented = Image.new("RGB", (3, 2), (10, 20, 30))
    exif = Image.Exif()
    exif[274] = 6
    exif_path = tmp_path / "oriented.jpg"
    oriented.save(exif_path, exif=exif)
    loaded, _ = load_image(exif_path)
    assert loaded.size == (2, 3)


@pytest.mark.slow
def test_performance_4000_by_3000(large_random_image):
    # 实际运行 CLI，打印耗时供验收报告记录。
    start = time.perf_counter()
    result = _run(large_random_image)
    elapsed = time.perf_counter() - start
    print(f"4000x3000 style_metrics CLI: {elapsed:.3f} s")
    assert json.loads(result.stdout)["size"] == [4000, 3000]
    assert elapsed < 15
