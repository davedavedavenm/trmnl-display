#!/usr/bin/env python3
"""
render_bus_departures.py — UK Transit Split-Flap / Swiss Station Board renderer
for the 800x480 Spectra 6 panel.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw

import spectra6_print as s6

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = Path(__file__).resolve().parent / "tmp"
OUT_PATH = OUT_DIR / "sidecar_bus_departures_next.png"
SOURCE_PATH = OUT_DIR / "sidecar_bus_departures_source_next.png"
WIDTH = s6.WIDTH
HEIGHT = s6.HEIGHT

LARAPAPER_DB = "/var/www/html/database/storage/database.sqlite"
BUS_PLUGIN_ID = 11

BLACK = s6.BLACK
WHITE = s6.WHITE
RED = s6.RED
YELLOW = s6.YELLOW
BLUE = s6.BLUE
GREEN = s6.GREEN
PANEL_PALETTE = s6.PANEL_PALETTE

NOT_ON_TIME_MINUTES = 2


def load_data() -> dict:
    db_paths = [
        LARAPAPER_DB,
        str(Path.home() / "tmp" / "larapaper.sqlite"),
    ]
    for p in db_paths:
        if Path(p).exists():
            db = sqlite3.connect(p)
            row = db.execute("SELECT data_payload FROM plugins WHERE id = ?", (BUS_PLUGIN_ID,)).fetchone()
            db.close()
            if row and row[0]:
                payload = json.loads(row[0])
                if "merge_variables" in payload:
                    return payload["merge_variables"]
                return payload

    example_path = ROOT / "plugins" / "trmnl-bus-departures" / "payload.example.json"
    if example_path.exists():
        with open(example_path, "r", encoding="utf-8") as f:
            payload = json.load(f)
            if "merge_variables" in payload:
                return payload["merge_variables"]
            return payload

    msg = "Could not find LaraPaper database or example payload."
    raise FileNotFoundError(msg)


def parse_time_minutes(t: str) -> int | None:
    try:
        parts = str(t).strip().split(":")
        return int(parts[0]) * 60 + int(parts[1])
    except (ValueError, IndexError):
        return None


def minutes_diff(a: str, b: str) -> int:
    ma, mb = parse_time_minutes(a), parse_time_minutes(b)
    if ma is None or mb is None:
        return 0
    return abs(ma - mb)


def _route_style(line_name: str) -> tuple[str, tuple[int, int, int], tuple[int, int, int]]:
    ln = str(line_name).strip()
    if ln in {"75", "3"}:
        return "orange", RED, BLACK
    if ln in {"25", "77"}:
        return "solid", YELLOW, BLACK
    if ln in {"74", "2"}:
        return "solid", GREEN, BLACK
    if ln in {"70", "4"}:
        return "solid", BLUE, WHITE
    if ln in {"76", "1", "5"}:
        return "solid", RED, WHITE
    return "solid", YELLOW, BLACK


def render(data: dict) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(img)

    stop_name = str(data.get("stop_name") or data.get("name") or "Bus Stop").strip()
    request_time = str(data.get("request_time") or "").strip()
    try:
        dt = datetime.fromisoformat(request_time)
        time_str = dt.strftime("%H:%M")
        date_str = dt.strftime("%d %b %Y").upper()
    except (ValueError, TypeError):
        dt = datetime.now(timezone.utc)
        time_str = dt.strftime("%H:%M")
        date_str = dt.strftime("%d %b %Y").upper()

    req_mins = parse_time_minutes(time_str)

    # --- 1. HEADER BAR (y=0..72) ---
    draw.rectangle((0, 0, WIDTH, 68), fill=BLACK)
    draw.rectangle((0, 68, WIDTH, 72), fill=YELLOW)

    draw.rounded_rectangle((16, 12, 86, 56), radius=8, fill=YELLOW, outline=WHITE, width=2)
    s6.crisp_text(img, (27, 23), "BUS", s6.ufont(19, "Black"), BLACK)

    stop_upper = s6.fit_text_px(stop_name.upper(), s6.ufont(24, "Black"), 540)
    s6.crisp_text(img, (102, 13), stop_upper, s6.ufont(24, "Black"), WHITE)
    s6.crisp_text(img, (104, 43), f"LIVE DEPARTURE BOARD \u00b7 {date_str}", s6.mfont(11, True), YELLOW, threshold=100)

    draw.rounded_rectangle((668, 12, 784, 56), radius=8, fill=WHITE, outline=YELLOW, width=2)
    s6.crisp_text(img, (682, 20), time_str, s6.ufont(24, "Black"), BLACK)

    # --- 2. COLUMN HEADERS STRIP (y=72..100) ---
    s6.fill_halftone_box(img, (0, 72, WIDTH, 100), WHITE, YELLOW, mode="sparse")
    draw.line((0, 100, WIDTH, 100), fill=BLACK, width=2)
    s6.crisp_text(img, (20, 79), "LINE", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (118, 79), "DESTINATION & SCHEDULE", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (486, 79), "EXPECTED", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (648, 79), "STATUS", s6.mfont(12, True), BLACK, threshold=100)

    departures = (data.get("departures") or {}).get("all") or []
    if not departures:
        s6.riso_card(img, (40, 140, WIDTH - 40, 390), bg=WHITE, halftone=(WHITE, YELLOW, "sparse"), radius=14, shadow=5, border=3)
        s6.crisp_text(img, (180, 220), "NO LIVE DEPARTURES", s6.ufont(28, "Black"), BLACK)
        s6.crisp_text(img, (210, 268), f"LAST POLLED AT {time_str} \u00b7 {stop_name.upper()}", s6.mfont(13, True), BLACK, threshold=100)
    else:
        visible = departures[:4]
        ry = 110
        for dep in visible:
            line = str(dep.get("line_name") or "?").strip()
            direction = str(dep.get("direction") or "Unknown").strip()
            aimed = str(dep.get("aimed_departure_time") or "").strip()
            estimated = str(dep.get("best_departure_estimate") or aimed).strip()
            operator = str(dep.get("operator_name") or dep.get("operator") or "FIRST BUS").strip().upper()

            s6.riso_card(img, (16, ry, 780, ry + 74), bg=WHITE, radius=10, shadow=3, border=3)

            mode_style, bg_col, fg_col = _route_style(line)
            rbox = (26, ry + 10, 102, ry + 64)
            if mode_style == "orange":
                s6.fill_halftone_box(img, rbox, RED, YELLOW, mode="checker", radius=8, border=2, outline_col=BLACK)
            else:
                draw.rounded_rectangle(rbox, radius=8, fill=bg_col, outline=BLACK, width=2)
            s6.crisp_text(img, (38 if len(line) >= 2 else 50, ry + 21), s6.fit_text_px(line, s6.ufont(26, "Black"), 68), s6.ufont(26, "Black"), fg_col)

            dest_fitted = s6.fit_text_px(direction, s6.ufont(21, "Bold"), 354)
            s6.crisp_text(img, (118, ry + 12), dest_fitted, s6.ufont(21, "Bold"), BLACK)

            # Countdown & aimed sub-label
            est_mins = parse_time_minutes(estimated or aimed)
            wait_mins = (est_mins - req_mins) if (est_mins is not None and req_mins is not None and est_mins >= req_mins) else None
            if wait_mins is not None:
                wait_str = "DUE NOW" if wait_mins <= 1 else f"IN {wait_mins} MINS"
                sub_str = f"AIMED {aimed or estimated} \u00b7 {wait_str} \u00b7 {operator}"
            else:
                sub_str = f"SCHEDULED {aimed or '--:--'} \u00b7 {operator}"
            s6.crisp_text(img, (118, ry + 43), s6.fit_text_px(sub_str, s6.mfont(11, True), 354), s6.mfont(11, True), BLACK, threshold=100)

            disp_time = estimated or aimed or "--:--"
            s6.crisp_text(img, (486, ry + 21), disp_time, s6.ufont(24, "Black"), BLACK)

            # Status pill
            if estimated and aimed:
                diff = minutes_diff(estimated, aimed)
                if wait_mins is not None and wait_mins <= 2 and diff <= NOT_ON_TIME_MINUTES:
                    status_txt, scol, sfg = "DUE NOW", YELLOW, BLACK
                elif diff <= NOT_ON_TIME_MINUTES:
                    status_txt, scol, sfg = "ON TIME", GREEN, BLACK
                else:
                    status_txt, scol, sfg = f"LATE +{diff}M", RED, WHITE
            else:
                status_txt, scol, sfg = "SCHED", YELLOW, BLACK

            draw.rounded_rectangle((634, ry + 16, 766, ry + 58), radius=8, fill=scol, outline=BLACK, width=2)
            s6.crisp_text(img, (648, ry + 28), s6.fit_text_px(status_txt, s6.ufont(13, "Black"), 112), s6.ufont(13, "Black"), sfg)
            ry += 84

    # --- 3. FOOTER BAR (y=448..480) ---
    draw.rectangle((0, 448, WIDTH, HEIGHT), fill=BLACK)
    shown = min(4, len(departures))
    s6.crisp_text(img, (18, 457), f"SHOWING NEXT {shown} OF {len(departures)} DEPARTURES \u00b7 {stop_name.upper()}", s6.mfont(11, True), WHITE, threshold=100)
    s6.crisp_text(img, (615, 457), "LIVE TRANSPORTAPI", s6.mfont(11, True), YELLOW, threshold=100)

    img.info["spectra6_exact"] = True
    return img


def index_for_panel(img: Image.Image) -> Image.Image:
    return s6.quantize_for_panel(img)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    data = load_data()
    src = render(data)
    src.save(str(SOURCE_PATH), "PNG")
    panel = index_for_panel(src)
    panel.save(str(OUT_PATH), "PNG", optimize=True)
    print(f"Source: {SOURCE_PATH}")
    print(f"Panel:  {OUT_PATH}")
    print(f"Size:   {panel.size[0]} x {panel.size[1]}, mode={panel.mode}")


if __name__ == "__main__":
    main()
