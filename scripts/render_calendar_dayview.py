#!/usr/bin/env python3
"""
render_calendar_dayview.py — Editorial Broadsheet + 7-Day Week Ribbon renderer
for the 800x480 Spectra 6 panel.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

import spectra6_print as s6

OUT_DIR = Path(__file__).resolve().parent / "tmp"
OUT_PATH = OUT_DIR / "sidecar_calendar_day_next.png"
SOURCE_PATH = OUT_DIR / "sidecar_calendar_day_source_next.png"
WIDTH = s6.WIDTH
HEIGHT = s6.HEIGHT

BLACK = s6.BLACK
WHITE = s6.WHITE
RED = s6.RED
YELLOW = s6.YELLOW
BLUE = s6.BLUE
GREEN = s6.GREEN
PANEL_PALETTE = s6.PANEL_PALETTE


def _resolve_cal_style(color_val: Any) -> tuple[str, tuple[int, int, int], tuple[int, int, int]]:
    """Return (style_mode, fill_color, text_color) for a calendar color."""
    if isinstance(color_val, str):
        c_low = color_val.strip().lower()
        if c_low == "orange":
            return "orange", RED, BLACK
        if c_low == "green":
            return "solid", GREEN, BLACK
        if c_low == "yellow":
            return "solid", YELLOW, BLACK
        if c_low == "red":
            return "solid", RED, WHITE
        if c_low == "blue":
            return "solid", BLUE, WHITE
        if c_low == "black":
            return "solid", BLACK, WHITE
    if isinstance(color_val, (list, tuple)) and len(color_val) >= 3:
        rgb = [int(x) for x in color_val[:3]]
        if rgb in ([255, 128, 0], [255, 140, 0], [204, 102, 0]):
            return "orange", RED, BLACK
        # Snap to nearest PANEL_PALETTE
        best = min(PANEL_PALETTE, key=lambda p: sum((a - b) ** 2 for a, b in zip(rgb, p)))
        fg = BLACK if best in (GREEN, YELLOW, WHITE) else WHITE
        return "solid", best, fg
    return "solid", BLUE, WHITE


def _format_event_time(ev: dict[str, Any]) -> str:
    if ev.get("all_day"):
        return "ALL DAY"
    start_s = str(ev.get("start") or "")
    end_s = str(ev.get("end") or "")
    try:
        st = datetime.fromisoformat(start_s.replace("Z", "+00:00")).strftime("%H:%M")
        if end_s:
            et = datetime.fromisoformat(end_s.replace("Z", "+00:00")).strftime("%H:%M")
            return f"{st} \u2013 {et}" if st != et else st
        return st
    except Exception:
        if "T" in start_s:
            return start_s.split("T", 1)[1][:5]
        return "ALL DAY"


def _collect_sorted_events(days_raw: list[dict[str, Any]]) -> list[dict[str, Any]]:
    flat_events: list[dict[str, Any]] = []
    for d in days_raw:
        if not isinstance(d, dict):
            continue
        d_str = str(d.get("date") or "").strip()
        try:
            d_dt = datetime.strptime(d_str, "%Y-%m-%d")
            short_date = d_dt.strftime("%a %d %b").upper()
        except Exception:
            short_date = d_str
        day_events: list[tuple[tuple[bool, str], dict[str, Any]]] = []
        for cal in d.get("calendars") or []:
            if not isinstance(cal, dict):
                continue
            c_label = str(cal.get("label") or cal.get("name") or "CALENDAR").upper()
            c_style, c_col, c_fg = _resolve_cal_style(cal.get("color"))
            for ev in cal.get("events") or []:
                if not isinstance(ev, dict):
                    continue
                is_all_day = bool(ev.get("all_day"))
                start_raw = str(ev.get("start") or "")
                day_events.append(
                    (
                        (not is_all_day, start_raw),
                        {
                            "date_str": d_str,
                            "short_date": short_date,
                            "time_str": _format_event_time(ev),
                            "summary": str(ev.get("summary") or "(No Title)").strip(),
                            "detail": str(ev.get("location") or ev.get("description") or "").replace("\n", " ").strip(),
                            "label": c_label,
                            "style": c_style,
                            "color": c_col,
                            "fg": c_fg,
                        },
                    )
                )
        day_events.sort(key=lambda item: item[0])
        flat_events.extend(item[1] for item in day_events)
    return flat_events


def render(payload: dict) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(img)

    today_str = str(payload.get("today") or "").strip()
    try:
        today_dt = datetime.strptime(today_str, "%Y-%m-%d")
    except Exception:
        today_dt = datetime.now(timezone.utc)
        today_str = today_dt.strftime("%Y-%m-%d")

    days_raw = payload.get("days") if isinstance(payload.get("days"), list) else []
    days_by_date: dict[str, dict] = {
        str(d.get("date") or "").strip(): d for d in days_raw if isinstance(d, dict)
    }
    flat_events = _collect_sorted_events(days_raw)

    # --- 1. TOP EDITORIAL MASTHEAD (y=0..56) ---
    draw.rectangle((0, 0, WIDTH, 56), fill=BLACK)
    mast_date = today_dt.strftime("%A \u00b7 %d %B").upper()
    s6.crisp_text(img, (18, 13), s6.fit_text_px(mast_date, s6.ufont(22, "Black"), 570), s6.ufont(22, "Black"), WHITE)
    badge_txt = f"{len(flat_events)} UPCOMING" if flat_events else "CLEAR WEEK"
    s6.pill(img, 608, 13, badge_txt, bg=YELLOW if flat_events else GREEN, fg=BLACK, size=10, pad_x=10, pad_y=5, border=2, outline_col=WHITE)

    # --- 2. 7-DAY WEEK RIBBON (y=66..136) ---
    sx = 16
    sw = 104
    weekend_busy = False
    for i in range(7):
        cell_dt = today_dt + timedelta(days=i)
        cell_date = cell_dt.strftime("%Y-%m-%d")
        dn = cell_dt.strftime("%a").upper()
        dd = cell_dt.strftime("%d")
        is_today = i == 0
        day_obj = days_by_date.get(cell_date, {})
        dots: list[tuple[str, tuple[int, int, int]]] = []
        for cal in day_obj.get("calendars") or []:
            if isinstance(cal, dict) and (cal.get("events") or []):
                st, col, _ = _resolve_cal_style(cal.get("color"))
                dots.append((st, col))
                if cell_dt.isoweekday() in (6, 7):
                    weekend_busy = True

        bx = sx + i * (sw + 6)
        if is_today:
            s6.riso_card(img, (bx, 66, bx + sw, 136), bg=YELLOW, radius=10, shadow=3, border=3)
            s6.crisp_text(img, (bx + 10, 74), "TODAY", s6.mfont(10, True), RED, threshold=100)
        else:
            has_ev = len(dots) > 0
            s6.riso_card(
                img,
                (bx, 66, bx + sw, 136),
                bg=WHITE,
                halftone=(WHITE, YELLOW, "sparse") if has_ev else None,
                radius=10,
                shadow=2 if has_ev else 0,
                border=2,
            )
            s6.crisp_text(img, (bx + 10, 74), dn, s6.mfont(11, True), BLACK, threshold=100)

        s6.crisp_text(img, (bx + 10, 94), dd, s6.ufont(24, "Black"), BLACK)

        dx = bx + sw - 16
        for st, dcol in dots[:3]:
            if st == "orange":
                s6.fill_halftone_box(img, (dx - 6, 74, dx + 6, 86), RED, YELLOW, mode="checker", radius=6, border=2)
            else:
                draw.ellipse((dx - 6, 74, dx + 6, 86), fill=dcol, outline=BLACK, width=2)
            dx -= 15

    # --- 3. EVENT CARDS AREA (y=150..438) ---
    if not flat_events:
        s6.riso_card(img, (24, 158, WIDTH - 24, 424), bg=WHITE, halftone=(WHITE, GREEN, "sparse"), radius=14, shadow=4, border=3)
        s6.crisp_text(img, (185, 240), "NO EVENTS THIS WEEK", s6.ufont(28, "Black"), BLACK)
        s6.crisp_text(img, (235, 290), "ALL CALENDARS CLEAR FOR NEXT 7 DAYS", s6.mfont(13, True), BLACK, threshold=100)
    else:
        shown_events = flat_events[:3]
        num_c = len(shown_events)
        ey = 150
        card_h = 128 if num_c <= 2 else 86
        gap_y = 14 if num_c <= 2 else 10

        for ev in shown_events:
            s6.riso_card(img, (16, ey, 780, ey + card_h), bg=WHITE, radius=12, shadow=4 if num_c <= 2 else 3, border=3)

            # Left colour spine
            if ev["style"] == "orange":
                s6.fill_halftone_box(img, (18, ey + 2, 42, ey + card_h - 2), RED, YELLOW, mode="checker", radius=10, border=0)
            else:
                draw.rounded_rectangle((16, ey, 42, ey + card_h), radius=12, fill=ev["color"], outline=BLACK, width=3)
                draw.rectangle((30, ey + 3, 42, ey + card_h - 3), fill=ev["color"])
            draw.line((42, ey, 42, ey + card_h), fill=BLACK, width=3)

            # Top row inside card: Date pill + Time + Source pill
            pw, _ = s6.pill(img, 56, ey + 10, ev["short_date"], bg=YELLOW, fg=BLACK, size=9, pad_x=8, pad_y=3)
            s6.crisp_text(img, (56 + pw + 12, ey + 12), ev["time_str"], s6.ufont(15, "Black"), BLACK)

            lbl_short = s6.fit_text_px(ev["label"], s6.ufont(9, "Bold"), 150)
            lbl_w = s6.text_size(lbl_short, s6.ufont(9, "Bold"))[0] + 20
            s6.pill(
                img,
                766 - lbl_w,
                ey + 10,
                lbl_short,
                bg=ev["color"],
                fg=ev["fg"],
                size=9,
                pad_x=9,
                pad_y=3,
                halftone=(RED, YELLOW, "checker") if ev["style"] == "orange" else None,
            )

            if num_c <= 2:
                s6.crisp_text(img, (56, ey + 48), s6.fit_text_px(ev["summary"], s6.ufont(22, "Black"), 704), s6.ufont(22, "Black"), BLACK)
                if ev["detail"]:
                    s6.crisp_text(img, (56, ey + 88), s6.fit_text_px(ev["detail"], s6.mfont(12, True), 704), s6.mfont(12, True), BLACK, threshold=100)
            else:
                s6.crisp_text(img, (56, ey + 44), s6.fit_text_px(ev["summary"], s6.ufont(18, "Black"), 704), s6.ufont(18, "Black"), BLACK)

            ey += card_h + gap_y

    # --- 4. BOTTOM EDITORIAL FOOTER (y=446..480) ---
    draw.rectangle((0, 446, WIDTH, HEIGHT), fill=BLACK)
    s6.crisp_text(img, (18, 455), f"AGENDA \u00b7 {len(flat_events)} EVENTS IN 7-DAY WINDOW", s6.mfont(11, True), WHITE, threshold=100)
    wk_txt = "WEEKEND HAS EVENTS" if weekend_busy else "SATURDAY & SUNDAY FREE"
    wk_col = YELLOW if weekend_busy else GREEN
    s6.crisp_text(img, (585, 455), wk_txt, s6.mfont(11, True), wk_col, threshold=100)

    img.info["spectra6_exact"] = True
    return img


def index_for_panel(img: Image.Image) -> Image.Image:
    return s6.quantize_for_panel(img)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--payload", type=Path, default=None)
    args = parser.parse_args()

    if args.payload:
        p = Path(args.payload)
        with p.open("r", encoding="utf-8") as f:
            payload = json.load(f)
    else:
        import sys

        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from nango_calendar_fetch import fetch_payload

        payload = fetch_payload()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    src = render(payload)
    src.save(str(SOURCE_PATH), "PNG")
    panel = index_for_panel(src)
    panel.save(str(OUT_PATH), "PNG", optimize=True)
    print(f"Source: {SOURCE_PATH}")
    print(f"Panel:  {OUT_PATH}")
    print(f"Size:   {panel.size[0]} x {panel.size[1]}, mode={panel.mode}")


if __name__ == "__main__":
    main()
