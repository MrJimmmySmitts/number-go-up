"""Draw the Play Store's feature graphic (1024 x 500) from the icon's drawing.

    python tools/make_store_art.py

Writes ``packaging/play/feature-graphic.png``: the icon on the left of the app's
indigo, with the name and a line beside it. Needs Pillow, and a bold font (Segoe UI
on Windows, DejaVu Sans on Linux; Pillow's own font otherwise).
"""

from __future__ import annotations

from pathlib import Path

from make_icons import BOTTOM, TOP, tile
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
TARGET = ROOT / "packaging" / "play" / "feature-graphic.png"
WIDTH, HEIGHT = 1024, 500
NAME = "Number Go Up"
LINE = "Level up by doing real-life tasks"
FONTS = {
    True: ("segoeuib.ttf", "DejaVuSans-Bold.ttf", "Arial Bold.ttf"),
    False: ("segoeui.ttf", "DejaVuSans.ttf", "Arial.ttf"),
}


def font(size: int, *, bold: bool) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Return the first font found by name, at ``size`` pixels."""
    for name in FONTS[bold]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def background() -> Image.Image:
    """Return the indigo, lighter top left to deeper bottom right."""
    image = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    span = WIDTH + HEIGHT
    for step in range(span):
        t = step / (span - 1)
        colour = tuple(round(a + (b - a) * t) for a, b in zip(TOP, BOTTOM, strict=True))
        draw.line([(step, 0), (step - HEIGHT, HEIGHT)], fill=colour, width=2)
    return image


def fitted(
    draw: ImageDraw.ImageDraw, text: str, width: int, size: int, *, bold: bool
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Return the font at ``size``, or smaller until ``text`` fits in ``width`` pixels."""
    while size > 10:
        chosen = font(size, bold=bold)
        if draw.textlength(text, font=chosen) <= width:
            return chosen
        size -= 2
    return font(size, bold=bold)


def main() -> None:
    image = background()
    side, margin = 250, 80
    icon = tile(side)
    image.paste(icon, (margin, (HEIGHT - side) // 2), icon)
    draw = ImageDraw.Draw(image)
    left = margin + side + 50
    room = WIDTH - left - margin
    draw.text((left, 175), NAME, font=fitted(draw, NAME, room, 84, bold=True), fill="white")
    line = fitted(draw, LINE, room, 34, bold=False)
    draw.text((left + 2, 280), LINE, font=line, fill=(0xE4, 0xE8, 0xFF))
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    image.save(TARGET)
    print(f"Wrote {TARGET.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
