"""Draw Number Go Up's icon and write it in every size and format the app needs.

Run from the project folder after changing the drawing (needs Pillow):

    python tools/make_icons.py

It writes, all from one drawing:

- ``numbergoup/data/icon.png``: the desktop window icon (256 px), also Linux's.
- ``packaging/icons/numbergoup.ico``: Windows (16 to 256 px in one file).
- ``packaging/icons/numbergoup.icns``: macOS (16 to 1024 px in one file), the tile inside
  the margin a Mac's icons keep, so it sits in the Dock the size of its neighbours.
- ``packaging/icons/play-store-512.png``: the Play Store listing's icon (a full square;
  Google rounds it).
- ``mobile/src/assets/icon.png``: the phone's glyph on transparent (1024 px); Flet frames
  it and puts it on the icon background set in ``mobile/pyproject.toml``.

The icon, in the default theme (Midnight and Gold), flat like the app: three bars rising
left to right on a Midnight tile edged in gold, the tallest bar gold.
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
PACKAGING = ROOT / "packaging" / "icons"
SCALE = 4  # draw this many times bigger, then shrink: smooth edges
MIDNIGHT = (0x0B, 0x10, 0x1B, 255)  # Midnight's panel tone (numbergoup/palette.py)
PALE = (0xEC, 0xE6, 0xD6, 255)  # a warm parchment white
GOLD = (0xE9, 0xB9, 0x49, 255)  # the Gold highlight
RIM = 0.025  # the gold edge's width, as a share of the side
ICO_SIZES = [16, 20, 24, 32, 40, 48, 64, 128, 256]
ICNS_SIZES = [16, 32, 64, 128, 256, 512, 1024]
MAC_TILE = 824 / 1024  # a Mac icon's tile within its square (Apple's icon grid)


def _bars(draw: ImageDraw.ImageDraw, size: int, area: float) -> None:
    """Draw the three bars inside the middle ``area`` (0 to 1) of a ``size`` square."""
    side = size * area
    left = (size - side) / 2
    bottom = left + side
    width = side * 0.22
    gap = (side - 3 * width) / 2
    radius = width * 0.28
    for index, height in enumerate((0.42, 0.68, 1.0)):
        x = left + index * (width + gap)
        top = bottom - side * height
        colour = GOLD if index == 2 else PALE
        draw.rounded_rectangle([x, top, x + width, bottom], radius, fill=colour)


def tile(size: int, *, rounded: bool = True) -> Image.Image:
    """Return the full icon: the bars on the Midnight tile (a rounded square, or a full one)."""
    big = size * SCALE
    icon = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(icon)
    corner = big * 0.22 if rounded else 0
    rim = round(big * RIM)
    draw.rounded_rectangle(
        [0, 0, big - 1, big - 1], corner, fill=MIDNIGHT, outline=GOLD, width=rim
    )
    _bars(draw, big, 0.56)
    return icon.resize((size, size), Image.Resampling.LANCZOS)


def mac_icon(size: int) -> Image.Image:
    """Return the tile centred on transparent, in the margin macOS keeps round each icon."""
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    inner = round(size * MAC_TILE)
    offset = (size - inner) // 2
    icon.alpha_composite(tile(inner), (offset, offset))
    return icon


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
    mac_icon(1024).save(PACKAGING / "numbergoup.icns", sizes=[(s, s) for s in ICNS_SIZES])
    tile(512, rounded=False).convert("RGB").save(PACKAGING / "play-store-512.png")
    glyph(1024).save(ROOT / "mobile" / "src" / "assets" / "icon.png")
    print("Icons written.")


if __name__ == "__main__":
    main()
