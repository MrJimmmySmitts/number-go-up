"""Draw Number Go Up's icon and write it in every size and format the app needs.

Run from the project folder after changing the drawing (needs Pillow):

    python tools/make_icons.py

It writes, all from one drawing:

- ``numbergoup/data/icon.png``: the desktop window icon (256 px), also Linux's.
- ``packaging/icons/numbergoup.ico``: Windows (16 to 256 px in one file).
- ``packaging/icons/numbergoup.icns``: macOS.
- ``packaging/icons/play-store-512.png``: the Play Store listing's icon (a full square;
  Google rounds it).
- ``mobile/src/assets/icon.png``: the phone's glyph on transparent (1024 px); Flet frames
  it and puts it on ``ICON_BACKGROUND`` (set in ``mobile/pyproject.toml``).

The icon: three bars rising left to right on the app's indigo, the tallest topped in gold.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging" / "icons"
SCALE = 4  # draw this many times bigger, then shrink: smooth edges
TOP = (0x5B, 0x74, 0xF5)  # the app's primary (#4361EE), a little lighter at the top
BOTTOM = (0x37, 0x2F, 0xC9)  # and deeper, towards violet, at the bottom
ICON_BACKGROUND = "#4361EE"
WHITE = (255, 255, 255, 255)
GOLD = (0xFF, 0xC8, 0x3D, 255)
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]


def _gradient(size: int) -> Image.Image:
    tile = Image.new("RGBA", (size, size))
    draw = ImageDraw.Draw(tile)
    for y in range(size):
        t = y / max(size - 1, 1)
        colour = tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM, strict=True))
        draw.line([(0, y), (size, y)], fill=(*colour, 255))
    return tile


def _bars(draw: ImageDraw.ImageDraw, size: int, area: float) -> None:
    """Draw the three bars inside the middle ``area`` (0 to 1) of a ``size`` square."""
    side = size * area
    left = (size - side) / 2
    bottom = left + side
    width = side * 0.22
    gap = (side - 3 * width) / 2
    radius = width * 0.28
    cap = width * 0.55  # the gold top of the tallest bar
    for index, height in enumerate((0.42, 0.68, 1.0)):
        x = left + index * (width + gap)
        top = bottom - side * height
        draw.rounded_rectangle([x, top, x + width, bottom], radius, fill=WHITE)
        if index == 2:
            draw.rounded_rectangle([x, top, x + width, top + cap], radius, fill=GOLD)
            draw.rectangle([x, top + cap / 2, x + width, top + cap], fill=GOLD)


def tile(size: int, *, rounded: bool = True) -> Image.Image:
    """Return the full icon: the bars on the indigo tile (a rounded square, or a full one)."""
    big = size * SCALE
    background = _gradient(big)
    mask = Image.new("L", (big, big), 0)
    if rounded:
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, big - 1, big - 1], big * 0.22, fill=255)
    else:
        mask.paste(255, (0, 0, big, big))
    icon = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    icon.paste(background, (0, 0), mask)
    _bars(ImageDraw.Draw(icon), big, 0.56)
    return icon.resize((size, size), Image.Resampling.LANCZOS)


def glyph(size: int) -> Image.Image:
    """Return the bars alone on transparent, filling the square (Flet adds the margin)."""
    big = size * SCALE
    icon = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    _bars(ImageDraw.Draw(icon), big, 0.9)
    return icon.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    PACKAGING.mkdir(parents=True, exist_ok=True)
    (ROOT / "mobile" / "src" / "assets").mkdir(parents=True, exist_ok=True)
    large = tile(1024)
    tile(256).save(ROOT / "numbergoup" / "data" / "icon.png")
    large.save(PACKAGING / "numbergoup.ico", sizes=[(s, s) for s in ICO_SIZES])
    large.save(PACKAGING / "numbergoup.icns")
    tile(512, rounded=False).convert("RGB").save(PACKAGING / "play-store-512.png")
    glyph(1024).save(ROOT / "mobile" / "src" / "assets" / "icon.png")
    print("Icons written.")


if __name__ == "__main__":
    main()
