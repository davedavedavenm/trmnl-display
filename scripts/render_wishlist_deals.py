#!/usr/bin/env python3
"""
render_wishlist_deals.py — Spectra 6-colour Risograph board for PriceBuddy Wishlist Deals (800x480).
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw

import spectra6_print as s6

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_URL = os.getenv("PRICEBUDDY_DEALS_URL", "http://192.168.1.113:8099/deals.json?limit=8")
OUT_DIR = Path(__file__).resolve().parent / "tmp"
OUT_PATH = OUT_DIR / "sidecar_wishlist_deals_next.png"

BLACK = s6.BLACK
WHITE = s6.WHITE
RED = s6.RED
YELLOW = s6.YELLOW
BLUE = s6.BLUE
GREEN = s6.GREEN


def load_deals_payload(url: str | None = None, payload_file: Path | None = None) -> dict[str, Any]:
    if payload_file and payload_file.exists():
        return json.loads(payload_file.read_text(encoding="utf-8"))
    target_url = url or DEFAULT_URL
    try:
        req = urllib.request.Request(target_url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except Exception:
        example = ROOT / "plugins" / "trmnl-wishlist-deals" / "payload.example.json"
        if example.exists():
            return json.loads(example.read_text(encoding="utf-8"))
        raise


def _cat_colors(category: str) -> tuple[tuple[int, int, int], tuple[int, int, int]]:
    c = category.strip().lower()
    if "tool" in c:
        return BLUE, WHITE
    if "home" in c:
        return GREEN, BLACK
    if "cook" in c:
        return RED, WHITE
    return YELLOW, BLACK


def _draw_mini_sparkline(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    points: list[list[Any]],
    target: float | None,
    is_atl: bool,
) -> None:
    x0, y0, x1, y1 = box
    draw.rectangle((x0, y0, x1, y1), fill=WHITE, outline=BLACK, width=1)
    vals = [float(p[1]) for p in points[-30:] if len(p) >= 2]
    if not vals:
        return
    if len(vals) == 1:
        vals = [vals[0], vals[0]]

    ref = list(vals)
    if target is not None:
        ref.append(float(target))
    vmin, vmax = min(ref), max(ref)
    span = max(vmax - vmin, max(vmax * 0.08, 0.5))
    ymin = max(0.0, vmin - span * 0.12)
    ymax = vmax + span * 0.12

    px0, py0, px1, py1 = x0 + 5, y0 + 5, x1 - 5, y1 - 5

    def y_of(v: float) -> int:
        ratio = (v - ymin) / max(ymax - ymin, 0.01)
        return int(round(py1 - ratio * (py1 - py0)))

    if target is not None:
        ty = y_of(float(target))
        for dx in range(px0, px1, 6):
            draw.line([(dx, ty), (min(dx + 3, px1), ty)], fill=RED, width=1)

    n = len(vals)
    coords = [
        (int(round(px0 + (idx / max(n - 1, 1)) * (px1 - px0))), y_of(v))
        for idx, v in enumerate(vals)
    ]
    draw.line(coords, fill=BLUE, width=2)
    lx, ly = coords[-1]
    dot_col = RED if is_atl else GREEN
    draw.ellipse((lx - 3, ly - 3, lx + 3, ly + 3), fill=dot_col, outline=BLACK, width=1)


def render_deals_board(payload: dict[str, Any], out_path: Path = OUT_PATH) -> Path:
    img = Image.new("RGB", (s6.WIDTH, s6.HEIGHT), WHITE)
    s6.paper_background(img, dot_color=YELLOW, step=6)
    draw = ImageDraw.Draw(img)

    counts = payload.get("counts") or {}
    deals = list(payload.get("deals") or [])[:5]
    gen_raw = str(payload.get("generated_at") or "")
    try:
        updated_str = datetime.fromisoformat(gen_raw).strftime("%d %b %H:%M")
    except ValueError:
        updated_str = datetime.now().strftime("%d %b %H:%M")

    # Header bar
    f_head = s6.ufont(24, "Bold")
    f_meta = s6.mfont(12, bold=True)
    f_row_title = s6.ufont(15, "Bold")
    f_row_sub = s6.mfont(11, bold=False)
    f_price = s6.ufont(20, "Bold")

    s6.crisp_text(img, (22, 18), "WISHLIST DEALS", f_head, fill=BLACK)
    atl_cnt = int(counts.get("all_time_lows") or 0)
    deals_cnt = int(counts.get("deals_now") or len(deals))

    px = 340
    w1, _ = s6.pill(img, px, 21, f"{deals_cnt} DEALS", bg=GREEN, fg=BLACK, size=11, pad_x=10, pad_y=4)
    px += w1 + 10
    if atl_cnt > 0:
        w2, _ = s6.pill(img, px, 21, f"{atl_cnt} ALL-TIME LOW", bg=RED, fg=WHITE, size=11, pad_x=10, pad_y=4)
        px += w2 + 10
    s6.crisp_text(img, (680, 27), updated_str, f_meta, fill=BLACK)
    draw.line([(20, 62), (780, 62)], fill=BLACK, width=3)

    if not deals:
        s6.riso_card(img, (24, 90, 776, 390), bg=WHITE, radius=12, shadow=4, border=3)
        s6.crisp_text(img, (170, 225), "NO ACTIVE WISHLIST DEALS BELOW TARGET", f_row_title, fill=BLACK)
    else:
        for idx, deal in enumerate(deals):
            y0 = 72 + idx * 74
            y1 = y0 + 66
            s6.riso_card(img, (20, y0, 780, y1), bg=WHITE, radius=10, shadow=3, border=2)

            cat = str(deal.get("category") or "Wishlist")
            cat_bg, cat_fg = _cat_colors(cat)
            draw.rectangle((22, y0 + 4, 30, y1 - 4), fill=cat_bg)

            title = s6.fit_text_px(str(deal.get("title") or "Unknown"), f_row_title, max_width=408)
            s6.crisp_text(img, (40, y0 + 10), title, f_row_title, fill=BLACK)

            bx = 40
            cw, _ = s6.pill(img, bx, y0 + 36, cat.upper(), bg=cat_bg, fg=cat_fg, size=9, pad_x=7, pad_y=2, border=1)
            bx += cw + 8

            if deal.get("voucher"):
                vw, _ = s6.pill(img, bx, y0 + 36, "VOUCHER", bg=YELLOW, fg=BLACK, size=9, pad_x=7, pad_y=2, border=1)
                bx += vw + 8

            sub_parts = []
            if deal.get("effective_target") is not None:
                sub_parts.append(f"Tgt £{float(deal['effective_target']):.2f}")
            if deal.get("median_60d") is not None:
                sub_parts.append(f"Med £{float(deal['median_60d']):.2f}")
            sub_txt = s6.fit_text_px(" · ".join(sub_parts), f_row_sub, max_width=max(40, 448 - bx))
            if sub_txt:
                s6.crisp_text(img, (bx, y0 + 40), sub_txt, f_row_sub, fill=BLACK)

            _draw_mini_sparkline(
                draw,
                (458, y0 + 9, 622, y0 + 57),
                deal.get("daily_points") or [],
                deal.get("effective_target"),
                bool(deal.get("is_atl")),
            )

            price_str = f"£{float(deal.get('current_price') or 0):.2f}"
            pw, _ = s6.text_size(price_str, f_price)
            s6.crisp_text(img, (768 - pw, y0 + 8), price_str, f_price, fill=BLACK)

            is_atl = bool(deal.get("is_atl"))
            pct = deal.get("pct_vs_median")
            if is_atl:
                badge_txt = f"ATL {pct:+.0f}%" if pct is not None else "ALL-TIME LOW"
                badge_bg, badge_fg = RED, WHITE
            elif pct is not None:
                badge_txt = f"{pct:+.0f}% vs 60d"
                badge_bg, badge_fg = (RED, WHITE) if float(pct) <= -25 else ((GREEN, BLACK) if float(pct) <= -10 else (YELLOW, BLACK))
            else:
                badge_txt = "BELOW TARGET"
                badge_bg, badge_fg = GREEN, BLACK

            bf = s6.ufont(9, "Bold")
            btw = s6.text_size(badge_txt, bf)[0] + 16
            s6.pill(img, 768 - btw, y0 + 36, badge_txt, bg=badge_bg, fg=badge_fg, size=9, pad_x=8, pad_y=2, border=1)

    # Footer
    draw.line([(20, 444), (780, 444)], fill=BLACK, width=2)
    tracked = int(counts.get("tracked") or 0)
    s6.crisp_text(img, (22, 452), f"PriceBuddy · {tracked} tracked · {deals_cnt} below target", f_meta, fill=BLACK)
    s6.crisp_text(img, (570, 452), "prices.magnusfamily.co.uk", s6.mfont(12, bold=False), fill=BLACK)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    quantized = s6.quantize_for_panel(img)
    quantized.save(out_path, format="PNG")
    return out_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL)
    parser.add_argument("--payload", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=OUT_PATH)
    args = parser.parse_args()

    payload = load_deals_payload(url=args.url, payload_file=args.payload)
    out = render_deals_board(payload, out_path=args.out)
    print(f"Rendered {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
