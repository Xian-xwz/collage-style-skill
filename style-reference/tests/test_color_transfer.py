import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from color_transfer import _write_cube, apply_cube, transfer
from style_common import srgb_to_lab
from score import score


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "color_transfer.py"
PYTHON = sys.executable


def test_reinhard_lab_statistics(image_pair):
    source, reference = image_pair
    output = transfer(source, reference, "reinhard", 1)
    result_lab = srgb_to_lab(output).reshape(-1, 3)
    reference_lab = srgb_to_lab(reference).reshape(-1, 3)
    mean_error = np.abs(result_lab.mean(axis=0) - reference_lab.mean(axis=0))
    std_ratio = result_lab.std(axis=0) / reference_lab.std(axis=0)
    print(f"Reinhard Lab mean absolute errors: {mean_error}; std ratios: {std_ratio}")
    assert np.all(mean_error < 1)
    assert np.all((std_ratio >= 0.95) & (std_ratio <= 1.05))


@pytest.mark.parametrize("method", ["reinhard", "histogram"])
def test_strength_zero_and_lut(tmp_path, image_pair, method):
    source, reference = image_pair
    zero = transfer(source, reference, method, 0)
    maximum_zero_difference = np.max(np.abs(zero.astype(int) - source.astype(int)))
    print(f"{method} strength=0 max difference: {maximum_zero_difference}")
    assert maximum_zero_difference == 0
    direct = transfer(source, reference, method, 1)
    path = tmp_path / f"{method}.cube"
    _write_cube(path, source, reference, method, 1, 33)
    applied = apply_cube(source, path)
    error = np.mean(np.abs(applied.astype(float) - direct.astype(float)))
    print(f"{method} LUT mean absolute error: {error:.4f}")
    assert error < 2
    rows = path.read_text(encoding="utf-8").splitlines()
    assert rows[0].startswith("TITLE ")
    assert rows[1] == "LUT_3D_SIZE 33"
    assert rows[2].startswith("DOMAIN_MIN ")
    assert rows[3].startswith("DOMAIN_MAX ")
    assert len(rows) == 4 + 33 ** 3


def test_unicode_path_and_alpha(tmp_path, image_pair):
    directory = tmp_path / "中文 目录"
    directory.mkdir()
    source, reference = image_pair
    alpha = np.arange(source.shape[0], dtype=np.uint8)[:, None]
    alpha = np.broadcast_to(alpha, source.shape[:2]).copy()
    rgba = np.dstack((source, alpha))
    src_path = directory / "图.png"
    ref_path = directory / "对标 图.png"
    out_path = directory / "输出 图.png"
    Image.fromarray(rgba).save(src_path)
    Image.fromarray(reference).save(ref_path)
    subprocess.run([str(PYTHON), "-B", str(SCRIPT), "--source", str(src_path),
                    "--reference", str(ref_path), "--out", str(out_path)], check=True)
    with Image.open(out_path) as result:
        print(f"Unicode path output mode={result.mode}, size={result.size}, "
              f"alpha_identical={np.array_equal(np.asarray(result.getchannel('A')), alpha)}")
        assert result.mode == "RGBA"
        assert result.size == (128, 96)
        assert np.array_equal(np.asarray(result.getchannel("A")), alpha)


def test_tonal_preserves_hue_and_matches_tone(tonal_pair, monkeypatch):
    """只验影调部分：关掉整体冷暖后色相不动、明暗分位与色度对上对标。"""
    import color_transfer
    monkeypatch.setattr(color_transfer, "TONAL_CAST_MAX", 0.0)
    source, reference = tonal_pair
    output = transfer(source, reference)
    measured = score(source, reference, output, tier="tone")
    assert measured["color"]["hue_shift_deg"] < 2.0
    output_lab = srgb_to_lab(output)
    reference_lab = srgb_to_lab(reference)
    output_percentiles = np.percentile(output_lab[..., 0], [5, 50, 95])
    reference_percentiles = np.percentile(reference_lab[..., 0], [5, 50, 95])
    assert np.all(np.abs(output_percentiles - reference_percentiles) < 2.0)
    output_chroma = np.hypot(output_lab[..., 1], output_lab[..., 2]).mean()
    reference_chroma = np.hypot(reference_lab[..., 1], reference_lab[..., 2]).mean()
    assert 0.9 <= output_chroma / reference_chroma <= 1.1


