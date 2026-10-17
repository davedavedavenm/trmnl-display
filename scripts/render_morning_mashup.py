#!/usr/bin/env python3
"""
render_morning_mashup.py — Cockpit Telemetry + Wizarding Folio renderer
for the 800x480 Spectra 6 panel.
"""
from __future__ import annotations

import argparse
import json
import random
import sqlite3
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

import spectra6_print as s6

ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "trmnl-jen-morning"
HP_PLUGIN_DIR = ROOT / "plugins" / "trmnl-hp-quotes"
QUOTES_PATH = HP_PLUGIN_DIR / "quotes.json"
DEFAULT_PAYLOAD = PLUGIN_DIR / "payload.example.json"
OUT_DIR = Path(__file__).resolve().parent / "tmp"
OUT_PATH = OUT_DIR / "sidecar_morning_mashup_next.png"
SOURCE_PATH = OUT_DIR / "sidecar_morning_mashup_source_next.png"
WIDTH = s6.WIDTH
HEIGHT = s6.HEIGHT

BLACK = s6.BLACK
WHITE = s6.WHITE
RED = s6.RED
YELLOW = s6.YELLOW
BLUE = s6.BLUE
GREEN = s6.GREEN
PANEL_PALETTE = s6.PANEL_PALETTE

BOOK_SHORT = {
    "Philosopher's Stone": "PS",
    "Chamber of Secrets": "CS",
    "Prisoner of Azkaban": "PA",
    "Goblet of Fire": "GF",
    "Order of the Phoenix": "OP",
    "Half-Blood Prince": "HBP",
    "Deathly Hallows": "DH",
}


def load_quotes() -> list[dict[str, Any]]:
    base_dir = Path(__file__).resolve().parent
    paths = [
        base_dir / "quotes.json",
        base_dir.parent / "plugins" / "trmnl-hp-quotes" / "quotes.json",
        Path("/home/dave/trmnl-display-scripts/quotes.json"),
    ]
    for p in paths:
        if p.exists():
            with p.open("r", encoding="utf-8") as f:
                return json.load(f)
    raise FileNotFoundError("Could not find quotes.json in search paths.")


def pick_random_quote(quotes: list[dict[str, Any]]) -> dict[str, Any]:
    if not quotes:
        return {
            "text": "It does not do to dwell on dreams and forget to live.",
            "character": "Albus Dumbledore",
            "book": "Philosopher's Stone",
            "house": "Gryffindor",
        }
    return random.choice(quotes)


def load_payload(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict) and isinstance(raw.get("merge_variables"), dict):
        return raw["merge_variables"]
    if isinstance(raw, dict):
        return raw
    return {}


def load_data_from_db() -> tuple[dict[str, Any], dict[str, Any], int]:
    db_paths = [
        "/var/www/html/database/storage/database.sqlite",
        str(Path.home() / "tmp" / "larapaper.sqlite"),
    ]
    data: dict[str, Any] = {}
    config: dict[str, Any] = {}
    dark_mode = 0
    for p in db_paths:
        if Path(p).exists():
            try:
                db = sqlite3.connect(p)
                cursor = db.cursor()
                row = cursor.execute("SELECT data_payload, configuration, dark_mode FROM plugins WHERE id = 24").fetchone()
                db.close()
                if row:
                    raw_payload, raw_config, dark_val = row
                    if raw_payload:
                        payload_data = json.loads(raw_payload)
                        data = payload_data.get("merge_variables", payload_data)
                    if raw_config:
                        config = json.loads(raw_config)
                    dark_mode = dark_val or 0
                    break
            except Exception as e:
                print(f"Error loading from DB {p}: {e}")

    if not data and DEFAULT_PAYLOAD.exists():
        try:
            with DEFAULT_PAYLOAD.open("r", encoding="utf-8") as f:
                raw = json.load(f)
                data = raw.get("merge_variables", raw)
        except Exception:
            data = {}

    return data, config, dark_mode


