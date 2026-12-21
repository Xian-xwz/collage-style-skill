"""把原图、对标图与结果图横排成带标签的对照图。"""

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


def _font(size=20):
    """优先选用可显示中文的 Windows 字体。"""
    for path in ("C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/simhei.ttf"):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _rgb_image(path):
    """按 EXIF 方向读取图像，并在白底上合成透明像素。"""
    with Image.open(path) as opened:
        image = ImageOps.exif_transpose(opened)
        if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
            rgba = image.convert("RGBA")
            background = Image.new("RGB", rgba.size, "white")
            background.paste(rgba, mask=rgba.getchannel("A"))
            return background
        return image.convert("RGB")


def _summary(score):
    """按档位挑页脚指标：调色级看影调改善与色相偏移，画风级看构图召回。"""
    style, color = score.get("style", {}), score.get("color", {})
    structure, verdict = score.get("structure", {}), score.get("verdict", {})
    parts = []
    if verdict.get("tier") == "tone":
        parts.append(f"tonal_improvement: {style.get('tonal_improvement', float('nan')):.4f}")
        parts.append(f"hue_shift: {color.get('hue_shift_deg', float('nan')):.2f}°")
        parts.append(f"ssim: {structure.get('ssim', float('nan')):.4f}")
        parts.append(f"edge_f1: {structure.get('edge_f1', float('nan')):.4f}")
    else:
        parts.append(f"layout_recall: {structure.get('layout_recall', float('nan')):.4f}")
        parts.append(f"improvement: {style.get('improvement', float('nan')):.4f}")
    parts.append(f"pass: {verdict.get('pass')}")
    return " / ".join(parts)


def make_contact_sheet(images, labels, height=400, score=None):
    """按指定图高和标签生成横排白底对照图。"""
    if len(images) != len(labels):
        raise ValueError("labels 数量必须与 images 一致")
    if not images:
        raise ValueError("至少需要一张图片")
    if height < 1:
        raise ValueError("height 必须大于 0")
    resized = []
    for path in images:
        image = _rgb_image(path)
        width = max(1, round(image.width * height / image.height))
        resized.append(image.resize((width, height), Image.Resampling.LANCZOS))
    footer = 36 if score is not None else 0
    canvas = Image.new("RGB", (sum(image.width for image in resized) + 16 * (len(resized) - 1),
                               height + 36 + footer), "white")
    draw = ImageDraw.Draw(canvas)
    font = _font()
    left = 0
    for image, label in zip(resized, labels):
        draw.text((left + 4, 6), label, fill="black", font=font)
        canvas.paste(image, (left, 36))
        left += image.width + 16
    if score is not None:
        summary = _summary(score)
        draw.text((4, height + 42), summary, fill="black", font=font)
    return canvas


def main():
    """解析图像、标签和可选评分，保存对照图。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--images", nargs="+", required=True)
    parser.add_argument("--labels", nargs="+", required=True)
    parser.add_argument("--out", required=True)
    parser.add_argument("--height", type=int, default=400)
    parser.add_argument("--score")
    args = parser.parse_args()
    if len(args.images) != len(args.labels):
        parser.error("labels 数量必须与 images 一致")
    summary = json.loads(Path(args.score).read_text(encoding="utf-8")) if args.score else None
    sheet = make_contact_sheet(args.images, args.labels, args.height, summary)
    sheet.save(args.out)


if __name__ == "__main__":
    main()
