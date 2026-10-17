#!/usr/bin/env python3
"""
render_sonos_sidecar.py — Blue Note / Teenage Engineering Hi-Fi Sleeve renderer
for the 800x480 Spectra 6 panel.

Reads the current Sonos payload + plugin config from LaraPaper's DB (or --payload),
renders photographic album art isolated inside the 238x238 jacket frame, and renders
all UI chrome with exact 6-colour Spectra pigments and 1-bit thresholded typography.
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

import spectra6_print as s6

W, H = s6.WIDTH, s6.HEIGHT
BLACK = s6.BLACK
WHITE = s6.WHITE
RED = s6.RED
GREEN = s6.GREEN
BLUE = s6.BLUE
YELLOW = s6.YELLOW
PANEL_PALETTE = s6.PANEL_PALETTE

SCRIPT_DIR = Path(__file__).resolve().parent
OUT_DIR = SCRIPT_DIR / "tmp"
OUT_NAME = "sidecar_sonos_local_next.png"
SOURCE_NAME = "sidecar_sonos_local_source_next.png"

LARAPAPER_CONTAINER = os.getenv("TRMNL_LARAPAPER_CONTAINER", "larapaper-app-1")
PLUGIN_NAME = os.getenv("TRMNL_SONOS_PLUGIN_NAME", "Sonos Local")


def load_payload_from_db() -> dict:
    """Read the latest Sonos payload + plugin config from LaraPaper's DB."""
    php = (
        "require '/var/www/html/vendor/autoload.php';"
        "$app = require '/var/www/html/bootstrap/app.php';"
        "$app->make(Illuminate\\Contracts\\Console\\Kernel::class)->bootstrap();"
        f"$p = DB::table('plugins')->where('name', '{PLUGIN_NAME}')->first();"
        "echo json_encode(['payload' => $p ? ($p->data_payload ?? '{}') : '{}',"
        "                 'config'  => $p ? ($p->configuration ?? '{}') : '{}']);"
    )
    result = subprocess.run(
        ["docker", "exec", LARAPAPER_CONTAINER, "php", "-r", php],
        capture_output=True,
        text=True,
        timeout=15,
    )
    raw = (result.stdout or "").strip()
    if not raw:
        return {}
    bundle = json.loads(raw)
    data = json.loads(bundle.get("payload", "{}"))
    data = data.get("merge_variables", data)
    config = json.loads(bundle.get("config", "{}"))
    for k in ("show_album", "show_album_art", "show_next_tracks", "preferred_room", "album_art_mode"):
        if k in config:
            data.setdefault(k, config[k])
    return data


