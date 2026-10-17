#!/usr/bin/env python3
"""
spectra6_print.py — Shared Spectra 6 Risograph & Editorial Print Engine.

Provides exact 6-colour palette quantization (Image.Dither.NONE for UI chrome),
1-bit thresholded typography (Unbounded + Space Mono), ordered 2x2 Bayer halftones,
and Risograph card/pill primitives for 800x480 ACeP Spectra 6 displays.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

WIDTH = 800
HEIGHT = 480

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
RED = (255, 0, 0)
YELLOW = (255, 255, 0)

PANEL_PALETTE: list[tuple[int, int, int]] = [BLACK, WHITE, GREEN, BLUE, RED, YELLOW]

SCRIPT_DIR = Path(__file__).resolve().parent
FONT_DIR_CANDIDATES = [
    SCRIPT_DIR / "fonts",
    Path("/home/dave/trmnl-display-scripts/fonts"),
    Path("/home/dave/fonts"),
]


def _find_font_file(filename: str, fallbacks: list[str]) -> str | None:
    for d in FONT_DIR_CANDIDATES:
        candidate = d / filename
        if candidate.exists():
            return str(candidate)
    for fb in fallbacks:
        if Path(fb).exists():
            return fb
    return None


def ufont(size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load Unbounded variable font at the requested size and weight."""
    path = _find_font_file(
        "Unbounded-Variable.woff2",
        [
            str(SCRIPT_DIR / "fonts" / "Outfit-Bold.ttf"),
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "C:/Windows/Fonts/segoeuib.ttf",
        ],
    )
    if path:
        try:
            f = ImageFont.truetype(path, size)
            try:
                f.set_variation_by_name(weight)
            except Exception:
                pass
            return f
        except OSError:
            pass
    return ImageFont.load_default()


