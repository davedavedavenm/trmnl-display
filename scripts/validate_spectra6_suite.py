#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
from PIL import Image
import spectra6_print as s6
import render_bus_departures as bus_renderer
import render_sonos_sidecar as sonos_renderer
import render_calendar_dayview as cal_renderer
import render_morning_mashup as mashup_renderer
import render_jen_coming_home as commute_renderer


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


def test_calendar_renderer() -> None:
    payload = {
        "today": "2026-10-17",
        "theme": "light",
        "layout": "featured",
        "days": [
            {
                "date": "2026-10-22",
                "day_name": "Thursday",
                "calendars": [
                    {
                        "name": "fam",
                        "label": "FAMILY_UTC",
                        "color": [0, 255, 0],
                        "events": [
                            {
                                "summary": "Smart meter fitting appointment",
                                "start": "2026-10-22T13:00:00",
                                "end": "2026-10-22T17:00:00",
                                "all_day": False,
                                "description": "British Gas smart meter fitting",
                            }
                        ],
                    },
                    {
                        "name": "out",
                        "label": "OUTLOOK",
                        "color": [255, 140, 0],
                        "events": [
                            {
                                "summary": "Orange Calendar Event",
                                "start": "2026-10-22T16:20:00",
                                "end": "2026-10-22T16:40:00",
                                "all_day": False,
                                "description": "Check orange checkerboard spine",
                            }
                        ],
                    },
                ],
            }
        ],
    }
    src = cal_renderer.render(payload)
    assert src.info.get("spectra6_exact") is True, "calendar must use spectra6_exact"
    panel = cal_renderer.index_for_panel(src)
    _assert_panel_image(panel, "calendar_featured")

    empty_src = cal_renderer.render({"today": "2026-10-17", "days": []})
    _assert_panel_image(cal_renderer.index_for_panel(empty_src), "calendar_empty")

    # Important 5: events on the same day across multiple calendars must sort chronologically
    unsorted_payload = {
        "today": "2026-10-17",
        "days": [
            {
                "date": "2026-10-17",
                "day_name": "Saturday",
                "calendars": [
                    {
                        "name": "late_cal",
                        "label": "LATE",
                        "color": "red",
                        "events": [{"summary": "Afternoon Event", "start": "2026-10-17T17:00:00", "end": "2026-10-17T18:00:00", "all_day": False}],
                    },
                    {
                        "name": "early_cal",
                        "label": "EARLY",
                        "color": "green",
                        "events": [{"summary": "Morning Event", "start": "2026-10-17T09:00:00", "end": "2026-10-17T10:00:00", "all_day": False}],
                    },
                ],
            }
        ],
    }
    flat = cal_renderer._collect_sorted_events(unsorted_payload["days"])
    assert [e["summary"] for e in flat] == ["Morning Event", "Afternoon Event"], f"Expected chronological sort, got {[e['summary'] for e in flat]}"
    print("OK calendar renderer")


def test_morning_mashup_renderer() -> None:
    jen_data = {
        "eta_minutes": 39,
        "route_label": "Wilder Street to Work via M4",
        "distance_km": 29.2,
        "leave_by": "07:15",
        "traffic_state": "Light traffic",
        "weather_temp": 7.0,
        "weather_condition": "Clear",
    }
    quotes = [
        {
            "text": "I would die, and I would die for my friends. I can't believe I almost forgot that I had friends.",
            "character": "Neville Longbottom",
            "book": "Order of the Phoenix",
            "house": "Gryffindor",
        }
    ]
    src = mashup_renderer.render_morning_mashup(jen_data, quotes, {"style": "risograph"}, 0, 0)
    assert src.info.get("spectra6_exact") is True, "morning_mashup must use spectra6_exact"
    panel = mashup_renderer.remap_to_panel_palette(src)
    _assert_panel_image(panel, "morning_mashup")

    # Critical 2: "unknown" / "unavailable" strings for distance_km and weather_temp
    unknown_data = {"eta_minutes": "unknown", "distance_km": "unknown", "weather_temp": "unavailable"}
    src_unk = mashup_renderer.render_morning_mashup(unknown_data, quotes, {"eta_unit_label": "MINS", "show_distance": False}, 0, 0)
    _assert_panel_image(mashup_renderer.remap_to_panel_palette(src_unk), "morning_mashup_unknown")

    # Important 3: long quote scales down font size so it does not truncate with "..." when it fits at 17px/15px
    long_quote = (
        "Youth cannot know how age thinks and feels. But old men are guilty if they forget what it was to be young "
        "and I seem to have forgotten it lately."
    )
    fsize, qlines = mashup_renderer._fit_quote_lines(long_quote)
    assert fsize < 21 and not qlines[-1].endswith("..."), f"Expected scaled font without truncation, got fsize={fsize}, last={qlines[-1]}"
    print("OK morning mashup renderer")


def test_jen_coming_home_renderer() -> None:
    data = {
        "headline": "Heading Home",
        "eta_minutes": 3,
        "route_label": "Bond Street South To Wilder Street",
        "distance_km": 0.8,
        "commute_state": "near_home",
        "heading_home": True,
        "home_prep_status": "Not Needed",
        "prep_note": "Heating 21.5C comfort",
        "updated_at": "17 Oct 17:01",
        "waypoint_label": "Clean Bean",
        "show_home_prep": False,
    }
    src = commute_renderer.render(data)
    assert src.info.get("spectra6_exact") is True, "jen_coming_home must use spectra6_exact"
    panel = commute_renderer.remap(src)
    _assert_panel_image(panel, "jen_coming_home")
    _assert_panel_image(commute_renderer.remap(commute_renderer.render({})), "jen_coming_home_empty")
    print("OK jen coming home renderer")


if __name__ == "__main__":
    test_primitives()
    test_bus_renderer()
    test_sonos_renderer()
    test_calendar_renderer()
    test_morning_mashup_renderer()
    test_jen_coming_home_renderer()
