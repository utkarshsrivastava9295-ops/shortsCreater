"""Render Devanagari (and other complex scripts) using HarfBuzz + FreeType.

Pillow's default text layout does not use HarfBuzz unless libraqm is linked, so Hindi
often appears as replacement boxes. This module shapes text with uharfbuzz and
rasterizes glyphs with freetype-py.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import freetype
import uharfbuzz as hb
from PIL import Image


def layout_pad(size_px: int, stroke_width: int, shadow_off: int) -> int:
    return max(
        size_px // 2 + 4,
        stroke_width * 2 + 4 + shadow_off,
    )


def _shape_width_and_ft_metrics(
    font_path: str,
    font_index: int,
    text: str,
    size_px: int,
) -> tuple[int, freetype.Face, Any]:
    path = str(Path(font_path).resolve())
    blob = hb.Blob.from_file_path(path)
    hb_face = hb.Face(blob, font_index)
    hb_font = hb.Font(hb_face)
    hb_font.scale = (size_px * 64, size_px * 64)

    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, None)

    width_26_6 = sum(pos.x_advance for _, pos in zip(buf.glyph_infos, buf.glyph_positions))
    width_px = max(1, int(math.ceil(width_26_6 / 64.0)))

    ft_face = freetype.Face(path, index=font_index)
    ft_face.set_char_size(height=size_px * 64, width=0, hres=72, vres=72)
    return width_px, ft_face, buf


def shaped_line_extents(
    font_path: str,
    font_index: int,
    text: str,
    size_px: int,
) -> tuple[int, int, int]:
    """Return (width_px, ascender_px, descender_px) for one shaped line."""
    width_px, ft_face, _buf = _shape_width_and_ft_metrics(font_path, font_index, text, size_px)
    asc = max(1, ft_face.size.ascender >> 6)
    desc = max(1, abs(ft_face.size.descender >> 6))
    return width_px, asc, desc


def shaped_line_outer_size(
    font_path: str,
    font_index: int,
    text: str,
    size_px: int,
    *,
    stroke_width: int,
    shadow_off: int,
) -> tuple[int, int]:
    """Outer (w, h) for layout; must match render_shaped_line_rgba padding."""
    width_px, ft_face, _buf = _shape_width_and_ft_metrics(font_path, font_index, text, size_px)
    asc = max(1, ft_face.size.ascender >> 6)
    desc = max(1, abs(ft_face.size.descender >> 6))
    pad = layout_pad(size_px, stroke_width, shadow_off)
    return width_px + 2 * pad, asc + desc + 2 * pad


def render_shaped_line_rgba(
    font_path: str,
    font_index: int,
    text: str,
    size_px: int,
    *,
    fill: tuple[int, int, int, int],
    stroke_width: int = 0,
    stroke_fill: tuple[int, int, int, int] | None = None,
    shadow: bool = False,
    shadow_offset: int = 0,
) -> Image.Image:
    """Single-line RGBA image with shaped glyphs; transparent background."""
    path = str(Path(font_path).resolve())
    blob = hb.Blob.from_file_path(path)
    hb_face = hb.Face(blob, font_index)
    hb_font = hb.Font(hb_face)
    hb_font.scale = (size_px * 64, size_px * 64)

    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, None)

    ft_face = freetype.Face(path, index=font_index)
    ft_face.set_char_size(height=size_px * 64, width=0, hres=72, vres=72)

    asc = max(1, ft_face.size.ascender >> 6)
    desc = max(1, abs(ft_face.size.descender >> 6))
    shadow_off = shadow_offset if shadow else 0
    pad = layout_pad(size_px, stroke_width, shadow_off)
    width_26_6 = sum(pos.x_advance for _, pos in zip(buf.glyph_infos, buf.glyph_positions))
    img_w = int(math.ceil(width_26_6 / 64.0)) + pad * 2
    img_h = asc + desc + pad * 2
    baseline = asc + pad

    fr, fg, fb, fa = fill

    def rasterize_line(
        rgba: tuple[int, int, int, int],
        ox: float,
        oy: float,
    ) -> None:
        r, g, b, a = rgba
        pen_x = float(pad) + ox
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            gid = info.codepoint
            ft_face.load_glyph(gid, freetype.FT_LOAD_RENDER)
            bitmap = ft_face.glyph.bitmap
            left = ft_face.glyph.bitmap_left
            top = ft_face.glyph.bitmap_top
            gx = int(pen_x + pos.x_offset / 64.0 + left)
            gy = int(baseline - top + pos.y_offset / 64.0 + oy)
            for row in range(bitmap.rows):
                for col in range(bitmap.width):
                    v = bitmap.buffer[row * bitmap.pitch + col]
                    if not v:
                        continue
                    px, py = gx + col, gy + row
                    if 0 <= px < img_w and 0 <= py < img_h:
                        av = (v * a) // 255
                        pixels[px, py] = (r, g, b, av)
            pen_x += pos.x_advance / 64.0

    img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
    pixels = img.load()
    assert pixels is not None

    if shadow and shadow_offset > 0:
        rasterize_line((0, 0, 0, 115), float(shadow_offset), float(shadow_offset))

    if stroke_width > 0 and stroke_fill is not None:
        sr, sg, sb, sa = stroke_fill
        # Eight outward offsets (not a filled disk): fast and readable outline.
        o = float(stroke_width)
        for dx, dy in ((-o, 0), (o, 0), (0, -o), (0, o), (-o, -o), (-o, o), (o, -o), (o, o)):
            rasterize_line((sr, sg, sb, sa), dx, dy)

    rasterize_line((fr, fg, fb, fa), 0.0, 0.0)
    return img


def trim_transparent_h(img: Image.Image) -> Image.Image:
    """Crop horizontal empty margins (keeps full vertical extent)."""
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    alpha = img.split()[3]
    bbox = alpha.getbbox()
    if not bbox:
        return img
    return img.crop(bbox)