def mfont(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load Space Mono font at the requested size."""
    fname = "SpaceMono-Bold.ttf" if bold else "SpaceMono-Regular.ttf"
    path = _find_font_file(
        fname,
        [
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
            if bold
            else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "C:/Windows/Fonts/consolab.ttf" if bold else "C:/Windows/Fonts/consola.ttf",
        ],
    )
    if path:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default()


def text_size(text_str: str, font: Any) -> tuple[int, int]:
    if not text_str:
        return 0, 0
    bb = font.getbbox(str(text_str))
    return max(0, bb[2] - bb[0]), max(0, bb[3] - bb[1])


def fit_text_px(text_str: str, font: Any, max_width: int, ellipsis: str = "...") -> str:
    """Truncate text_str so its rendered pixel width does not exceed max_width."""
    s = str(text_str or "").strip()
    if not s:
        return ""
    if text_size(s, font)[0] <= max_width:
        return s
    while s and text_size(s + ellipsis, font)[0] > max_width:
        s = s[:-1].rstrip()
    return (s + ellipsis) if s else ellipsis


def wrap_text_px(text_str: str, font: Any, max_width: int, max_lines: int = 3) -> list[str]:
    """Word-wrap text_str to fit within max_width across at most max_lines."""
    words = str(text_str or "").split()
    if not words:
        return []
    lines: list[str] = []
    current = ""
    for w in words:
        test = f"{current} {w}".strip() if current else w
        if text_size(test, font)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
                if len(lines) >= max_lines:
                    lines[-1] = fit_text_px(f"{lines[-1]} {w}", font, max_width)
                    return lines
                current = fit_text_px(w, font, max_width)
            else:
                lines.append(fit_text_px(w, font, max_width))
                if len(lines) >= max_lines:
                    return lines
                current = ""
    if current:
        if len(lines) < max_lines:
            lines.append(current)
        else:
            lines[-1] = fit_text_px(f"{lines[-1]} {current}", font, max_width)
    return lines


def crisp_text(
    img: Image.Image,
    xy: tuple[int, int],
    text_str: str,
    font: Any,
    fill: tuple[int, int, int] = BLACK,
    threshold: int = 110,
) -> tuple[int, int]:
    """Render text via a thresholded 1-bit alpha mask so edges have zero grey fringe."""
    s = str(text_str or "")
    if not s:
        return 0, 0
    bb = font.getbbox(s)
    tw = max(1, bb[2] - bb[0] + 8)
    th = max(1, bb[3] - bb[1] + 8)
    mask = Image.new("L", (tw, th), 0)
    md = ImageDraw.Draw(mask)
    md.text((-bb[0] + 2, -bb[1] + 2), s, font=font, fill=255)
    mask_1bit = mask.point(lambda p: 255 if p >= threshold else 0, mode="1")
    img.paste(fill, (int(xy[0] + bb[0] - 2), int(xy[1] + bb[1] - 2)), mask_1bit)
    return bb[2] - bb[0], bb[3] - bb[1]


def paper_background(img: Image.Image, dot_color: tuple[int, int, int] = YELLOW, step: int = 4) -> None:
    """Apply subtle Risograph registration dot grain to a white canvas."""
    w, h = img.size
    for y in range(0, h, step):
        for x in range((y // step % 2) * (step // 2), w, step):
            if (x + y) % (step * 2) == 0:
                img.putpixel((x, y), dot_color)


def fill_halftone_box(
    img: Image.Image,
    box: tuple[int, int, int, int],
    c1: tuple[int, int, int],
    c2: tuple[int, int, int],
    mode: str = "sparse",
    radius: int = 0,
    border: int = 0,
    outline_col: tuple[int, int, int] = BLACK,
) -> None:
    """Fill a rectangular or rounded box with an ordered 2x2 Bayer halftone pattern."""
    x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    if x1 <= x0 or y1 <= y0:
        return
    draw = ImageDraw.Draw(img)
    bw, bh = x1 - x0, y1 - y0
    mask = Image.new("1", (bw, bh), 0)
    mdraw = ImageDraw.Draw(mask)
    if radius > 0:
        mdraw.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=radius, fill=1)
    else:
        mdraw.rectangle((0, 0, bw - 1, bh - 1), fill=1)

    w, h = img.size
    for dy in range(bh):
        gy = y0 + dy
        if gy < 0 or gy >= h:
            continue
        for dx in range(bw):
            gx = x0 + dx
            if gx < 0 or gx >= w:
                continue
            if mask.getpixel((dx, dy)):
                if mode == "checker":
                    col = c1 if (gx + gy) % 2 == 0 else c2
                elif mode == "sparse":
                    col = c2 if (gx % 2 == 0 and gy % 2 == 0) else c1
                elif mode == "dense":
                    col = c1 if (gx % 2 == 0 and gy % 2 == 0) else c2
                else:
                    col = c1
                img.putpixel((gx, gy), col)

    if border > 0:
        if radius > 0:
            draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=None, outline=outline_col, width=border)
        else:
            draw.rectangle((x0, y0, x1, y1), fill=None, outline=outline_col, width=border)


def riso_card(
    img: Image.Image,
    box: tuple[int, int, int, int],
    bg: tuple[int, int, int] = WHITE,
    halftone: tuple[tuple[int, int, int], tuple[int, int, int], str] | None = None,
    radius: int = 12,
    shadow: int = 4,
    border: int = 3,
    outline_col: tuple[int, int, int] = BLACK,
) -> None:
    """Draw a Risograph poster block with a solid border and hard offset drop shadow."""
    x0, y0, x1, y1 = int(box[0]), int(box[1]), int(box[2]), int(box[3])
    draw = ImageDraw.Draw(img)
    if shadow > 0:
        draw.rounded_rectangle(
            (x0 + shadow, y0 + shadow, x1 + shadow, y1 + shadow),
            radius=radius,
            fill=BLACK,
        )
    draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=bg, outline=outline_col, width=border)
    if halftone is not None:
        c1, c2, mode = halftone
        fill_halftone_box(
            img,
            (x0 + border, y0 + border, x1 - border, y1 - border),
            c1,
            c2,
            mode=mode,
            radius=max(2, radius - border),
            border=0,
        )
        draw.rounded_rectangle((x0, y0, x1, y1), radius=radius, fill=None, outline=outline_col, width=border)


def pill(
    img: Image.Image,
    x: int,
    y: int,
    text_str: str,
    bg: tuple[int, int, int] = YELLOW,
    fg: tuple[int, int, int] = BLACK,
    size: int = 10,
    pad_x: int = 10,
    pad_y: int = 5,
    border: int = 2,
    outline_col: tuple[int, int, int] = BLACK,
    halftone: tuple[tuple[int, int, int], tuple[int, int, int], str] | None = None,
) -> tuple[int, int]:
    """Draw a rounded pill badge with thresholded Unbounded Bold text."""
    draw = ImageDraw.Draw(img)
    f = ufont(size, "Bold")
    s = str(text_str or "")
    bb = f.getbbox(s)
    tw, th = max(1, bb[2] - bb[0]), max(1, bb[3] - bb[1])
    w, h = tw + pad_x * 2, th + pad_y * 2 + 2
    radius = h // 2
    if halftone is not None:
        c1, c2, mode = halftone
        fill_halftone_box(img, (x, y, x + w, y + h), c1, c2, mode=mode, radius=radius, border=border, outline_col=outline_col)
    else:
        draw.rounded_rectangle((x, y, x + w, y + h), radius=radius, fill=bg, outline=outline_col, width=border)
    crisp_text(img, (x + pad_x - bb[0], y + pad_y - bb[1] + 1), s, font=f, fill=fg, threshold=105)
    return w, h


def _build_palette_image() -> Image.Image:
    pal_img = Image.new("P", (1, 1))
    flat = [c for rgb in PANEL_PALETTE for c in rgb] + [0] * (768 - len(PANEL_PALETTE) * 3)
    pal_img.putpalette(flat)
    return pal_img


def quantize_for_panel(img: Image.Image) -> Image.Image:
    """Quantize an RGB canvas to the 6-colour Spectra palette with Dither.NONE."""
    return img.convert("RGB").quantize(palette=_build_palette_image(), dither=Image.Dither.NONE)


def dither_crop_for_panel(img: Image.Image, size: tuple[int, int]) -> Image.Image:
    """Resize a photographic image (e.g. album art) and Floyd-Steinberg dither it to RGB."""
    resized = img.convert("RGB").resize(size, Image.Resampling.LANCZOS)
    quantized = resized.quantize(palette=_build_palette_image(), dither=Image.Dither.FLOYDSTEINBERG)
    return quantized.convert("RGB")
