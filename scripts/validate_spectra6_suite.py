#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from PIL import Image
import spectra6_print as s6
import render_bus_departures as bus_renderer
import render_sonos_sidecar as sonos_renderer


def _assert_panel_image(img: Image.Image, label: str) -> None:
    assert img.mode == "P", f"{label}: expected mode P, got {img.mode}"
    assert img.size == (800, 480), f"{label}: expected 800x480, got {img.size}"
    colors = {rgb for _, rgb in (img.convert("RGB").getcolors(maxcolors=256) or [])}
    extra = colors - set(s6.PANEL_PALETTE)
    assert not extra, f"{label}: non-palette colours found: {extra}"


def test_primitives() -> None:
    canvas = Image.new("RGB", (s6.WIDTH, s6.HEIGHT), s6.WHITE)
    s6.riso_card(canvas, (10, 10, 200, 100), bg=s6.WHITE, halftone=(s6.WHITE, s6.YELLOW, "sparse"))
    s6.pill(canvas, 20, 20, "TEST", bg=s6.GREEN, fg=s6.BLACK)
    s6.crisp_text(canvas, (20, 50), "Hello Spectra", s6.ufont(20, "Black"), s6.BLACK)
    out = s6.quantize_for_panel(canvas)
    _assert_panel_image(out, "primitives")
    assert s6.fit_text_px("A very long string that must truncate", s6.ufont(24, "Black"), 120).endswith("...")
    lines = s6.wrap_text_px("One two three four five six seven eight nine ten", s6.ufont(20, "Bold"), 180, max_lines=3)
    assert 1 <= len(lines) <= 3
    print("OK spectra6_print primitives")


def test_bus_renderer() -> None:
    sample = {
        "name": "Stokes Croft",
        "request_time": "2026-10-17T09:20:00+01:00",
        "departures": {
            "all": [
                {"line_name": "75", "direction": "Cribbs Causeway via Horfield", "aimed_departure_time": "09:21", "best_departure_estimate": "09:21"},
                {"line_name": "25", "direction": "Eastgate Centre", "aimed_departure_time": "09:25", "best_departure_estimate": "09:25"},
                {"line_name": "74", "direction": "Bristol Parkway Station", "aimed_departure_time": "09:25", "best_departure_estimate": "09:29"},
                {"line_name": "70", "direction": "UWE Frenchay", "aimed_departure_time": "09:30", "best_departure_estimate": "09:30"},
            ]
        },
    }
    src = bus_renderer.render(sample)
    assert src.info.get("spectra6_exact") is True, "bus_renderer must use spectra6_exact"
    panel = bus_renderer.index_for_panel(src)
    _assert_panel_image(panel, "bus_sample")

    empty_src = bus_renderer.render({"name": "Stokes Croft", "departures": {"all": []}})
    empty_panel = bus_renderer.index_for_panel(empty_src)
    _assert_panel_image(empty_panel, "bus_empty")
    print("OK bus renderer")


def test_sonos_renderer() -> None:
    tmp_dir = Path(__file__).resolve().parent / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    out_p = tmp_dir / "test_sonos_panel.png"
    src_p = tmp_dir / "test_sonos_source.png"
    payload = {
        "title": "So What (Remastered 2026 Edition With Extra Long Title)",
        "artist": "Miles Davis Sextet",
        "album": "Kind of Blue",
        "state": "PLAYING",
        "room_name": "Living Room",
        "source": "Spotify Connect",
        "updated_at": "17 Oct 11:24",
        "group_rooms": ["Living Room", "Kitchen"],
        "next_tracks": [
            {"title": "Freddie Freeloader", "artist": "Miles Davis"},
            {"title": "Blue in Green", "artist": "Miles Davis"},
        ],
    }
    sonos_renderer.render(payload, out_p, src_p)
    with Image.open(out_p) as panel:
        _assert_panel_image(panel, "sonos_playing")
    sonos_renderer.render({}, out_p, src_p)
    with Image.open(out_p) as panel_empty:
        _assert_panel_image(panel_empty, "sonos_empty")
    out_p.unlink(missing_ok=True)
    src_p.unlink(missing_ok=True)
    print("OK sonos renderer")


if __name__ == "__main__":
    test_primitives()
    test_bus_renderer()
    test_sonos_renderer()