def test_tonal_neutral_strength_and_lut(tmp_path, tonal_pair):
    source, reference = tonal_pair
    zero = transfer(source, reference, "tonal", 0)
    assert np.max(np.abs(zero.astype(int) - source.astype(int))) <= 1
    direct = transfer(source, reference, "tonal", 1)
    cube = tmp_path / "tonal.cube"
    _write_cube(cube, source, reference, "tonal", 1, 33)
    applied = apply_cube(source, cube)
    assert np.mean(np.abs(applied.astype(float) - direct.astype(float))) < 2.0

    # 中性灰带上对标的整体偏色（对标偏青蓝：a*、b* 都为负），但模长不超过上限。
    gray = np.full((32, 32, 3), 128, dtype=np.uint8)
    gray_result = transfer(gray, reference, "tonal", 1)
    gray_lab = srgb_to_lab(gray_result)
    gray_chroma = np.hypot(gray_lab[..., 1], gray_lab[..., 2])
    assert 3.0 <= gray_chroma.mean() <= 6.5
    assert gray_lab[..., 1].mean() < 0 and gray_lab[..., 2].mean() < 0


def test_tonal_cast_spares_saturated_objects():
    """暖调对标下：灰墙明显变暖，鲜艳的绿和粉色相基本不动。"""
    from style_common import lab_to_srgb

    def patches(cells):
        lab = np.concatenate([np.broadcast_to(np.array(c, float), (24, 24, 3)) for c in cells], axis=1)
        return np.clip(np.rint(lab_to_srgb(lab)), 0, 255).astype(np.uint8)

    source = patches([(60, 0, 0), (50, -45, 35), (65, 40, 5)])
    reference = patches([(60, 4, 12), (60, 5, 14), (60, 3, 10)])
    output_lab = srgb_to_lab(transfer(source, reference, "tonal", 1))
    gray, green, pink = (output_lab[:, i * 24:(i + 1) * 24].mean(axis=(0, 1)) for i in range(3))
    assert gray[2] > 3.0
    for patch, original in ((green, (-45, 35)), (pink, (40, 5))):
        hue = np.degrees(np.arctan2(patch[2], patch[1]))
        source_hue = np.degrees(np.arctan2(original[1], original[0]))
        assert abs((hue - source_hue + 180) % 360 - 180) < 4.0


def test_tonal_curve_limits_slope_and_median_shift():
    """对标亮度分布极端（几乎全是亮墙）时，曲线斜率限在 0.5–2.0、中间调平移不超过 20，暗部不被压死。"""
    from color_transfer import _tonal_curve

    rng = np.random.default_rng(5)
    source_light = rng.uniform(5, 95, size=20000)
    reference_light = np.concatenate((rng.uniform(85, 95, size=19000), rng.uniform(0, 10, size=1000)))
    curve = _tonal_curve(source_light, reference_light)
    grid = np.linspace(np.quantile(source_light, 0.02), np.quantile(source_light, 0.98), 400)
    slopes = np.diff(curve(grid)) / np.diff(grid)
    assert slopes.min() >= 0.45 and slopes.max() <= 2.05
    median = np.quantile(source_light, 0.5)
    assert abs(float(curve(median)) - median) <= 20.0 + 1e-6
    full = curve(np.linspace(0, 100, 101))
    assert np.all(np.diff(full) >= 0) and full.min() >= 0 and full.max() <= 100