def _house_palette(house_raw: str | None) -> tuple[str, tuple[int, int, int], tuple[int, int, int], tuple[int, int, int], tuple[int, int, int]]:
    h = str(house_raw or "gryffindor").strip().lower()
    if h == "slytherin":
        return "SLYTHERIN", GREEN, WHITE, BLACK, GREEN
    if h == "ravenclaw":
        return "RAVENCLAW", BLUE, YELLOW, WHITE, BLUE
    if h == "hufflepuff":
        return "HUFFLEPUFF", YELLOW, BLACK, BLACK, RED
    return "GRYFFINDOR", RED, YELLOW, WHITE, RED


def _safe_float(val: Any) -> float | None:
    try:
        if val in (None, "", "unknown", "unavailable", "?"):
            return None
        return float(val)
    except (TypeError, ValueError):
        return None


def _fit_quote_lines(q_text: str) -> tuple[int, list[str]]:
    for fsize in (21, 19, 17, 15, 13):
        qf = s6.ufont(fsize, "Bold")
        full_lines = s6.wrap_text_px(q_text, qf, 304, max_lines=99)
        if len(full_lines) <= 6:
            return fsize, full_lines
    return 13, s6.wrap_text_px(q_text, s6.ufont(13, "Bold"), 304, max_lines=6)


