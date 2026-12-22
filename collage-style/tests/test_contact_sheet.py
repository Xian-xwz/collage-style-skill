"""验收对照图的尺寸、评分文字区和参数错误。"""

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "contact_sheet.py"


def test_three_images_have_expected_dimensions(contact_images, tmp_path):
    """三张不同比例的透明图按等高缩放并横排。"""
    output = tmp_path / "对照图.png"
    command = [sys.executable, str(SCRIPT), "--images", *(str(path) for path in contact_images),
               "--labels", "原图", "对标图", "结果", "--out", str(output)]
    subprocess.run(command, capture_output=True, check=True)
    with Image.open(output) as image:
        assert image.size == (400 + 800 + 200 + 2 * 16, 400 + 36)
        assert image.getpixel((408, 100)) == (255, 255, 255)
    scores = {"style": {"improvement": 0.5},
              "structure": {"ssim": 0.8, "edge_f1": 0.7},
              "verdict": {"pass": True}}
    score_file = tmp_path / "score.json"
    score_file.write_text(json.dumps(scores), encoding="utf-8")
    subprocess.run([*command, "--score", str(score_file)], capture_output=True, check=True)
    with Image.open(output) as image:
        assert image.size == (400 + 800 + 200 + 2 * 16, 400 + 36 + 36)


def test_label_count_mismatch_fails(contact_images, tmp_path):
    """标签数与图片数不一致时 CLI 返回非零码。"""
    output = tmp_path / "错误图.png"
    command = [sys.executable, str(SCRIPT), "--images", *(str(path) for path in contact_images),
               "--labels", "原图", "对标图", "--out", str(output)]
    completed = subprocess.run(command, capture_output=True)
    assert completed.returncode != 0
    assert not output.exists()
