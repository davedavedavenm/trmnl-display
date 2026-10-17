#!/usr/bin/env python3
from __future__ import annotations

from PIL import Image
import spectra6_print as s6


def test_primitives() -> None:
    canvas = Image.new("RGB", (s6.WIDTH, s6.HEIGHT), s6.WHITE)
    s6.riso_card(canvas, (10, 10, 200, 100), bg=s6.WHITE, halftone=(s6.WHITE, s6.YELLOW, "sparse"))
    s6.pill(canvas, 20, 20, "TEST", bg=s6.GREEN, fg=s6.BLACK)
    s6.crisp_text(canvas, (20, 50), "Hello Spectra", s6.ufont(20, "Black"), s6.BLACK)
    out = s6.quantize_for_panel(canvas)
    assert out.mode == "P"
    assert out.size == (800, 480)
    colors = {rgb for _, rgb in (out.convert("RGB").getcolors(maxcolors=256) or [])}
    assert colors <= set(s6.PANEL_PALETTE)
    assert s6.fit_text_px("A very long string that must truncate", s6.ufont(24, "Black"), 120).endswith("...")
    lines = s6.wrap_text_px("One two three four five six seven eight nine ten", s6.ufont(20, "Bold"), 180, max_lines=3)
    assert 1 <= len(lines) <= 3
    print("OK spectra6_print primitives")


if __name__ == "__main__":
    test_primitives()
