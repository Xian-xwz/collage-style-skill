"""用固定随机种子合成所有测试图像。"""

import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


@pytest.fixture
def image_pair():
    y, x = np.mgrid[:96, :128]
    wave = np.sin(x / 12) * 11 + np.cos(y / 9) * 8
    source = np.stack((99 + x * 0.28 + wave,
                       112 + y * 0.25 + wave,
                       128 + x * 0.12 - y * 0.09 + wave), axis=-1)
    reference = np.stack((119 + x * 0.13 + wave * 0.72,
                          109 + y * 0.17 + wave * 0.76,
                          103 + x * 0.10 - y * 0.06 + wave * 0.7), axis=-1)
    return np.clip(np.rint(source), 0, 255).astype(np.uint8), np.clip(np.rint(reference), 0, 255).astype(np.uint8)


@pytest.fixture
def sample_image():
    x, y = np.meshgrid(np.arange(128), np.arange(96))
    rgb = np.stack((x * 2, y * 2, (x + y) % 256), axis=-1).astype(np.uint8)
    return Image.fromarray(rgb)


@pytest.fixture
def scene():
    """合成 640×480 天空、草地、房屋、屋顶、门、太阳和固定噪声。"""
    width, height = 640, 480
    sky = np.linspace(0, 1, 300)[:, None]
    data = np.empty((height, width, 3), dtype=np.uint8)
    data[:300, :, 0] = 120 + sky * 30
    data[:300, :, 1] = 175 + sky * 35
    data[:300, :, 2] = 225 + sky * 15
    data[300:] = (77, 145, 74)
    image = Image.fromarray(data)
    draw = ImageDraw.Draw(image)
    draw.rectangle((185, 210, 455, 410), fill=(216, 176, 126))
    draw.polygon(((165, 220), (320, 105), (475, 220)), fill=(142, 74, 59))
    draw.rectangle((285, 315, 355, 410), fill=(87, 68, 65))
    draw.ellipse((495, 30, 570, 105), fill=(255, 228, 115))
    noise = np.random.default_rng(7).normal(0, 4, (height, width, 3))
    return Image.fromarray(np.clip(np.rint(np.asarray(image).astype(float) + noise),
                                   0, 255).astype(np.uint8))


@pytest.fixture
def reference_style():
    """合成无房屋结构的深紫背景和彩色随机圆环。"""
    image = Image.new("RGB", (640, 480), (55, 35, 88))
    draw = ImageDraw.Draw(image)
    rng = np.random.default_rng(13)
    for _ in range(34):
        x, y = int(rng.integers(640)), int(rng.integers(480))
        radius = int(rng.integers(12, 65))
        color = tuple(int(v) for v in rng.integers(65, 240, size=3))
        draw.ellipse((x-radius, y-radius, x+radius, y+radius),
                     outline=color, width=int(rng.integers(3, 9)))
    return image


@pytest.fixture
def gray_image():
    """合成纯灰图。"""
    return Image.new("RGB", (64, 64), (128, 128, 128))


@pytest.fixture
def checker_image():
    """合成黑白棋盘格。"""
    checker = ((np.indices((64, 64)).sum(axis=0) // 8) % 2 * 255).astype(np.uint8)
    return Image.fromarray(np.repeat(checker[..., None], 3, axis=-1))


@pytest.fixture
def contact_images(tmp_path):
    """在临时目录合成三张不同比例的透明图。"""
    paths = []
    for index, size in enumerate(((100, 100), (200, 100), (100, 200))):
        path = tmp_path / f"图{index}.png"
        Image.new("RGBA", size, (80, 120, 180, 180)).save(path)
        paths.append(path)
    return paths


@pytest.fixture
def large_random_image(tmp_path):
    """保存固定种子的 4000×3000 随机图供性能测试。"""
    rgb = np.random.default_rng(23).integers(0, 256, size=(3000, 4000, 3),
                                              dtype=np.uint8)
    path = tmp_path / "large.png"
    Image.fromarray(rgb).save(path)
    return path


def pytest_configure(config):
    """注册默认运行的慢测试标记。"""
    config.addinivalue_line("markers", "slow: 较大图像的性能验收")


@pytest.fixture
def tonal_pair():
    """同一明暗结构、明显异色且处于 sRGB 色域内的调色样图。"""
    from style_common import lab_to_srgb

    y, x = np.mgrid[:96, :128]
    light = 42 + 10 * np.sin(x / 8) + 7 * np.cos(y / 11) + 4 * ((x // 16 + y // 12) % 2)
    source_lab = np.stack((light, 15 + 5 * np.sin(y / 13) + np.zeros_like(x),
                           12 + 5 * np.cos(x / 14) + np.zeros_like(y)), axis=-1)
    reference_lab = np.stack((20 + 0.95 * light, -18 + 4 * np.sin(y / 13) + np.zeros_like(x),
                              -15 + 3 * np.cos(x / 14) + np.zeros_like(y)), axis=-1)
    source = np.clip(np.rint(lab_to_srgb(source_lab)), 0, 255).astype(np.uint8)
    reference = np.clip(np.rint(lab_to_srgb(reference_lab)), 0, 255).astype(np.uint8)
    return source, reference