def render_morning_mashup(
    jen_data: dict[str, Any],
    quotes: list[dict[str, Any]],
    config: dict[str, Any],
    left_dark_mode: int = 0,
    hp_dark_mode: int = 0,
) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(img)
    cfg = config if isinstance(config, dict) else {}

    # --- 1. LEFT HALF (x=0..398): COBALT BLUE TELEMETRY STAGE ---
    draw.rectangle((0, 0, 398, HEIGHT), fill=BLUE)
    draw.rectangle((398, 0, 402, HEIGHT), fill=BLACK)

    headline_fb = str(cfg.get("headline_fallback") or "Home -> Work").strip()
    route_raw = str(jen_data.get("route_label") or jen_data.get("route_summary") or headline_fb).strip()
    dist_unit = str(cfg.get("distance_unit_label") or "KM").strip().upper()
    show_dist = str(cfg.get("show_distance", True)).lower() not in ("false", "0", "")
    dist_num = _safe_float(jen_data.get("distance_km"))
    dist_str = f"{dist_num:.1f} {dist_unit}" if (dist_num is not None and show_dist) else f"-- {dist_unit}"

    eta_num = _safe_float(jen_data.get("eta_minutes"))
    if eta_num is not None:
        eta_int = int(round(eta_num))
        eta_str = str(eta_int)
    else:
        eta_int = 30
        eta_str = "--"

    eta_unit_lbl = str(cfg.get("eta_unit_label") or "MINUTES").strip().upper()
    eta_lbl = str(cfg.get("eta_label") or "COMMUTE").strip().upper()
    leave_by = str(jen_data.get("leave_by") or jen_data.get("recommended_departure") or "07:15").strip()
    traffic_str = str(jen_data.get("traffic_state") or jen_data.get("traffic_status") or jen_data.get("commute_state") or "LIGHT TRAFFIC").strip().upper()
    w_temp_num = _safe_float(jen_data.get("weather_temp") or jen_data.get("temperature"))
    w_temp_str = f"{w_temp_num:.0f}\u00b0C" if w_temp_num is not None else ""
    w_cond = str(jen_data.get("weather_condition") or jen_data.get("status_note") or "ON-TIME ARRIVAL").strip().upper()

    # Top Route Header Card
    draw.rounded_rectangle((16, 14, 382, 72), radius=10, fill=BLACK, outline=WHITE, width=2)
    pw, _ = s6.pill(img, 26, 25, s6.fit_text_px(eta_lbl, s6.ufont(9, "Bold"), 90), bg=YELLOW, fg=BLACK, size=9, pad_x=8, pad_y=4)
    rx = max(124, 26 + pw + 10)
    route_short = s6.fit_text_px(route_raw.upper(), s6.ufont(15, "Black"), 372 - rx)
    s6.crisp_text(img, (rx, 21), route_short, s6.ufont(15, "Black"), WHITE)
    sub_route = f"DISTANCE {dist_str} \u00b7 LIVE ETA" if show_dist else "LIVE WAZE TELEMETRY"
    s6.crisp_text(img, (rx, 45), s6.fit_text_px(sub_route, s6.mfont(11, True), 372 - rx), s6.mfont(11, True), YELLOW, threshold=100)

    # Main Telemetry Dial Card (y=86..312)
    s6.riso_card(img, (16, 86, 382, 312), bg=WHITE, radius=14, shadow=4, border=3)
    bbox = (98, 102, 300, 304)
    draw.arc(bbox, start=135, end=405, fill=BLACK, width=18)
    ratio = max(0.08, min(1.0, eta_int / 60.0))
    fill_end = int(135 + 270 * ratio)
    arc_col = GREEN if eta_int <= 35 else YELLOW if eta_int <= 48 else RED
    draw.arc((100, 104, 298, 302), start=135, end=fill_end, fill=arc_col, width=14)

    eta_font = s6.ufont(58 if len(eta_str) <= 2 else 44, "Black")
    ew, _ = s6.text_size(eta_str, eta_font)
    s6.crisp_text(img, (199 - ew // 2, 152), eta_str, eta_font, BLACK)
    uw, _ = s6.text_size(eta_unit_lbl, s6.mfont(14, True))
    s6.crisp_text(img, (199 - uw // 2, 224), eta_unit_lbl, s6.mfont(14, True), BLUE, threshold=100)
    s6.crisp_text(img, (96, 268), "0m", s6.mfont(11, True), BLACK, threshold=100)
    s6.crisp_text(img, (274, 268), "60m+", s6.mfont(11, True), BLACK, threshold=100)

    t_short = s6.fit_text_px(traffic_str, s6.ufont(9, "Bold"), 140)
    tw_p = s6.text_size(t_short, s6.ufont(9, "Bold"))[0] + 18
    s6.pill(img, 199 - tw_p // 2, 268, t_short, bg=arc_col, fg=BLACK if arc_col != RED else WHITE, size=9, pad_x=9, pad_y=4)

    # Bottom Leave-By & Status Ticket (y=328..462)
    s6.riso_card(img, (16, 328, 382, 462), bg=YELLOW, radius=12, shadow=4, border=3)
    draw.line((204, 340, 204, 450), fill=BLACK, width=2)
    s6.crisp_text(img, (30, 342), "LEAVE BY", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (30, 366), s6.fit_text_px(leave_by, s6.ufont(30, "Black"), 162), s6.ufont(30, "Black"), BLACK)
    s6.crisp_text(img, (30, 420), "TARGET DEPARTURE", s6.mfont(10, True), BLACK, threshold=100)

    s6.crisp_text(img, (218, 342), "ROUTE STATUS", s6.mfont(11, True), BLACK, threshold=100)
    hero_right = w_temp_str if w_temp_str else f"{dist_str}"
    s6.crisp_text(img, (218, 368), s6.fit_text_px(hero_right, s6.ufont(24, "Black"), 150), s6.ufont(24, "Black"), RED)
    s6.crisp_text(img, (218, 408), s6.fit_text_px(w_cond, s6.mfont(10, True), 152), s6.mfont(10, True), BLACK, threshold=100)
    s6.crisp_text(img, (218, 428), "WAZE TELEMETRY", s6.mfont(10, True), BLACK, threshold=100)

    # --- 2. RIGHT HALF (x=402..800): WIZARDING LITERARY FOLIO ---
    q = pick_random_quote(quotes)
    q_text = str(q.get("text") or "").strip()
    q_char = str(q.get("character") or "Unknown").strip()
    q_book = str(q.get("book") or "").strip()
    h_name, h_bg, h_stripe, h_fg, h_accent = _house_palette(q.get("house"))

    s6.fill_halftone_box(img, (402, 0, WIDTH, HEIGHT), WHITE, YELLOW, mode="sparse")
    draw.rectangle((402, 0, WIDTH, 64), fill=h_bg)
    for sx in range(420, WIDTH, 60):
        draw.rectangle((sx, 50, sx + 30, 64), fill=h_stripe)
    draw.line((402, 64, WIDTH, 64), fill=BLACK, width=3)

    s6.pill(img, 420, 14, h_name, bg=YELLOW if h_bg != YELLOW else WHITE, fg=BLACK, size=11, pad_x=12, pad_y=5)
    s6.crisp_text(img, (590, 21), "DAILY WIZARDING FOLIO", s6.mfont(11, True), h_fg, threshold=100)

    # Double-ruled Literary Card
    s6.riso_card(img, (420, 82, 782, 454), bg=WHITE, radius=12, shadow=4, border=3)
    draw.rounded_rectangle((428, 90, 774, 446), radius=8, fill=None, outline=h_accent, width=2)

    draw.rectangle((442, 102, 452, 120), fill=h_accent)
    draw.rectangle((458, 102, 468, 120), fill=h_accent)

    fsize, qlines = _fit_quote_lines(q_text)
    qf = s6.ufont(fsize, "Bold")
    qy = 132
    line_step = max(24, fsize + 14)
    for ql in qlines:
        s6.crisp_text(img, (452, qy), ql, qf, BLACK)
        qy += line_step

    draw.line((452, 376, 750, 376), fill=BLACK, width=2)
    draw.polygon([(595, 376), (601, 370), (607, 376), (601, 382)], fill=h_accent)

    s6.crisp_text(img, (452, 392), s6.fit_text_px(q_char.upper(), s6.ufont(14, "Black"), 304), s6.ufont(14, "Black"), BLACK)
    book_lbl = BOOK_SHORT.get(q_book, q_book).upper() if q_book else "HARRY POTTER"
    s6.crisp_text(img, (452, 416), s6.fit_text_px(f"{book_lbl} \u00b7 {h_name}", s6.mfont(11, True), 304), s6.mfont(11, True), h_accent, threshold=100)

    img.info["spectra6_exact"] = True
    return img


def remap_to_panel_palette(img: Image.Image) -> Image.Image:
    return s6.quantize_for_panel(img)


def build(payload_path: Path | None = None, style: str = "split_contrast") -> Image.Image:
    if payload_path is not None:
        data = load_payload(payload_path)
        config: dict[str, Any] = {"style": style}
        db_dark_mode = 0
    else:
        data, config, db_dark_mode = load_data_from_db()
    quotes = load_quotes()
    return render_morning_mashup(data, quotes, config, db_dark_mode, 0)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render the morning mashup (Jen Morning + HP quote) to a Spectra 6 indexed PNG.")
    parser.add_argument("--payload", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=OUT_PATH)
    parser.add_argument("--source-output", type=Path, default=SOURCE_PATH)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument(
        "--style",
        type=str,
        default="split_contrast",
        choices=[
            "swiss_typographic",
            "infographic_timeline",
            "bauhaus_geometric",
            "automotive_hud",
            "minimalist",
            "dark_tech",
            "split_contrast",
            "bento_grid",
            "risograph",
        ],
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if args.seed is not None:
        random.seed(args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.source_output.parent.mkdir(parents=True, exist_ok=True)

    source = build(args.payload, args.style)
    source.save(args.source_output)
    remapped = remap_to_panel_palette(source)
    remapped.save(args.output, optimize=True)
    print(f"Wrote {args.output}")
    print(f"Source {args.source_output}")


if __name__ == "__main__":
    main()