def load_payload_from_file(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("merge_variables", data)


def _load_album_art(payload: dict) -> Image.Image | None:
    mode = str(payload.get("album_art_mode", "raw")).strip().lower()
    variant_keys = {
        "raw": "album_art_data_uri",
        "vivid": "album_art_vivid_data_uri",
        "balanced": "album_art_balanced_data_uri",
        "mono": "album_art_mono_data_uri",
    }
    preferred_key = variant_keys.get(mode, "album_art_data_uri")
    all_keys = [preferred_key] + [k for k in variant_keys.values() if k != preferred_key]

    for key in all_keys:
        uri = payload.get(key, "")
        if uri and isinstance(uri, str) and uri.startswith("data:image"):
            try:
                _, b64 = uri.split(",", 1)
                return Image.open(BytesIO(base64.b64decode(b64))).convert("RGB")
            except Exception as e:
                print(f"Warning: could not decode {key}: {e}", file=sys.stderr)
    return None


def render(payload: dict, out_path: Path, source_path: Path) -> None:
    title = str(payload.get("title") or "Nothing Playing").strip()
    artist = str(payload.get("artist") or "Ready for Playback").strip()
    album = str(payload.get("album") or "").strip()
    state = str(payload.get("state") or "IDLE").strip().upper()
    room = str(payload.get("room_name") or "Living Room").strip()
    source = str(payload.get("source") or "SONOS").strip()
    updated = str(payload.get("updated_at") or "").strip()
    group_rooms = payload.get("group_rooms") if isinstance(payload.get("group_rooms"), list) else []
    same_content_rooms = payload.get("same_content_rooms") if isinstance(payload.get("same_content_rooms"), list) else []
    next_tracks = payload.get("next_tracks") if isinstance(payload.get("next_tracks"), list) else []

    show_album_art = str(payload.get("show_album_art", True)).lower() not in ("false", "0", "")
    show_album = str(payload.get("show_album", True)).lower() not in ("false", "0", "")
    show_next_tracks = str(payload.get("show_next_tracks", True)).lower() not in ("false", "0", "")

    art = _load_album_art(payload) if show_album_art else None

    canvas = Image.new("RGB", (W, H), WHITE)
    draw = ImageDraw.Draw(canvas)

    # --- 1. LEFT STAGE: COBALT BLUE HI-FI SLEEVE (x=0..352) ---
    draw.rectangle((0, 0, 348, H), fill=BLUE)
    draw.rectangle((348, 0, 352, H), fill=BLACK)

    draw.rounded_rectangle((18, 16, 114, 46), radius=6, fill=RED, outline=WHITE, width=2)
    s6.crisp_text(canvas, (28, 23), "SONOS", s6.ufont(14, "Black"), WHITE)

    state_bg = GREEN if state == "PLAYING" else YELLOW if state == "PAUSED" else RED
    state_fg = BLACK if state_bg in (GREEN, YELLOW) else WHITE
    s6.pill(canvas, 126, 17, state, bg=state_bg, fg=state_fg, size=10, pad_x=10, pad_y=5, border=2, outline_col=BLACK)

    # Vinyl disc peeking out to the right of the jacket
    draw.ellipse((140, 112, 336, 308), fill=BLACK, outline=WHITE, width=2)
    draw.ellipse((165, 137, 311, 283), fill=None, outline=BLUE, width=2)
    draw.ellipse((208, 180, 268, 240), fill=YELLOW, outline=RED, width=4)
    draw.ellipse((233, 205, 243, 215), fill=BLACK)

    # Square album jacket (244x244) with 6px hard shadow
    draw.rounded_rectangle((24, 72, 268, 316), radius=12, fill=BLACK)
    draw.rounded_rectangle((18, 66, 262, 310), radius=12, fill=YELLOW, outline=BLACK, width=3)

    if art is not None:
        dithered_art = s6.dither_crop_for_panel(art, (238, 238))
        canvas.paste(dithered_art, (21, 69))
        draw.rounded_rectangle((18, 66, 262, 310), radius=12, fill=None, outline=BLACK, width=3)
    else:
        draw.rectangle((21, 160, 259, 307), fill=RED)
        draw.polygon([(21, 160), (259, 95), (259, 160)], fill=BLACK)
        s6.crisp_text(canvas, (34, 82), "HI-FI AUDIO", s6.mfont(13, True), BLACK, threshold=100)
        s6.crisp_text(canvas, (34, 210), "SONOS", s6.ufont(26, "Black"), WHITE)
        s6.crisp_text(canvas, (34, 244), "STUDIO", s6.ufont(26, "Black"), YELLOW)
        draw.rounded_rectangle((18, 66, 262, 310), radius=12, fill=None, outline=BLACK, width=3)

    # Bottom-left Active Speaker Group card
    draw.rounded_rectangle((18, 336, 330, 460), radius=10, fill=WHITE, outline=BLACK, width=3)
    s6.crisp_text(canvas, (32, 348), "ACTIVE SPEAKER GROUP", s6.mfont(11, True), BLACK, threshold=100)
    s6.crisp_text(canvas, (32, 370), s6.fit_text_px(room, s6.ufont(22, "Black"), 282), s6.ufont(22, "Black"), BLACK)

    extra_rooms = [str(r) for r in (same_content_rooms or group_rooms) if str(r).strip().lower() != room.lower()]
    px = 32
    if extra_rooms:
        extra_lbl = f"+ {extra_rooms[0].upper()}" if len(extra_rooms) == 1 else f"+ {len(extra_rooms)} ROOMS"
        w_p, _ = s6.pill(canvas, px, 412, extra_lbl, bg=YELLOW, fg=BLACK, size=8, pad_x=8, pad_y=4)
        px += w_p + 8
    src_lbl = s6.fit_text_px((source or "SONOS").upper(), s6.ufont(8, "Bold"), 150)
    s6.pill(canvas, px, 412, src_lbl, bg=GREEN, fg=BLACK, size=8, pad_x=8, pad_y=4)

    # --- 2. RIGHT STAGE: STUDIO TRACK READOUT + QUEUE (x=352..800) ---
    s6.fill_halftone_box(canvas, (352, 0, W, 52), WHITE, YELLOW, mode="sparse")
    draw.line((352, 52, W, 52), fill=BLACK, width=3)
    s6.crisp_text(canvas, (372, 18), "HI-FI NOW PLAYING", s6.mfont(12, True), BLACK, threshold=100)
    upd_str = f"UPDATED {updated.upper()}" if updated else "LIVE"
    s6.crisp_text(canvas, (W - 20 - s6.text_size(upd_str, s6.mfont(11, True))[0], 18), upd_str, s6.mfont(11, True), BLACK, threshold=100)

    # Track Title (1 or 2 lines) & Artist
    title_lines = s6.wrap_text_px(title, s6.ufont(28, "Black"), 406, max_lines=2)
    ty = 66
    for tl in title_lines:
        s6.crisp_text(canvas, (372, ty), tl, s6.ufont(28, "Black"), BLACK)
        ty += 34

    artist_y = max(132, ty + 4)
    s6.crisp_text(canvas, (372, artist_y), s6.fit_text_px(artist, s6.ufont(20, "Bold"), 406), s6.ufont(20, "Bold"), RED)

    # Album Banner Box
    if show_album and album:
        draw.rounded_rectangle((372, 174, 778, 224), radius=8, fill=WHITE, outline=BLACK, width=2)
        s6.fill_halftone_box(canvas, (374, 176, 444, 222), WHITE, BLUE, mode="sparse")
        draw.line((444, 174, 444, 224), fill=BLACK, width=2)
        s6.crisp_text(canvas, (385, 192), "ALBUM", s6.mfont(11, True), BLACK, threshold=100)
        s6.crisp_text(canvas, (458, 188), s6.fit_text_px(album, s6.ufont(15, "Bold"), 308), s6.ufont(15, "Bold"), BLACK)

    # Up Next Queue Card (y=244..458)
    s6.riso_card(canvas, (372, 244, 778, 458), bg=WHITE, radius=12, shadow=4, border=3)
    draw.rectangle((372, 244, 778, 282), fill=BLACK)
    s6.crisp_text(canvas, (388, 255), "UP NEXT IN QUEUE", s6.mfont(12, True), YELLOW, threshold=100)

    if show_next_tracks and next_tracks:
        s6.crisp_text(canvas, (685, 255), f"{len(next_tracks)} TRACKS", s6.mfont(11, True), WHITE, threshold=100)
        qy = 294
        for idx, track in enumerate(next_tracks[:3]):
            t_title = str(track.get("title") or "Unknown Track").strip()
            t_artist = str(track.get("artist") or artist).strip()
            badge_bg = YELLOW if idx == 0 else WHITE
            draw.rounded_rectangle((388, qy, 426, qy + 38), radius=6, fill=badge_bg, outline=BLACK, width=2)
            s6.crisp_text(canvas, (396, qy + 10), f"{idx + 1:02d}", s6.mfont(13, True), BLACK, threshold=100)
            s6.crisp_text(canvas, (440, qy + 2), s6.fit_text_px(t_title, s6.ufont(15, "Bold"), 322), s6.ufont(15, "Bold"), BLACK)
            s6.crisp_text(canvas, (440, qy + 23), s6.fit_text_px(t_artist, s6.mfont(11, True), 322), s6.mfont(11, True), BLACK, threshold=100)
            if idx < min(len(next_tracks), 3) - 1:
                draw.line((388, qy + 46, 762, qy + 46), fill=BLACK, width=1)
            qy += 54
    else:
        s6.crisp_text(canvas, (675, 255), "STANDBY", s6.mfont(11, True), WHITE, threshold=100)
        s6.fill_halftone_box(canvas, (388, 298, 762, 442), WHITE, YELLOW, mode="sparse", radius=8, border=2, outline_col=BLACK)
        s6.crisp_text(canvas, (408, 326), f"ROOM: {room.upper()}", s6.ufont(18, "Black"), BLACK)
        s6.crisp_text(canvas, (408, 360), f"SOURCE: {(source or 'SONOS').upper()}", s6.mfont(12, True), BLACK, threshold=100)
        s6.crisp_text(canvas, (408, 386), f"STATE: {state}", s6.mfont(12, True), RED, threshold=100)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(str(source_path))
    panel = s6.quantize_for_panel(canvas)
    panel.save(str(out_path), optimize=True)

    size = out_path.stat().st_size
    print(f"Source: {source_path}")
    print(f"Panel:  {out_path}")
    print(f"Size:   {W} x {H}, mode={panel.mode}  ({size} bytes)")
    print(f"Track:  {title} \u2014 {artist}")
    print(f"State:  {state} in {room}")


def upload_sidecar(out_path: Path) -> None:
    update_script = os.getenv(
        "TRMNL_SONOS_SIDECAR_UPDATE_SCRIPT",
        str(SCRIPT_DIR / "trmnl_update_sonos_sidecar_image.sh"),
    )
    env = {
        **os.environ,
        "TRMNL_SONOS_SIDECAR_IMAGE_PATH": str(out_path),
        "TRMNL_SONOS_PLUGIN_NAME": PLUGIN_NAME,
    }
    result = subprocess.run(
        [update_script], env=env, capture_output=True, text=True, timeout=30
    )
    if result.stdout:
        print(result.stdout.strip())
    if result.returncode != 0:
        print(f"Upload failed (rc={result.returncode}): {result.stderr.strip()}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--payload", help="Path to JSON payload file (skips DB lookup)")
    parser.add_argument("--no-upload", action="store_true", help="Render only, do not upload")
    args = parser.parse_args()

    if args.payload:
        payload = load_payload_from_file(args.payload)
    else:
        payload = load_payload_from_db()

    if not payload:
        print("Warning: empty payload, rendering fallback screen", file=sys.stderr)

    out_path = OUT_DIR / OUT_NAME
    source_path = OUT_DIR / SOURCE_NAME

    render(payload, out_path, source_path)

    if not args.no_upload:
        upload_sidecar(out_path)


if __name__ == "__main__":
    main()
