"""图像读取、分析缩放和 D65 CIE Lab 颜色转换。"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps


_RGB_TO_XYZ = np.array(
    [[0.4124564, 0.3575761, 0.1804375],
     [0.2126729, 0.7151522, 0.0721750],
     [0.0193339, 0.1191920, 0.9503041]], dtype=np.float64
)
_XYZ_TO_RGB = np.linalg.inv(_RGB_TO_XYZ)
_WHITE = np.array([0.95047, 1.0, 1.08883], dtype=np.float64)
_DELTA = 6 / 29


def load_image(path):
    """读取并按 EXIF 旋转；透明图像以白底合成，同时返回原 alpha。"""
    with Image.open(Path(path)) as opened:
        image = ImageOps.exif_transpose(opened)
        has_alpha = image.mode in ("RGBA", "LA") or (
            image.mode == "P" and "transparency" in image.info
        )
        if has_alpha:
            rgba = image.convert("RGBA")
            alpha = rgba.getchannel("A")
            rgb = Image.new("RGB", rgba.size, (255, 255, 255))
            rgb.paste(rgba, mask=alpha)
            return rgb, alpha
        return image.convert("RGB"), None


def analysis_image(image, max_side=1024):
    """返回分析尺寸图像和原始 (宽, 高)。"""
    original_size = image.size
    if max(original_size) > max_side:
        ratio = max_side / max(original_size)
        size = tuple(max(1, round(side * ratio)) for side in original_size)
        image = image.resize(size, Image.Resampling.LANCZOS)
    return image, original_size


def srgb_to_linear(rgb):
    """将 0..1 的 sRGB 转换为线性 RGB。"""
    value = np.asarray(rgb, dtype=np.float64)
    return np.where(value <= 0.04045, value / 12.92,
                    ((value + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(rgb):
    """将线性 RGB 转换为 0..1 的 sRGB。"""
    value = np.asarray(rgb, dtype=np.float64)
    return np.where(value <= 0.0031308, 12.92 * value,
                    1.055 * np.maximum(value, 0) ** (1 / 2.4) - 0.055)


def linear_to_lab(rgb):
    xyz = np.asarray(rgb, dtype=np.float64) @ _RGB_TO_XYZ.T / _WHITE
    f = np.where(xyz > _DELTA ** 3, np.cbrt(xyz),
                 xyz / (3 * _DELTA ** 2) + 4 / 29)
    return np.stack((116 * f[..., 1] - 16,
                     500 * (f[..., 0] - f[..., 1]),
                     200 * (f[..., 1] - f[..., 2])), axis=-1)


def lab_to_linear(lab):
    value = np.asarray(lab, dtype=np.float64)
    fy = (value[..., 0] + 16) / 116
    fx = fy + value[..., 1] / 500
    fz = fy - value[..., 2] / 200
    f = np.stack((fx, fy, fz), axis=-1)
    xyz = np.where(f > _DELTA, f ** 3,
                   3 * _DELTA ** 2 * (f - 4 / 29)) * _WHITE
    return xyz @ _XYZ_TO_RGB.T


def srgb_to_lab(rgb):
    """输入为 0..255 的 sRGB，输出为 D65 Lab。"""
    return linear_to_lab(srgb_to_linear(np.asarray(rgb, dtype=np.float64) / 255))


def lab_to_srgb(lab):
    """输出为 0..255 的 sRGB 浮点值；调用方负责裁剪。"""
    return linear_to_srgb(lab_to_linear(lab)) * 255
