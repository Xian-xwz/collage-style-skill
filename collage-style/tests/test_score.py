"""验收风格距离、结构保真、阈值判定和 CLI 确定性。"""

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from color_transfer import transfer
from score import score


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "score.py"


def test_same_scene_has_perfect_structure(scene, reference_style):
    """结果与原图相同时，结构相似度和边缘 F1 均接近满分。"""
    measured = score(scene, reference_style, scene)
    assert measured["structure"]["ssim"] >= 0.999
    assert measured["structure"]["edge_f1"] == 1.0


def test_reference_as_result_has_zero_style_distance(scene, reference_style):
    """结果与对标图相同时，风格距离归零、改善率为一。"""
    measured = score(scene, reference_style, reference_style)
    assert measured["style"]["distance_result_to_reference"] < 1e-6
    assert measured["style"]["improvement"] == 1.0


def test_tonal_tone_passes(tonal_pair):
    """确定性调色结果满足 tone 档四个阈值。"""
    source, reference = tonal_pair
    result = transfer(source, reference, "tonal", 1.0)
    measured = score(source, reference, result, tier="tone")
    assert measured["style"]["tonal_improvement"] >= 0.5
    assert measured["structure"]["ssim"] >= 0.85
    assert measured["structure"]["edge_f1"] >= 0.8
    assert measured["color"]["hue_shift_deg"] <= 8
    assert measured["verdict"]["pass"] is True


def test_unrelated_result_fails_structure(scene, reference_style):
    """无关内容的对标图作为结果时，结构门槛阻止通过。"""
    measured = score(scene, reference_style, reference_style, tier="render")
    assert measured["structure"]["edge_f1"] < 0.5
    assert measured["verdict"]["pass"] is False
    assert measured["verdict"]["failed"]


def test_cli_is_repeatable_and_accepts_smaller_result(scene, reference_style, tmp_path):
    """两次 CLI 输出逐字节一致，结果尺寸较小时仍可评分。"""
    source = tmp_path / "原图.png"
    reference = tmp_path / "对标图.png"
    result = tmp_path / "半尺寸结果.png"
    scene.save(source)
    reference_style.save(reference)
    scene.resize((320, 240)).save(result)
    command = [sys.executable, str(SCRIPT), "--source", str(source),
               "--reference", str(reference), "--result", str(result)]
    first = subprocess.run(command, capture_output=True, check=True)
    second = subprocess.run(command, capture_output=True, check=True)
    assert first.stdout == second.stdout
    data = json.loads(first.stdout)
    assert np.isfinite(data["structure"]["ssim"])
    assert np.isfinite(data["structure"]["edge_f1"])


def test_layout_recall_separates_kept_and_flipped_layout(scene, reference_style):
    """画风级：保住构图的重绘通过轮廓召回，构图平移错位的结果不通过。"""
    from PIL import Image, ImageFilter

    kept = transfer(scene, reference_style, "reinhard", 1.0)
    kept = Image.fromarray(np.asarray(kept, dtype=np.uint8)).filter(ImageFilter.GaussianBlur(1.5))
    width, height = kept.size
    flipped = Image.fromarray(np.roll(np.asarray(kept), (height // 4, width // 3), axis=(0, 1)))
    good = score(scene, reference_style, kept, tier="render")
    bad = score(scene, reference_style, flipped, tier="render")
    assert good["structure"]["layout_recall"] >= 0.6
    assert bad["structure"]["layout_recall"] < 0.4
    assert any("轮廓召回" in item for item in bad["verdict"]["failed"])


def test_reinhard_fails_tone_hue_limit(tonal_pair):
    source, reference = tonal_pair
    result = transfer(source, reference, "reinhard", 1.0)
    measured = score(source, reference, result, tier="tone")
    assert measured["verdict"]["pass"] is False
    assert any("色相偏移" in item for item in measured["verdict"]["failed"])
    assert measured["color"]["hue_pixels"] > 0


def test_hue_shift_identity_and_thirty_degree_rotation(tonal_pair):
    from style_common import lab_to_srgb, srgb_to_lab

    source, reference = tonal_pair
    identical = score(source, reference, source, tier="tone")
    assert identical["color"]["hue_shift_deg"] == 0.0

    lab = srgb_to_lab(source)
    angle = np.deg2rad(30)
    rotated_lab = lab.copy()
    rotated_lab[..., 1] = lab[..., 1] * np.cos(angle) - lab[..., 2] * np.sin(angle)
    rotated_lab[..., 2] = lab[..., 1] * np.sin(angle) + lab[..., 2] * np.cos(angle)
    rotated = np.clip(np.rint(lab_to_srgb(rotated_lab)), 0, 255).astype(np.uint8)
    measured = score(source, reference, rotated, tier="tone")
    assert 27 <= measured["color"]["hue_shift_deg"] <= 33


def test_tonal_fields_are_reported_in_render_tier(tonal_pair):
    source, reference = tonal_pair
    measured = score(source, reference, source, tier="render")
    assert "tonal_distance_result_to_reference" in measured["style"]
    assert "tonal_distance_source_to_reference" in measured["style"]
    assert "tonal_improvement" in measured["style"]
    assert measured["color"]["hue_pixels"] > 0
    assert all("色相偏移" not in item for item in measured["verdict"]["failed"])


def test_structure_ignores_monotone_tone_curve_but_not_shift(scene, reference_style):
    """强单调调色曲线不算结构变化；平移仍判结构失败。"""
    source = np.asarray(scene).astype(float) / 255
    curved = np.clip(np.rint((source ** 2.2) * 255), 0, 255).astype(np.uint8)
    measured = score(scene, reference_style, curved, "tone")
    assert measured["structure"]["ssim"] >= 0.9
    assert measured["structure"]["edge_f1"] >= 0.9
    shifted = np.roll(np.asarray(scene), 17, axis=1)
    measured = score(scene, reference_style, shifted, "tone")
    assert measured["structure"]["ssim"] < 0.85


def test_layout_recall_tolerates_frame_inset(scene, reference_style):
    """整张图缩小 12% 放进一圈画框，构图没变，应判合格；平移仍不合格。"""
    from PIL import Image as PILImage

    width, height = scene.size
    framed = PILImage.new("RGB", scene.size, (40, 40, 60))
    inner = scene.resize((round(width * 0.88), round(height * 0.88)))
    framed.paste(inner, (round(width * 0.06), round(height * 0.06)))
    measured = score(scene, reference_style, framed, "render")
    assert measured["structure"]["layout_recall"] >= 0.45
    assert measured["verdict"]["pass"]
    shifted = np.roll(np.asarray(scene), width // 4, axis=1)
    measured = score(scene, reference_style, shifted, "render")
    assert measured["structure"]["layout_recall"] < 0.45
