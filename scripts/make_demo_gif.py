"""Render the README demo GIF: the welcome page assembling itself out of dots.

Deliberately dependency-light (Pillow only) and deterministic: the same script always
produces the same GIF, so the asset can be regenerated after an artwork change.

    python scripts/make_demo_gif.py

Writes docs/demo.gif (about 900x376, 2.6 s, looping).
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
DOCS = ROOT / "docs"

# Render large, then downscale: keeps the halftone edges smooth in the GIF.
WIDTH, HEIGHT = 1200, 500
SCALE = 0.64
OUT_WIDTH, OUT_HEIGHT = int(WIDTH * SCALE), int(HEIGHT * SCALE)

BACKGROUND = (5, 5, 7)
WHITE = (238, 240, 244)
WHALE = (122, 170, 255)

FPS = 15
FRAMES = 32
PITCH = 5.6
PORTRAIT_PITCH = PITCH * 0.92

# Timeline in frame indices.
ENTRANCE_END = 14
PORTRAIT_START = 4
PORTRAIT_SPAN = 10
WAVE_PERIOD = 20
FADE_OUT_START = 27
FADE_OUT_END = 32


def load_grid(name: str) -> list[str]:
    text = (SCRIPTS / name).read_text(encoding="utf-8").strip()
    rows = json.loads((SCRIPTS / "girl-meta.json").read_text(encoding="utf-8"))
    columns = rows["columns"]
    return [text[i:i + columns] for i in range(0, len(text), columns)]


def sample_text(text: str, font_path: Path, size: int) -> tuple[list[tuple[float, float]], int, int]:
    """Return dot centres for a string, sampled on a PITCH lattice."""
    font = ImageFont.truetype(str(font_path), size)
    probe = Image.new("L", (int(size * len(text) * 1.2) + 80, int(size * 2)), 0)
    draw = ImageDraw.Draw(probe)
    draw.text((40, int(size * 0.5)), text, fill=255, font=font)
    box = probe.getbbox()
    if box is None:
        return [], 0, 0
    probe = probe.crop(box)
    width, height = probe.size
    dots: list[tuple[float, float]] = []
    y = PITCH / 2
    while y < height:
        x = PITCH / 2
        while x < width:
            if probe.getpixel((int(x), int(y))) > 110:
                dots.append((x, y))
            x += PITCH
        y += PITCH
    return dots, width, height


def main() -> None:
    font_bold = Path(r"C:\Windows\Fonts\segoeuib.ttf")
    font_semibold = Path(r"C:\Windows\Fonts\seguisb.ttf")
    word_size = 126
    line_gap = int(word_size * 1.1)

    deepseek, deep_w, deep_h = sample_text("deepseek", font_bold, word_size)
    harness, har_w, har_h = sample_text("harness", font_bold, word_size)

    word_block_w = max(deep_w, har_w)
    portrait = load_grid("girl-lines.txt")
    portrait_rows = len(portrait)
    portrait_cols = len(portrait[0])
    portrait_w = portrait_cols * PORTRAIT_PITCH
    portrait_h = portrait_rows * PORTRAIT_PITCH

    margin = 44
    total_w = word_block_w + margin + portrait_w
    left = (WIDTH - total_w) / 2
    word_x = left
    portrait_x = left + word_block_w + margin
    center_y = HEIGHT / 2
    word_top = center_y - line_gap / 1.35
    portrait_y = center_y - portrait_h / 2 + 6

    field: list[tuple[float, float]] = []
    fy = PITCH / 2
    while fy < HEIGHT:
        fx = PITCH / 2
        while fx < WIDTH:
            field.append((fx, fy))
            fx += PITCH * 3.0
        fy += PITCH * 3.0

    frames: list[Image.Image] = []
    for index in range(FRAMES):
        image = Image.new("RGB", (WIDTH, HEIGHT), BACKGROUND)
        draw = ImageDraw.Draw(image)
        fade = 1.0
        if index >= FADE_OUT_START:
            fade = max(0.0, 1.0 - (index - FADE_OUT_START) / (FADE_OUT_END - FADE_OUT_START))

        # Background lattice with a slow travelling wave.
        field_progress = min(1.0, index / 10)
        for fx, fy in field:
            wave = 0.5 + 0.5 * math.sin((fx / WIDTH) * math.pi * 2 - index / WAVE_PERIOD * math.pi * 2)
            level = 0.045 + 0.075 * wave
            level *= field_progress * fade
            if level <= 0.01:
                continue
            radius = PITCH * 0.16
            shade = tuple(int(c * level) for c in WHITE)
            draw.ellipse((fx - radius, fy - radius, fx + radius, fy + radius), fill=shade)

        # Wordmark prints left to right, second line trailing behind.
        for dots, origin_x, origin_y, delay in (
            (deepseek, word_x, word_top, 2),
            (harness, word_x, word_top + line_gap, 6),
        ):
            progress = min(1.0, max(0.0, (index - delay) / (ENTRANCE_END - delay)))
            if progress <= 0:
                continue
            frontier = progress * (word_block_w + PITCH * 2)
            for dot_x, dot_y in dots:
                if dot_x > frontier:
                    continue
                radius = PITCH * 0.30
                draw.ellipse(
                    (origin_x + dot_x - radius, origin_y + dot_y - radius,
                     origin_x + dot_x + radius, origin_y + dot_y + radius),
                    fill=tuple(int(c * (0.25 + 0.75 * progress) * fade) for c in (WHITE if delay == 2 else WHALE)),
                )

        # Portrait wipes downward.
        portrait_progress = min(1.0, max(0.0, (index - PORTRAIT_START) / PORTRAIT_SPAN))
        visible_rows = int(portrait_progress * portrait_rows)
        for row in range(visible_rows):
            for col, cell in enumerate(portrait[row]):
                value = int(cell, 16)
                if value == 0:
                    continue
                weight = 0.14 + (value / 15) * 0.66
                px = portrait_x + col * PORTRAIT_PITCH + PORTRAIT_PITCH / 2
                py = portrait_y + row * PORTRAIT_PITCH + PORTRAIT_PITCH / 2
                radius = PORTRAIT_PITCH * (0.22 + 0.12 * (value / 15))
                shade = tuple(int(c * weight * fade) for c in WHITE)
                draw.ellipse((px - radius, py - radius, px + radius, py + radius), fill=shade)

        image = image.resize((OUT_WIDTH, OUT_HEIGHT), Image.LANCZOS)
        frames.append(image.convert("P", palette=Image.ADAPTIVE, colors=40))

    DOCS.mkdir(exist_ok=True)
    out = DOCS / "demo.gif"
    frames[0].save(
        out,
        save_all=True,
        append_images=frames[1:],
        duration=int(1000 / FPS),
        loop=0,
        optimize=True,
        disposal=2,
    )
    print(f"wrote {out} ({out.stat().st_size // 1024} KB, {len(frames)} frames)")


if __name__ == "__main__":
    main()
