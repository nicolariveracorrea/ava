#!/usr/bin/env python3
"""Genera los iconos neón de Ava, Real-English Studio."""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

OUT = Path(__file__).resolve().parent / "static"
S = 1024
SERIF = "/usr/share/fonts/noto/NotoSerif-Bold.ttf"
FALLBACK = "/usr/share/fonts/noto/NotoSans-Bold.ttf"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    bg = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    draw = ImageDraw.Draw(bg)
    for y in range(S):
        t = y / (S - 1)
        draw.line([(0, y), (S, y)], fill=(int(5 + t * 4), int(7 + t * 6), int(15 + t * 9), 255))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([8, 8, S - 9, S - 9], radius=218, fill=255)
    bg.putalpha(mask)
    img.alpha_composite(bg)

    glow = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.ellipse([100, 80, 924, 900], fill=(0, 229, 255, 28))
    gd.ellipse([260, 240, 780, 760], fill=(198, 255, 0, 18))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    img.alpha_composite(glow)

    circle = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(circle)
    cd.ellipse([135, 120, 889, 874], fill=(8, 13, 24, 255), outline=(0, 229, 255, 190), width=4)
    cd.ellipse([175, 160, 849, 834], outline=(255, 43, 214, 60), width=2)
    img.alpha_composite(circle)

    try:
        font = ImageFont.truetype(SERIF, 540)
    except Exception:
        font = ImageFont.truetype(FALLBACK, 540)
    letter = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(letter)
    box = ld.textbbox((0, 0), "A", font=font)
    width, height = box[2] - box[0], box[3] - box[1]
    x = (S - width) // 2 - box[0]
    y = (S - height) // 2 - box[1] - 65
    ld.text((x, y), "A", font=font, fill=(198, 255, 0, 255))
    letter = letter.filter(ImageFilter.GaussianBlur(0.6))
    img.alpha_composite(letter)

    bars = [(10, 26), (16, 42), (22, 58), (16, 42), (10, 26)]
    colors = [(198, 255, 0), (255, 43, 214), (0, 229, 255), (255, 43, 214), (198, 255, 0)]
    total = sum(w for w, _ in bars) + 16 * (len(bars) - 1)
    x0 = (S - total) // 2
    base = 770
    wd = ImageDraw.Draw(img)
    for (width, height), color in zip(bars, colors):
        wd.rounded_rectangle([x0, base - height // 2, x0 + width, base + height // 2], radius=width // 2, fill=(*color, 255))
        x0 += width + 16

    frame = ImageDraw.Draw(img)
    frame.rounded_rectangle([8, 8, S - 9, S - 9], radius=218, outline=(198, 255, 0, 210), width=6)
    for size in (512, 192, 64):
        img.resize((size, size), Image.LANCZOS).save(OUT / f"icon-{size}.png", "PNG")
    img.resize((512, 512), Image.LANCZOS).save(OUT / "icon.png", "PNG")
    print("iconos neón generados")


if __name__ == "__main__":
    main()
