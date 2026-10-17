#!/usr/bin/env python3
"""
render_jen_coming_home.py — Live Tube-Line / Flight-Tracker Radar Stage
for the 800x480 Spectra 6 panel.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

import spectra6_print as s6

PLUGIN_NAME = "Jen Coming Home"
OUT_DIR = Path(__file__).resolve().parent / "tmp"
OUT_PATH = OUT_DIR / "sidecar_jen_coming_home_next.png"
SOURCE_PATH = OUT_DIR / "sidecar_jen_coming_home_source_next.png"

WIDTH, HEIGHT = s6.WIDTH, s6.HEIGHT
BLACK = s6.BLACK
WHITE = s6.WHITE
RED = s6.RED
YELLOW = s6.YELLOW
BLUE = s6.BLUE
GREEN = s6.GREEN
PANEL_PALETTE = s6.PANEL_PALETTE

try:
    _work_anchor_parts = [float(p) for p in os.getenv("TRMNL_WORK_ANCHOR", "0.0,0.0").split(",")]
    WORK_ANCHOR = (_work_anchor_parts[0], _work_anchor_parts[1])
except (ValueError, IndexError):
    WORK_ANCHOR = (0.0, 0.0)


def _haversine_km(a: tuple[float, float], b: tuple[float, float]) -> float:
    import math

    R = 6371.0
    lat1, lon1 = math.radians(a[0]), math.radians(a[1])
    lat2, lon2 = math.radians(b[0]), math.radians(b[1])
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


def _latlon(s: str) -> tuple[float, float] | None:
    import urllib.parse

    try:
        lat, lon = urllib.parse.unquote(s).split(",")
        return float(lat), float(lon)
    except Exception:
        return None


def coords_from_map_url(url: str) -> tuple[tuple[float, float] | None, tuple[float, float] | None]:
    import urllib.parse

    try:
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        return _latlon(q.get("origin", [""])[0]), _latlon(q.get("destination", [""])[0])
    except Exception:
        return None, None


def data_age_minutes(updated_at: str) -> int | None:
    raw = str(updated_at or "").split("(")[0].strip()
    for fmt in ("%d %b %Y %H:%M", "%d %b %H:%M"):
        try:
            dt = datetime.strptime(raw, fmt)
            if dt.year == 1900:
                dt = dt.replace(year=datetime.now().year)
            return max(0, int((datetime.now() - dt).total_seconds() // 60))
        except Exception:
            continue
    return None


def load_payload(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(raw, dict) and isinstance(raw.get("merge_variables"), dict):
        return raw["merge_variables"]
    return raw if isinstance(raw, dict) else {}


def load_data_from_db() -> dict[str, Any]:
    db_paths = [
        "/var/www/html/database/storage/database.sqlite",
        str(Path.home() / "tmp" / "larapaper.sqlite"),
    ]
    for p in db_paths:
        if Path(p).exists():
            try:
                db = sqlite3.connect(p)
                row = db.execute(
                    "SELECT data_payload, configuration FROM plugins WHERE name = ? ORDER BY id DESC LIMIT 1",
                    (PLUGIN_NAME,),
                ).fetchone()
                db.close()
                if row:
                    raw_payload, raw_cfg = row
                    data = json.loads(raw_payload or "{}")
                    data = data.get("merge_variables", data) if isinstance(data, dict) else {}
                    cfg = json.loads(raw_cfg or "{}")
                    if isinstance(cfg, dict):
                        for k, v in cfg.items():
                            if v not in (None, ""):
                                data.setdefault(k, v)
                    return data
            except Exception as e:
                print(f"DB read warning ({p}): {e}")
    return {}


def _arrival_clock(eta_min: int, updated_at: str) -> str:
    raw = str(updated_at or "").split("(")[0].strip()
    base = None
    for fmt in ("%d %b %Y %H:%M", "%d %b %H:%M"):
        try:
            base = datetime.strptime(raw, fmt)
            break
        except Exception:
            continue
    if base is None:
        base = datetime.now()
    return (base + timedelta(minutes=max(0, eta_min))).strftime("%H:%M")


def render(data: dict[str, Any]) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    d = ImageDraw.Draw(img)

    headline = str(data.get("headline") or data.get("headline_fallback") or "JEN IS HEADING HOME").strip().upper()
    route_label = str(data.get("route_label") or "Work to Home").strip()
    updated_at = str(data.get("updated_at") or "").strip()
    home_prep = str(data.get("home_prep_status") or "Not Needed").strip()
    prep_note = str(data.get("prep_note") or "Sit tight \u00b7 house ready").strip()
    commute_state = str(data.get("commute_state") or "in_progress").strip().upper().replace("_", " ")

    try:
        eta = max(0, int(round(float(data.get("eta_minutes", 12)))))
    except (TypeError, ValueError):
        eta = 12

    try:
        dist = max(0.0, float(data.get("distance_km", 0.0)))
        has_dist = data.get("distance_km") not in (None, "")
    except (TypeError, ValueError):
        dist = 0.0
        has_dist = False

    # Compute progress fraction (0.12 .. 0.92)
    work_anchor = WORK_ANCHOR
    raw_anchor = str(data.get("work_anchor") or "").strip()
    if raw_anchor and "," in raw_anchor:
        try:
            aparts = [float(p) for p in raw_anchor.split(",")]
            work_anchor = (aparts[0], aparts[1])
        except (ValueError, IndexError):
            pass

    cur_pos, home_pos = coords_from_map_url(str(data.get("map_url") or ""))
    if cur_pos and home_pos and work_anchor != (0.0, 0.0):
        total_km = max(1.0, _haversine_km(work_anchor, home_pos))
        rem_km = _haversine_km(cur_pos, home_pos)
        progress = max(0.12, min(0.92, 1.0 - (rem_km / total_km)))
    elif has_dist and dist > 0:
        progress = max(0.12, min(0.92, 1.0 - min(1.0, dist / 25.0)))
    else:
        progress = max(0.12, min(0.92, 1.0 - min(1.0, eta / 40.0)))

    eta_clock = _arrival_clock(eta, updated_at)
    show_prep = str(data.get("show_home_prep", True)).lower() not in ("false", "0", "")
    waypoint_lbl = str(data.get("waypoint_label") or "SECTOR 1").strip().upper()[:11]

    # --- 1. TOP HERO HEADER (y=0..95) ---
    d.rectangle((0, 0, WIDTH, 90), fill=BLUE)
    d.rectangle((0, 90, WIDTH, 95), fill=YELLOW)
    s6.pill(img, 18, 14, "LIVE TRACKER", bg=GREEN, fg=BLACK, size=9, pad_x=10, pad_y=4)
    s6.crisp_text(img, (18, 44), s6.fit_text_px(headline, s6.ufont(26, "Black"), 480), s6.ufont(26, "Black"), WHITE)

    # Split ETA / Arrives Card in top right
    d.rounded_rectangle((514, 12, 784, 78), radius=10, fill=WHITE, outline=BLACK, width=3)
    d.rounded_rectangle((514, 12, 646, 78), radius=10, fill=RED, outline=BLACK, width=3)
    eta_txt = "HOME" if eta == 0 else f"{eta} MIN"
    s6.crisp_text(img, (526, 18), s6.fit_text_px(eta_txt, s6.ufont(24, "Black"), 110), s6.ufont(24, "Black"), WHITE)
    s6.crisp_text(img, (528, 52), "AWAY NOW", s6.mfont(10, True), YELLOW, threshold=100)
    s6.crisp_text(img, (660, 18), "ETA HOME", s6.mfont(10, True), BLACK, threshold=100)
    s6.crisp_text(img, (658, 38), eta_clock, s6.ufont(24, "Black"), BLACK)

    # --- 2. CENTER ROUTE MAP STAGE ---
    stage_bottom = 336 if show_prep else 456
    radar_bottom = 272 if show_prep else 392
    s6.riso_card(img, (16, 110, 780, stage_bottom), bg=WHITE, radius=14, shadow=4, border=3)
    s6.fill_halftone_box(img, (19, 113, 777, radar_bottom), WHITE, BLUE, mode="sparse", radius=11, border=0)
    d.line((16, radar_bottom, 780, radar_bottom), fill=BLACK, width=3)

    track_y = 196 if show_prep else 246
    x_start, x_end = 68, 724
    car_x = int(x_start + (x_end - x_start) * progress)

    d.rounded_rectangle((x_start, track_y - 10, x_end, track_y + 10), radius=10, fill=WHITE, outline=BLACK, width=3)
    d.rounded_rectangle((x_start, track_y - 10, max(x_start + 20, car_x), track_y + 10), radius=10, fill=GREEN, outline=BLACK, width=3)

    # Parse origin/destination labels from route_label case-insensitively
    if " to " in route_label.lower():
        parts = route_label.upper().split(" TO ", 1)
        orig_lbl = parts[0].strip()[:11]
        dest_lbl = parts[1].strip()[:11]
    else:
        orig_lbl, dest_lbl = "START", "DESTINATION"

    waypoints = [
        (68, "WORK", orig_lbl),
        (286, waypoint_lbl, "PASSED" if progress >= 0.35 else "AHEAD"),
        (504, "SECTOR 2", "PASSED" if progress >= 0.68 else "AHEAD"),
        (724, "HOME", dest_lbl),
    ]
    for idx, (wx, wtitle, wsub) in enumerate(waypoints):
        passed = car_x >= wx
        wcol = RED if idx == 0 else YELLOW if idx == 3 else (GREEN if passed else WHITE)
        wfg = WHITE if wcol == RED else BLACK
        d.ellipse((wx - 18, track_y - 18, wx + 18, track_y + 18), fill=wcol, outline=BLACK, width=3)
        d.ellipse((wx - 6, track_y - 6, wx + 6, track_y + 6), fill=wfg)
        d.rounded_rectangle((wx - 50, track_y + 24, wx + 50, track_y + 64), radius=6, fill=WHITE, outline=BLACK, width=2)
        s6.crisp_text(img, (wx - 42, track_y + 28), s6.fit_text_px(wtitle, s6.ufont(10, "Black"), 84), s6.ufont(10, "Black"), BLACK)
        s6.crisp_text(img, (wx - 42, track_y + 45), s6.fit_text_px(wsub, s6.mfont(9, True), 84), s6.mfont(9, True), BLACK, threshold=100)

    # Car Callout Bubble above car_x
    bubble_cx = max(100, min(696, car_x))
    by0 = track_y - 74
    by1 = track_y - 28
    d.rounded_rectangle((bubble_cx - 68, by0, bubble_cx + 68, by1), radius=8, fill=YELLOW, outline=BLACK, width=3)
    d.polygon([(car_x - 8, by1), (car_x + 8, by1), (car_x, by1 + 12)], fill=BLACK)
    dist_callout = f"{dist:.1f} KM LEFT" if has_dist else f"{int(progress * 100)}% DONE"
    s6.crisp_text(img, (bubble_cx - 56, by0 + 6), s6.fit_text_px(dist_callout, s6.ufont(12, "Black"), 112), s6.ufont(12, "Black"), BLACK)
    s6.crisp_text(img, (bubble_cx - 56, by0 + 25), s6.fit_text_px(commute_state, s6.mfont(9, True), 112), s6.mfont(9, True), RED, threshold=100)

    # Car token
    d.rounded_rectangle((car_x - 22, track_y - 18, car_x + 22, track_y + 18), radius=8, fill=BLACK, outline=WHITE, width=2)
    d.rectangle((car_x - 12, track_y - 8, car_x + 12, track_y + 4), fill=YELLOW)

    # Telemetry strip inside stage
    s6.crisp_text(img, (32, radar_bottom + 12), s6.fit_text_px(f"ROUTE: {route_label.upper()}", s6.ufont(15, "Bold"), 560), s6.ufont(15, "Bold"), BLACK)
    age_min = data_age_minutes(updated_at)
    fresh_str = f"UPDATED {updated_at.upper()}" if updated_at else "LIVE TELEMETRY"
    if age_min is not None and age_min > 8:
        fresh_str += f" ({age_min}M OLD)"
    s6.crisp_text(img, (32, radar_bottom + 38), s6.fit_text_px(f"WAZE LIVE \u00b7 {int(progress * 100)}% COMPLETE \u00b7 {fresh_str}", s6.mfont(11, True), 560), s6.mfont(11, True), BLACK, threshold=100)
    s6.pill(img, 608, radar_bottom + 16, "HEADING HOME", bg=GREEN, fg=BLACK, size=9, pad_x=10, pad_y=5)

    if not show_prep:
        img.info["spectra6_exact"] = True
        return img

    # --- 3. BOTTOM HOME-PREP CARD (y=352..464) ---
    prep_l = home_prep.lower()
    if "not" in prep_l:
        prep_title, prep_tint = "ALL SET", GREEN
    elif "need" in prep_l:
        prep_title, prep_tint = "PREP NOW", YELLOW
    elif "active" in prep_l:
        prep_title, prep_tint = "RUNNING", GREEN
    else:
        prep_title, prep_tint = "ALL SET", GREEN

    s6.riso_card(img, (16, 352, 780, 464), bg=WHITE, radius=12, shadow=4, border=3)
    s6.fill_halftone_box(img, (19, 355, 240, 461), WHITE, prep_tint, mode="sparse", radius=9, border=0)
    d.line((240, 352, 240, 464), fill=BLACK, width=3)
    s6.crisp_text(img, (32, 368), "HOME PREP", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (32, 390), prep_title, s6.ufont(24, "Black"), BLACK)
    s6.crisp_text(img, (32, 428), s6.fit_text_px(home_prep.upper(), s6.mfont(11, True), 196), s6.mfont(11, True), BLACK, threshold=100)

    checks = [
        ("CLIMATE", s6.fit_text_px(prep_note.upper(), s6.ufont(11, "Black"), 140), GREEN),
        ("ARRIVAL", f"ETA {eta_clock} ({eta}M)", YELLOW),
        ("STATUS", commute_state[:12] or "ACTIVE", GREEN),
    ]
    cx = 258
    for ctitle, cval, ccol in checks:
        d.rounded_rectangle((cx, 368, cx + 162, 448), radius=8, fill=WHITE, outline=BLACK, width=2)
        d.rectangle((cx, 368, cx + 162, 394), fill=ccol)
        d.line((cx, 394, cx + 162, 394), fill=BLACK, width=2)
        s6.crisp_text(img, (cx + 10, 374), ctitle, s6.mfont(11, True), BLACK, threshold=100)
        s6.crisp_text(img, (cx + 10, 408), s6.fit_text_px(cval, s6.ufont(11, "Black"), 142), s6.ufont(11, "Black"), BLACK)
        cx += 172

    img.info["spectra6_exact"] = True
    return img


def remap(img: Image.Image) -> Image.Image:
    return s6.quantize_for_panel(img)


def main() -> None:
    p = argparse.ArgumentParser(description="Render the Jen Coming Home colour sidecar.")
    p.add_argument("--payload", type=Path, default=None)
    p.add_argument("--output", type=Path, default=OUT_PATH)
    p.add_argument("--source-output", type=Path, default=SOURCE_PATH)
    a = p.parse_args()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.source_output.parent.mkdir(parents=True, exist_ok=True)
    data = load_payload(a.payload) if a.payload else load_data_from_db()
    src = render(data)
    src.save(a.source_output)
    remap(src).save(a.output, optimize=True)
    print(f"Wrote {a.output}")
    print(f"Source {a.source_output}")


if __name__ == "__main__":
    main()
