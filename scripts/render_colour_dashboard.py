#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Callable

from PIL import Image, ImageDraw, ImageFont

import spectra6_print as s6


ROOT = Path(__file__).resolve().parents[1]
PLUGIN_DIR = ROOT / "plugins" / "trmnl-ha-dashboard"
DEFAULT_PAYLOAD = PLUGIN_DIR / "payload.example.json"
OUT_DIR = Path(__file__).resolve().parent / "tmp"
OUT_PATH = OUT_DIR / "sidecar_colour_dashboard_next.png"
SOURCE_PATH = OUT_DIR / "sidecar_colour_dashboard_source_next.png"
WIDTH = 800
HEIGHT = 480

# Pimoroni Inky Impression (UC8159) ACeP colour indices and palette values.
# Order must match the physical panel: 0=BLACK, 1=WHITE, 2=GREEN, 3=BLUE,
# 4=RED, 5=YELLOW, 6=ORANGE.  RGB values from Pimoroni's DESATURATED_PALETTE.
# https://github.com/pimoroni/inky/blob/main/inky/inky_uc8159.py
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
GREEN = (0, 255, 0)
BLUE = (0, 0, 255)
RED = (255, 0, 0)
YELLOW = (255, 255, 0)
ORANGE = (255, 140, 0)

SOURCE_BG = (250, 248, 239)
SOFT_YELLOW = (255, 232, 96)
SOFT_BLUE = (160, 205, 255)
SOFT_GREEN = (170, 255, 170)
SOFT_ORANGE = (255, 188, 118)
SOFT_GREY = (235, 235, 235)

PANEL_PALETTE = [BLACK, WHITE, GREEN, BLUE, RED, YELLOW]


def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            pass
    return ImageFont.load_default()


def load_payload(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict) and isinstance(raw.get("merge_variables"), dict):
        return raw["merge_variables"]
    if isinstance(raw, dict):
        return raw
    return {}


def as_text(value: Any, fallback: str = "--") -> str:
    if value is None:
        return fallback
    if isinstance(value, str):
        stripped = value.strip()
        return stripped if stripped else fallback
    return str(value)


def as_float(value: Any) -> float | None:
    try:
        if value in (None, "", "unknown", "unavailable"):
            return None
        return float(value)
    except (TypeError, ValueError):
        return None


def as_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "yes", "on", "open", "home", "locked", "running", "playing"}:
            return True
        if lowered in {"false", "no", "off", "closed", "away", "unlocked", "idle", "paused"}:
            return False
    if value is None:
        return None
    return bool(value)


def fit_text(value: Any, max_chars: int, fallback: str = "--") -> str:
    text_value = as_text(value, fallback)
    if len(text_value) <= max_chars:
        return text_value
    return text_value[: max(1, max_chars - 1)].rstrip() + "."


def format_temp(value: float | None, with_unit: bool = False) -> str:
    if value is None:
        return "--C" if with_unit else "--"
    rendered = f"{value:.0f}" if abs(value - round(value)) < 0.05 else f"{value:.1f}"
    return f"{rendered}C" if with_unit else rendered


def text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    value: Any,
    size: int,
    fill: tuple[int, int, int] = BLACK,
    bold: bool = False,
    fallback: str = "--",
) -> None:
    draw.text(xy, as_text(value, fallback), font=font(size, bold), fill=fill)


def right_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    value: Any,
    size: int,
    fill: tuple[int, int, int] = BLACK,
    bold: bool = False,
    fallback: str = "--",
) -> None:
    f = font(size, bold)
    text_value = as_text(value, fallback)
    bb = draw.textbbox((0, 0), text_value, font=f)
    x = box[2] - (bb[2] - bb[0])
    y = box[1]
    draw.text((x, y), text_value, font=f, fill=fill)


def centered_text(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    value: Any,
    size: int,
    fill: tuple[int, int, int] = BLACK,
    bold: bool = False,
    fallback: str = "--",
) -> None:
    f = font(size, bold)
    text_value = as_text(value, fallback)
    bb = draw.textbbox((0, 0), text_value, font=f)
    x = box[0] + (box[2] - box[0] - (bb[2] - bb[0])) // 2
    y = box[1] + (box[3] - box[1] - (bb[3] - bb[1])) // 2
    draw.text((x, y), text_value, font=f, fill=fill)


def card(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], fill: tuple[int, int, int], width: int = 2) -> None:
    draw.rounded_rectangle(box, radius=8, fill=fill, outline=BLACK, width=width)


def icon_home(draw: ImageDraw.ImageDraw, x: int, y: int, fill: tuple[int, int, int] = BLACK) -> None:
    draw.polygon([(x, y + 18), (x + 18, y), (x + 36, y + 18)], fill=fill)
    draw.rectangle((x + 6, y + 18, x + 30, y + 38), fill=fill)
    draw.rectangle((x + 16, y + 25, x + 24, y + 38), fill=WHITE)


def icon_sun_cloud(draw: ImageDraw.ImageDraw, x: int, y: int, condition: str = "") -> None:
    sun_fill = ORANGE if any(token in condition.lower() for token in ("sun", "clear")) else YELLOW
    draw.ellipse((x + 20, y, x + 58, y + 38), fill=sun_fill, outline=BLACK, width=2)
    for dx, dy in [(39, -10), (39, 48), (5, 19), (73, 19), (14, -4), (64, -4)]:
        draw.line((x + 39, y + 19, x + dx, y + dy), fill=BLACK, width=2)
    draw.ellipse((x + 5, y + 28, x + 45, y + 65), fill=WHITE, outline=BLACK, width=2)
    draw.ellipse((x + 35, y + 22, x + 82, y + 66), fill=WHITE, outline=BLACK, width=2)
    draw.rectangle((x + 16, y + 44, x + 76, y + 67), fill=WHITE)
    draw.arc((x + 5, y + 28, x + 45, y + 65), 180, 360, fill=BLACK, width=2)
    draw.arc((x + 35, y + 22, x + 82, y + 66), 180, 360, fill=BLACK, width=2)
    draw.line((x + 15, y + 66, x + 75, y + 66), fill=BLACK, width=2)
    if any(token in condition.lower() for token in ("rain", "drizzle", "shower")):
        for offset in (24, 48, 72):
            draw.line((x + offset, y + 72, x + offset - 5, y + 84), fill=BLUE, width=3)


def icon_sun_cloud_compact(draw: ImageDraw.ImageDraw, x: int, y: int, condition: str = "") -> None:
    sun_fill = ORANGE if any(token in condition.lower() for token in ("sun", "clear")) else YELLOW
    draw.ellipse((x + 16, y + 1, x + 48, y + 33), fill=sun_fill, outline=BLACK, width=2)
    for dx, dy in [(32, -6), (32, 40), (5, 18), (58, 18), (12, 0), (52, 0)]:
        draw.line((x + 32, y + 17, x + dx, y + dy), fill=BLACK, width=2)
    draw.ellipse((x + 4, y + 26, x + 38, y + 56), fill=WHITE, outline=BLACK, width=2)
    draw.ellipse((x + 29, y + 21, x + 68, y + 57), fill=WHITE, outline=BLACK, width=2)
    draw.rectangle((x + 13, y + 39, x + 63, y + 58), fill=WHITE)
    draw.arc((x + 4, y + 26, x + 38, y + 56), 180, 360, fill=BLACK, width=2)
    draw.arc((x + 29, y + 21, x + 68, y + 57), 180, 360, fill=BLACK, width=2)
    draw.line((x + 13, y + 57, x + 63, y + 57), fill=BLACK, width=2)
    if any(token in condition.lower() for token in ("rain", "drizzle", "shower")):
        for offset in (20, 40, 60):
            draw.line((x + offset, y + 63, x + offset - 4, y + 73), fill=BLUE, width=3)


def icon_bulb(draw: ImageDraw.ImageDraw, x: int, y: int, on: bool | None = True) -> None:
    fill = YELLOW if on else WHITE
    draw.ellipse((x + 8, y, x + 42, y + 34), fill=fill, outline=BLACK, width=2)
    draw.rectangle((x + 18, y + 33, x + 32, y + 47), fill=WHITE, outline=BLACK, width=2)
    draw.line((x + 14, y + 50, x + 36, y + 50), fill=BLACK, width=2)
    if on:
        for x1, y1, x2, y2 in [
            (x + 25, y - 8, x + 25, y - 18),
            (x + 2, y + 14, x - 8, y + 10),
            (x + 48, y + 14, x + 58, y + 10),
        ]:
            draw.line((x1, y1, x2, y2), fill=BLACK, width=2)


def icon_drop(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.ellipse((x + 9, y + 24, x + 39, y + 54), fill=BLUE, outline=BLACK, width=2)
    draw.polygon([(x + 24, y), (x + 9, y + 34), (x + 39, y + 34)], fill=BLUE, outline=BLACK)


def icon_lock(draw: ImageDraw.ImageDraw, x: int, y: int, locked: bool | None = True) -> None:
    if locked:
        draw.arc((x + 8, y, x + 42, y + 36), 180, 360, fill=BLACK, width=5)
    else:
        draw.arc((x + 17, y, x + 51, y + 36), 180, 330, fill=BLACK, width=5)
    draw.rectangle((x + 5, y + 25, x + 45, y + 58), fill=BLACK)
    draw.ellipse((x + 22, y + 36, x + 30, y + 44), fill=WHITE)


def icon_thermo(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.rounded_rectangle((x + 18, y, x + 32, y + 42), radius=7, fill=WHITE, outline=BLACK, width=2)
    draw.ellipse((x + 10, y + 34, x + 40, y + 64), fill=RED, outline=BLACK, width=2)
    draw.rectangle((x + 21, y + 14, x + 29, y + 48), fill=RED)


def icon_blinds(draw: ImageDraw.ImageDraw, x: int, y: int, open_: bool | None = True) -> None:
    if open_:
        centered_text(draw, (x - 2, y + 4, x + 52, y + 54), "|||", 34, bold=True)
    else:
        for row in (8, 20, 32, 44):
            draw.rectangle((x + 2, y + row, x + 50, y + row + 5), fill=WHITE, outline=BLACK)


def icon_washer(draw: ImageDraw.ImageDraw, x: int, y: int, running: bool | None = False) -> None:
    draw.rounded_rectangle((x + 9, y + 2, x + 43, y + 46), radius=4, fill=WHITE, outline=BLACK, width=3)
    if running:
        draw.ellipse((x + 15, y + 20, x + 37, y + 42), fill=SOFT_BLUE, outline=BLACK, width=2)


def icon_music(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.line((x + 32, y + 8, x + 32, y + 48), fill=BLACK, width=4)
    draw.line((x + 32, y + 8, x + 58, y + 2), fill=BLACK, width=4)
    draw.line((x + 58, y + 2, x + 58, y + 42), fill=BLACK, width=4)
    draw.ellipse((x + 10, y + 45, x + 34, y + 66), fill=YELLOW, outline=BLACK, width=2)
    draw.ellipse((x + 38, y + 37, x + 62, y + 58), fill=YELLOW, outline=BLACK, width=2)


def icon_music_compact(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.line((x + 26, y + 4, x + 26, y + 34), fill=BLACK, width=3)
    draw.line((x + 26, y + 4, x + 48, y), fill=BLACK, width=3)
    draw.line((x + 48, y, x + 48, y + 28), fill=BLACK, width=3)
    draw.ellipse((x + 8, y + 30, x + 28, y + 46), fill=YELLOW, outline=BLACK, width=2)
    draw.ellipse((x + 34, y + 24, x + 54, y + 40), fill=YELLOW, outline=BLACK, width=2)


def icon_person(draw: ImageDraw.ImageDraw, x: int, y: int, home: bool | None = None) -> None:
    badge = GREEN if home else ORANGE if home is False else WHITE
    draw.ellipse((x + 12, y + 4, x + 38, y + 30), fill=WHITE, outline=BLACK, width=2)
    draw.rounded_rectangle((x + 4, y + 32, x + 46, y + 62), radius=10, fill=WHITE, outline=BLACK, width=2)
    draw.ellipse((x + 33, y + 42, x + 49, y + 58), fill=badge, outline=BLACK, width=2)


def status_band(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], label: str, fill: tuple[int, int, int]) -> None:
    draw.rounded_rectangle(box, radius=5, fill=fill, outline=BLACK, width=2)
    size = 13 if (box[3] - box[1]) <= 22 else 15
    centered_text(draw, (box[0] + 6, box[1] + 1, box[2] - 6, box[3] - 1), fit_text(label, 12), size, bold=True)


def metric(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    title: str,
    value: str,
    detail: str,
    fill: tuple[int, int, int],
    icon_fn: Callable[[ImageDraw.ImageDraw, int, int], None],
) -> None:
    card(draw, box, fill=fill)
    icon_fn(draw, box[0] + 14, box[1] + 17)
    text_x = box[0] + (98 if (box[2] - box[0]) >= 180 else 88)
    title_chars = 10 if (box[2] - box[0]) >= 180 else 8
    detail_chars = 15 if (box[2] - box[0]) >= 180 else 12
    text(draw, (text_x, box[1] + 15), fit_text(title, title_chars), 15, bold=True)
    text(draw, (text_x, box[1] + 42), fit_text(value, 8), 27, bold=True)
    text(draw, (text_x, box[1] + 77), fit_text(detail, detail_chars, ""), 13, fallback="")


def control(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    title: str,
    value: str,
    fill: tuple[int, int, int],
    icon_fn: Callable[[ImageDraw.ImageDraw, int, int], None],
) -> None:
    card(draw, box, fill=fill)
    centered_text(draw, (box[0] + 4, box[1] + 8, box[2] - 4, box[1] + 30), fit_text(title, 10), 15, bold=True)
    icon_fn(draw, (box[0] + box[2]) // 2 - 26, box[1] + 36)
    centered_text(draw, (box[0] + 4, box[3] - 28, box[2] - 4, box[3] - 8), fit_text(value, 10), 15)


def status_column(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    title: str,
    value: str,
    detail: str,
    fill: tuple[int, int, int],
    icon_fn: Callable[[ImageDraw.ImageDraw, int, int], None],
) -> None:
    draw.rounded_rectangle(box, radius=7, fill=fill, outline=BLACK, width=2)
    icon_fn(draw, box[0] + 14, box[1] + 6)
    text(draw, (box[0] + 86, box[1] + 8), fit_text(title, 14), 17, bold=True)
    text(draw, (box[0] + 86, box[1] + 38), fit_text(value, 12), 28, bold=True)


def indoor_card(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    thermostat_label: str,
    thermostat_value: str,
    thermostat_detail: str,
    humidity_value: str,
    humidity_detail: str,
) -> None:
    card(draw, box, SOFT_ORANGE)
    text(draw, (box[0] + 22, box[1] + 16), "Indoor", 22, bold=True)
    draw.line((box[0] + 188, box[1] + 18, box[0] + 188, box[3] - 18), fill=BLACK, width=2)
    icon_thermo(draw, box[0] + 22, box[1] + 46)
    text(draw, (box[0] + 84, box[1] + 45), fit_text(thermostat_label, 12), 16, bold=True)
    text(draw, (box[0] + 84, box[1] + 72), thermostat_value, 30, bold=True)
    icon_drop(draw, box[0] + 212, box[1] + 45)
    text(draw, (box[0] + 274, box[1] + 45), "Humidity", 16, bold=True)
    text(draw, (box[0] + 274, box[1] + 72), humidity_value, 30, bold=True)


def person_row(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], person: dict[str, Any]) -> None:
    name = fit_text(person.get("name"), 16, "Person")
    state = as_text(person.get("state"), "unknown").strip().lower()
    at_home = True if state == "home" else False if state not in {"unknown", "unavailable", "--"} else None
    state_label = "Home" if at_home else "Away" if at_home is False else "Unknown"
    accent = GREEN if at_home else ORANGE if at_home is False else WHITE
    draw.rounded_rectangle(box, radius=7, fill=WHITE, outline=BLACK, width=2)
    icon_x = box[0] + 12
    icon_y = box[1] + 8
    draw.ellipse((icon_x + 8, icon_y, icon_x + 32, icon_y + 24), fill=WHITE, outline=BLACK, width=2)
    draw.arc((icon_x, icon_y + 24, icon_x + 40, icon_y + 58), 200, 340, fill=BLACK, width=2)
    draw.ellipse((icon_x + 30, icon_y + 26, icon_x + 44, icon_y + 40), fill=accent, outline=BLACK, width=2)
    text(draw, (box[0] + 74, box[1] + 4), name, 24, bold=True)
    status_band(draw, (box[0] + 74, box[1] + 31, box[2] - 14, box[1] + 53), state_label, accent)


def first_dict(items: Any, index: int = 0) -> dict[str, Any]:
    if isinstance(items, list) and len(items) > index and isinstance(items[index], dict):
        return items[index]
    return {}


def active_sonos(sonos: Any) -> dict[str, Any]:
    if not isinstance(sonos, list):
        return {}
    for state in ("playing", "paused"):
        for item in sonos:
            if isinstance(item, dict) and item.get("state") == state:
                return item
    return first_dict(sonos)


def slot(data: dict[str, Any], name: str, default_type: str) -> dict[str, Any]:
    slots = data.get("slots") if isinstance(data.get("slots"), dict) else {}
    item = slots.get(name) if isinstance(slots.get(name), dict) else {}
    return {"type": default_type, **item}


def slot_text(item: dict[str, Any], key: str, fallback: str) -> str:
    return as_text(item.get(key), fallback)


def status_colour(value: Any, fallback: tuple[int, int, int] = SOFT_GREY) -> tuple[int, int, int]:
    key = as_text(value, "").lower().replace(" ", "_")
    return {
        "green": SOFT_GREEN,
        "yellow": SOFT_YELLOW,
        "orange": SOFT_ORANGE,
        "red": (255, 220, 220),
        "blue": SOFT_BLUE,
        "white": WHITE,
        "grey": SOFT_GREY,
        "gray": SOFT_GREY,
    }.get(key, fallback)


def generic_entity(data: dict[str, Any], entity_id: str = "") -> dict[str, Any]:
    entities = data.get("generic_entities") if isinstance(data.get("generic_entities"), list) else []
    for item in entities:
        if isinstance(item, dict) and entity_id and item.get("id") == entity_id:
            return item
    for item in entities:
        if isinstance(item, dict):
            return item
    return {}


def icon_generic(draw: ImageDraw.ImageDraw, x: int, y: int) -> None:
    draw.rounded_rectangle((x + 8, y + 8, x + 50, y + 50), radius=5, fill=WHITE, outline=BLACK, width=3)
    draw.line((x + 16, y + 22, x + 42, y + 22), fill=BLACK, width=3)
    draw.line((x + 16, y + 36, x + 42, y + 36), fill=BLACK, width=3)
    draw.ellipse((x + 18, y + 42, x + 26, y + 50), fill=GREEN, outline=BLACK, width=1)


def icon_light_group(draw: ImageDraw.ImageDraw, x: int, y: int, active: bool | None = None) -> None:
    fill = YELLOW if active else WHITE if active is False else SOFT_GREY
    draw.ellipse((x + 14, y + 4, x + 46, y + 36), fill=fill, outline=BLACK, width=3)
    draw.rectangle((x + 22, y + 35, x + 38, y + 52), fill=WHITE, outline=BLACK, width=2)
    draw.line((x + 18, y + 56, x + 42, y + 56), fill=BLACK, width=3)


def render_generic_metric(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], item: dict[str, Any], title: str = "") -> None:
    label = fit_text(title or item.get("label"), 14, "Status")
    state = fit_text(as_text(item.get("state"), "--") + as_text(item.get("unit"), ""), 10)
    detail = fit_text(item.get("detail"), 18, "")
    metric(draw, box, label, state, detail, status_colour(item.get("status_colour"), WHITE), icon_generic)


def render_generic_status(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], item: dict[str, Any], title: str = "") -> None:
    label = fit_text(title or item.get("label"), 14, "Status")
    state = fit_text(as_text(item.get("state"), "--") + as_text(item.get("unit"), ""), 12)
    detail = fit_text(item.get("detail"), 12, "")
    status_column(draw, box, label, state, detail, status_colour(item.get("status_colour"), WHITE), icon_generic)


def light_summary(lights: list[Any]) -> tuple[str, str, bool | None]:
    valid = [item for item in lights if isinstance(item, dict)]
    if not valid:
        return "Lights", "--", None
    on_count = sum(1 for item in valid if item.get("on") is True)
    return "Lights", f"{on_count}/{len(valid)} on", on_count > 0


def render_dashboard(data: dict[str, Any]) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), SOURCE_BG)
    draw = ImageDraw.Draw(img)

    weather = data.get("weather") if isinstance(data.get("weather"), dict) else {}
    home = data.get("home") if isinstance(data.get("home"), dict) else {}
    people = data.get("people") if isinstance(data.get("people"), list) else []
    sonos = data.get("sonos") if isinstance(data.get("sonos"), list) else []
    lights = data.get("lights") if isinstance(data.get("lights"), list) else []
    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}
    top_left_slot = slot(data, "top_left", "weather")
    top_right_slot = slot(data, "top_right", "indoor")
    status_1_slot = slot(data, "status_1", "door_lock")
    status_2_slot = slot(data, "status_2", "cover")
    status_3_slot = slot(data, "status_3", "washer")
    bottom_left_slot = slot(data, "bottom_left", "person_group")
    bottom_right_slot = slot(data, "bottom_right", "media")

    instance_label = fit_text(data.get("instance_label"), 18, "Home")
    thermostat_label = fit_text(labels.get("thermostat"), 10, "Climate")
    thermostat_detail = fit_text(labels.get("thermostat_detail"), 16, "Indoor")
    sonos_label = fit_text(labels.get("sonos"), 10, "Sonos")
    people_label = fit_text(labels.get("people"), 12, "People")
    media_label = fit_text(labels.get("media"), 12, "Media")

    temp = as_float(weather.get("temperature"))
    humidity = as_float(weather.get("humidity"))
    condition = as_text(weather.get("condition"), "")
    condition_label = fit_text(weather.get("condition_label") or condition.replace("-", " ").title(), 18, "Weather")
    thermostat = as_float(home.get("thermostat_temp"))
    locked = as_bool(home.get("door_locked"))
    washer_running = as_bool(home.get("washer_running"))
    blind_pos = as_float(home.get("blind_position"))
    blinds_open = as_bool(home.get("blinds_open"))
    if blinds_open is None and blind_pos is not None:
        blinds_open = blind_pos > 0

    top_left_type = as_text(top_left_slot.get("type"), "weather")
    if top_left_type == "weather":
        metric(
            draw,
            (22, 18, 354, 136),
            slot_text(top_left_slot, "label", "Weather"),
            format_temp(temp),
            condition_label,
            SOFT_YELLOW,
            lambda d, x, y: icon_sun_cloud_compact(d, x, y, condition),
        )
    elif top_left_type == "generic_entity":
        render_generic_metric(draw, (22, 18, 354, 136), generic_entity(data, as_text(top_left_slot.get("entity"), "")), slot_text(top_left_slot, "label", ""))
    elif top_left_type != "hidden":
        render_generic_metric(draw, (22, 18, 354, 136), {}, slot_text(top_left_slot, "label", top_left_type.replace("_", " ").title()))

    top_right_type = as_text(top_right_slot.get("type"), "indoor")
    if top_right_type == "indoor":
        indoor_card(
            draw,
            (376, 18, 778, 136),
            thermostat_label,
            format_temp(thermostat, with_unit=True),
            thermostat_detail,
            f"{humidity:.0f}%" if humidity is not None else "--%",
            instance_label,
        )
    elif top_right_type == "weather":
        metric(
            draw,
            (376, 18, 778, 136),
            slot_text(top_right_slot, "label", "Weather"),
            format_temp(temp),
            condition_label,
            SOFT_YELLOW,
            lambda d, x, y: icon_sun_cloud_compact(d, x, y, condition),
        )
    elif top_right_type == "generic_entity":
        render_generic_metric(draw, (376, 18, 778, 136), generic_entity(data, as_text(top_right_slot.get("entity"), "")), slot_text(top_right_slot, "label", ""))
    elif top_right_type != "hidden":
        render_generic_metric(draw, (376, 18, 778, 136), {}, slot_text(top_right_slot, "label", top_right_type.replace("_", " ").title()))

    card(draw, (22, 154, 778, 286), WHITE)
    text(draw, (44, 174), "Home status", 22, bold=True)
    for item, box in (
        (status_1_slot, (44, 206, 276, 278)),
        (status_2_slot, (294, 206, 526, 278)),
        (status_3_slot, (544, 206, 756, 278)),
    ):
        card_type = as_text(item.get("type"), "generic_entity")
        if card_type == "door_lock":
            status_column(
                draw,
                box,
                fit_text(slot_text(item, "label", labels.get("door") or "Front door"), 10, "Front door"),
                "Locked" if locked else "Open" if locked is False else "--",
                "Secure" if locked else fit_text(slot_text(item, "detail_label", labels.get("door_detail") or "Security"), 18, "Security") if locked is False else "Unavailable",
                SOFT_GREEN if locked else SOFT_ORANGE,
                lambda d, x, y: icon_lock(d, x, y, locked),
            )
        elif card_type == "cover":
            status_column(
                draw,
                box,
                fit_text(slot_text(item, "label", labels.get("blinds") or "Blinds"), 10, "Blinds"),
                "Open" if blinds_open else "Closed" if blinds_open is False else "--",
                fit_text(slot_text(item, "detail_label", labels.get("blinds_detail") or "Position"), 12, "Position"),
                SOFT_GREEN if blinds_open else SOFT_GREY,
                lambda d, x, y: icon_blinds(d, x, y, blinds_open),
            )
        elif card_type == "washer":
            status_column(
                draw,
                box,
                fit_text(slot_text(item, "label", labels.get("washer") or "Washer"), 10, "Washer"),
                "Running" if washer_running else "Idle" if washer_running is False else "--",
                fit_text(slot_text(item, "detail_label", labels.get("washer_detail") or "Utility"), 12, "Utility"),
                SOFT_BLUE if washer_running else SOFT_GREY,
                lambda d, x, y: icon_washer(d, x, y, washer_running),
            )
        elif card_type == "light_group":
            light_title, light_value, light_active = light_summary(lights)
            status_column(
                draw,
                box,
                slot_text(item, "label", light_title),
                light_value,
                slot_text(item, "detail_label", "Lights"),
                SOFT_YELLOW if light_active else SOFT_GREY,
                lambda d, x, y: icon_light_group(d, x, y, light_active),
            )
        elif card_type == "generic_entity":
            render_generic_status(draw, box, generic_entity(data, as_text(item.get("entity"), "")), slot_text(item, "label", ""))
        elif card_type != "hidden":
            render_generic_status(draw, box, {}, slot_text(item, "label", card_type.replace("_", " ").title()))

    bottom_left_type = as_text(bottom_left_slot.get("type"), "person_group")
    if bottom_left_type == "person_group":
        card(draw, (22, 302, 332, 462), SOFT_GREEN)
        text(draw, (44, 320), slot_text(bottom_left_slot, "label", people_label), 24, bold=True)
        visible_people = [p for p in people[:2] if isinstance(p, dict)]
        if visible_people:
            for index, person in enumerate(visible_people):
                person_row(draw, (44, 350 + index * 54, 310, 404 + index * 54), person)
        else:
            icon_person(draw, 54, 366, None)
            text(draw, (126, 370), "No people", 24, bold=True)
            text(draw, (128, 410), "configured", 18)
    elif bottom_left_type == "media":
        card(draw, (22, 302, 332, 462), SOFT_BLUE)
        media = active_sonos(sonos)
        media_room = fit_text(media.get("room"), 18, "No active room")
        media_title = fit_text(media.get("title") or media.get("artist") or "No active playback", 20)
        media_state = as_text(media.get("state"), "Idle").title()
        icon_music_compact(draw, 44, 344)
        text(draw, (44, 320), slot_text(bottom_left_slot, "label", media_label), 24, bold=True)
        text(draw, (126, 350), media_room, 23, bold=True)
        text(draw, (128, 390), media_title, 18)
        status_band(draw, (128, 420, 230, 450), media_state, ORANGE if media_state == "Playing" else YELLOW)
    elif bottom_left_type == "generic_entity":
        render_generic_metric(draw, (22, 302, 332, 462), generic_entity(data, as_text(bottom_left_slot.get("entity"), "")), slot_text(bottom_left_slot, "label", ""))
    elif bottom_left_type != "hidden":
        render_generic_metric(draw, (22, 302, 332, 462), {}, slot_text(bottom_left_slot, "label", bottom_left_type.replace("_", " ").title()))

    bottom_right_type = as_text(bottom_right_slot.get("type"), "media")
    if bottom_right_type == "media":
        card(draw, (354, 302, 778, 462), SOFT_BLUE)
        media = active_sonos(sonos)
        media_room = fit_text(media.get("room"), 24, "No active room")
        media_title = fit_text(media.get("title") or media.get("artist") or "No active playback", 30)
        media_state = as_text(media.get("state"), "Idle").title()
        icon_music(draw, 382, 344)
        text(draw, (382, 320), slot_text(bottom_right_slot, "label", media_label), 24, bold=True)
        text(draw, (466, 350), media_room, 33, bold=True)
        text(draw, (468, 396), media_title, 22)
        status_band(draw, (466, 422, 570, 452), media_state, ORANGE if media_state == "Playing" else YELLOW)
        text(draw, (590, 427), slot_text(bottom_right_slot, "detail_label", sonos_label), 18, bold=True)
    elif bottom_right_type == "person_group":
        card(draw, (354, 302, 778, 462), SOFT_GREEN)
        text(draw, (382, 320), slot_text(bottom_right_slot, "label", people_label), 24, bold=True)
        visible_people = [p for p in people[:3] if isinstance(p, dict)]
        if visible_people:
            for index, person in enumerate(visible_people[:2]):
                person_row(draw, (382, 350 + index * 54, 734, 404 + index * 54), person)
        else:
            icon_person(draw, 382, 366, None)
            text(draw, (466, 370), "No people configured", 24, bold=True)
    elif bottom_right_type == "generic_entity":
        render_generic_metric(draw, (354, 302, 778, 462), generic_entity(data, as_text(bottom_right_slot.get("entity"), "")), slot_text(bottom_right_slot, "label", ""))
    elif bottom_right_type != "hidden":
        render_generic_metric(draw, (354, 302, 778, 462), {}, slot_text(bottom_right_slot, "label", bottom_right_type.replace("_", " ").title()))

    return img


# ── Bento-box layout ──────────────────────────────────────────
# Solid coloured blocks, no thin borders, conditional Sonos,
# strong ACeP palette usage.

def _section(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: tuple[int, int, int],
) -> None:
    draw.rectangle(box, fill=fill)


def _section_text(
    draw: ImageDraw.ImageDraw,
    x: int, y: int,
    value: str,
    size: int,
    fill: tuple[int, int, int] = WHITE,
    bold: bool = False,
    max_chars: int = 0,
) -> None:
    text_value = value[:max_chars] if max_chars else value
    draw.text((x, y), text_value, font=font(size, bold), fill=fill)


def _sonos_active(sonos: Any) -> dict[str, Any]:
    """Return the first actively playing or paused Sonos, or empty dict."""
    if not isinstance(sonos, list):
        return {}
    for state in ("playing", "paused"):
        for item in sonos:
            if isinstance(item, dict) and item.get("state") == state:
                return item
    return {}


def render_bento_dashboard(data: dict[str, Any]) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BLACK)
    draw = ImageDraw.Draw(img)

    weather = data.get("weather") if isinstance(data.get("weather"), dict) else {}
    home = data.get("home") if isinstance(data.get("home"), dict) else {}
    people = data.get("people") if isinstance(data.get("people"), list) else []
    sonos = data.get("sonos") if isinstance(data.get("sonos"), list) else []
    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}

    temp = as_float(weather.get("temperature"))
    humidity = as_float(weather.get("humidity"))
    wind = as_float(weather.get("wind_speed"))
    condition = as_text(weather.get("condition"), "")
    condition_label = fit_text(
        weather.get("condition_label") or condition.replace("-", " ").title(),
        24,
        "Weather",
    )

    thermostat = as_float(home.get("thermostat_temp"))
    locked = as_bool(home.get("door_locked"))
    washer_running = as_bool(home.get("washer_running"))
    blind_pos = as_float(home.get("blind_position"))
    blinds_open = as_bool(home.get("blinds_open"))
    if blinds_open is None and blind_pos is not None:
        blinds_open = blind_pos > 0

    media = _sonos_active(sonos)
    media_playing = bool(media)
    media_room = fit_text(media.get("room"), 20, "")
    media_title = fit_text(media.get("title") or "", 30, "")
    media_artist = fit_text(media.get("artist") or "", 24, "")
    media_state = as_text(media.get("state"), "").title()

    # ── 1. WEATHER SECTION ──
    # Full-width solid yellow block at top
    wx_h = 80
    wx_bg = YELLOW
    _section(draw, (0, 0, WIDTH, wx_h), wx_bg)

    # Large temperature + condition on left
    _section_text(draw, 20, 6, f"{format_temp(temp, with_unit=True)}", 36, BLACK, True)
    icon_sun_cloud_compact(draw, 140, 10, condition)
    _section_text(draw, 220, 10, condition_label, 22, BLACK, True)

    # Humidity + wind on right
    if humidity is not None:
        _section_text(draw, WIDTH - 260, 8, "Humidity", 16, BLACK, True)
        _section_text(draw, WIDTH - 260, 28, f"{humidity:.0f}%", 32, BLACK, True)
    if wind is not None:
        _section_text(draw, WIDTH - 140, 8, "Wind", 16, BLACK, True)
        _section_text(draw, WIDTH - 140, 28, f"{wind:.0f} km/h", 32, BLACK, True)

    # ── 2. CLIMATE + STATUS ROW ──
    # Indoor climate (left, blue bg) + door/blinds/washer (right, stacked)
    row2_y = wx_h + 2
    row2_h = 136

    # Climate block (left)
    climate_w = 260
    _section(draw, (0, row2_y, climate_w, row2_y + row2_h), BLUE)
    _section_text(draw, 16, row2_y + 8, "Indoor", 20, WHITE, True)
    if thermostat is not None:
        _section_text(draw, 16, row2_y + 38, f"{thermostat:.1f}C", 42, WHITE, True)
    else:
        _section_text(draw, 16, row2_y + 38, "--C", 42, WHITE, True)
    if humidity is not None:
        _section_text(draw, 16, row2_y + 90, f"Humidity {humidity:.0f}%", 18, WHITE)

    # Status triple (right side)
    status_x = climate_w + 2
    status_w = (WIDTH - status_x) // 3

    for idx, (label, value, detail, bg, locked_state) in enumerate([
        ("DOOR", "LOCKED" if locked else "OPEN" if locked is False else "--", "Secure", GREEN, locked),
        ("BLINDS", "OPEN" if blinds_open else "CLOSED" if blinds_open is False else "--", f"{blind_pos:.0f}%" if blind_pos is not None else "--", ORANGE, blinds_open),
        ("WASHER", "ON" if washer_running else "OFF" if washer_running is False else "--", "Utility", RED, washer_running),
    ]):
        sx = status_x + idx * (status_w + 2)
        sb = (sx, row2_y, sx + status_w, row2_y + row2_h)
        _section(draw, sb, bg)

        # Icon placeholder (fill the top portion)
        icon_y = row2_y + 14
        icon_h = 50
        if label == "DOOR":
            # Simple lock icon using rectangles
            shackle_y = icon_y + 6
            shackle_x = sx + status_w // 2
            draw.arc((shackle_x - 18, shackle_y, shackle_x + 18, shackle_y + 30), 180, 360, fill=WHITE, width=5)
            draw.rectangle((shackle_x - 20, shackle_y + 20, shackle_x + 20, shackle_y + 50), fill=WHITE)
            draw.ellipse((shackle_x - 4, shackle_y + 28, shackle_x + 4, shackle_y + 36), fill=BLACK)
        elif label == "BLINDS":
            # Horizontal slats
            for row_o in (4, 16, 28, 40):
                draw.rectangle((sx + status_w // 2 - 24, icon_y + row_o, sx + status_w // 2 + 24, icon_y + row_o + 6), fill=WHITE)
        elif label == "WASHER":
            # Circle with inner circle if running
            cx = sx + status_w // 2
            draw.ellipse((cx - 22, icon_y, cx + 22, icon_y + 44), fill=WHITE, outline=BLACK, width=4)
            if washer_running:
                draw.ellipse((cx - 12, icon_y + 10, cx + 12, icon_y + 34), fill=BLUE)

        _section_text(draw, sx + 10, row2_y + 70, label, 16, WHITE, True)
        _section_text(draw, sx + 10, row2_y + 90, value, 22, WHITE, True)

    # ── 3. BOTTOM: People + Sonos ──
    bottom_y = row2_y + row2_h + 2
    bottom_h = HEIGHT - bottom_y

    if media_playing:
        # Two-column: people left, sonos right
        people_w = 260
        sonos_sx = people_w + 2
        sonos_sw = WIDTH - sonos_sx

        _section(draw, (0, bottom_y, people_w, HEIGHT), GREEN)
        _section_text(draw, 16, bottom_y + 10, "People", 20, WHITE, True)

        for i, p in enumerate(people[:2]):
            if not isinstance(p, dict):
                continue
            name = fit_text(p.get("name"), 16, "?")
            state = as_text(p.get("state"), "").lower()
            at_home = state == "home"
            py = bottom_y + 42 + i * 56

            dot_color = GREEN if at_home else ORANGE
            draw.ellipse((30, py + 8, 50, py + 28), fill=dot_color)
            _section_text(draw, 62, py + 4, name, 22, WHITE, True)
            _section_text(draw, 62, py + 28, "Home" if at_home else "Away", 14, WHITE)

        # Sonos block
        _section(draw, (sonos_sx, bottom_y, WIDTH, HEIGHT), BLUE)

        # Try to load album art from local cache
        album_art = None
        art_local = media.get("album_art_local", "")
        if art_local:
            try:
                art_img = Image.open(art_local)
                art_size = 160
                art_img = art_img.resize((art_size, art_size), Image.LANCZOS)
                album_art = art_img
            except Exception:
                pass

        if album_art:
            # Album art + track info layout
            art_x = sonos_sx + 16
            art_y = bottom_y + (bottom_h - 160) // 2
            img.paste(album_art, (art_x, art_y))

            text_x = art_x + 180
            _section_text(draw, text_x, bottom_y + 14, "NOW PLAYING", 16, WHITE, True)
            _section_text(draw, text_x, bottom_y + 44, media_artist, 24, WHITE, True)
            _section_text(draw, text_x, bottom_y + 76, media_title, 22, WHITE)
            _section_text(draw, text_x, bottom_y + 110, media_room, 18, WHITE)
            _section_text(draw, text_x, bottom_y + 134, media_state, 16, WHITE)

            # Now playing bars
            bar_x = text_x + 340
            bar_y = bottom_y + 28
            for bi, bh in enumerate([20, 34, 14, 42, 24, 32]):
                bx = bar_x + bi * 12
                draw.rectangle((bx, bar_y + 42 - bh, bx + 8, bar_y + 42), fill=WHITE if bi % 2 == 0 else YELLOW)

        elif media.get("picture"):
            # Has picture URL but local art failed — fallback to text
            _section_text(draw, sonos_sx + 20, bottom_y + 12, "NOW PLAYING", 16, WHITE, True)
            _section_text(draw, sonos_sx + 20, bottom_y + 40, media_artist, 24, WHITE, True)
            _section_text(draw, sonos_sx + 20, bottom_y + 72, media_title, 28, WHITE, True)
            _section_text(draw, sonos_sx + 20, bottom_y + 110, f"{media_room} \u2022 {media_state}", 16, WHITE)
        else:
            _section_text(draw, sonos_sx + 20, bottom_y + 18, "NOW PLAYING", 16, WHITE, True)
            _section_text(draw, sonos_sx + 20, bottom_y + 46, media_room, 22, WHITE, True)
            _section_text(draw, sonos_sx + 20, bottom_y + 76, media_title or "--", 32, WHITE, True)
            _section_text(draw, sonos_sx + 20, bottom_y + 118, media_artist or "", 20, WHITE)
            _section_text(draw, sonos_sx + 20, bottom_y + 148, media_state, 18, WHITE)

    else:
        # Sonos idle: people takes full width
        people_w = 522
        _section(draw, (0, bottom_y, people_w, HEIGHT), GREEN)
        _section_text(draw, 16, bottom_y + 10, "People", 20, WHITE, True)

        for i, p in enumerate(people[:3]):
            if not isinstance(p, dict):
                continue
            name = fit_text(p.get("name"), 16, "?")
            state = as_text(p.get("state"), "").lower()
            at_home = state == "home"
            py = bottom_y + 42 + i * 56

            dot_color = GREEN if at_home else ORANGE
            draw.ellipse((30, py + 8, 50, py + 28), fill=dot_color)
            _section_text(draw, 62, py + 4, name, 22, WHITE, True)
            _section_text(draw, 62, py + 28, "Home" if at_home else "Away", 14, WHITE)

        # Idle Sonos placeholder (thin strip)
        idle_x = people_w + 2
        _section(draw, (idle_x, bottom_y, WIDTH, HEIGHT), BLACK)
        _section_text(draw, idle_x + 20, bottom_y + 40, "Media", 16, (80, 80, 80))
        _section_text(draw, idle_x + 20, bottom_y + 64, "No active playback", 18, (100, 100, 100))

    return img


def render_risograph_dashboard(data: dict[str, Any]) -> Image.Image:
    """Render the Fire M4 Risograph poster layout for the 800x480 Spectra 6 panel."""
    img = Image.new("RGB", (WIDTH, HEIGHT), WHITE)
    draw = ImageDraw.Draw(img)
    s6.paper_background(img, dot_color=YELLOW, step=4)

    weather = data.get("weather") if isinstance(data.get("weather"), dict) else {}
    home = data.get("home") if isinstance(data.get("home"), dict) else {}
    labels = data.get("labels") if isinstance(data.get("labels"), dict) else {}
    people_raw = data.get("people") if isinstance(data.get("people"), list) else []
    sonos_raw = data.get("sonos") if isinstance(data.get("sonos"), list) else []

    updated_raw = as_text(data.get("updated_at"), "08:30")
    parts = updated_raw.split()
    time_part = parts[-1] if parts else "08:30"
    date_part = " ".join(parts[:-1]).upper() if len(parts) > 1 else "LIVE"
    instance_lbl = s6.fit_text_px(as_text(data.get("instance_label"), "HOME").upper(), s6.ufont(20, "Black"), 126)

    # --- 1. TOP BANNER (y=12..76) ---
    s6.riso_card(img, (14, 12, 205, 76), bg=YELLOW, radius=12, shadow=4, border=3)
    s6.crisp_text(img, (26, 16), s6.fit_text_px(time_part, s6.ufont(34, "Black"), 165), s6.ufont(34, "Black"), BLACK)
    s6.crisp_text(img, (28, 54), s6.fit_text_px(date_part, s6.mfont(12, True), 165), s6.mfont(12, True), BLACK, threshold=100)

    s6.riso_card(img, (217, 12, 365, 76), bg=RED, radius=12, shadow=4, border=3)
    s6.crisp_text(img, (230, 20), instance_lbl or "HOME", s6.ufont(20, "Black"), WHITE)
    s6.crisp_text(img, (230, 47), "RISO EDITION", s6.mfont(11, True), YELLOW, threshold=100)

    s6.riso_card(img, (377, 12, 782, 76), bg=WHITE, radius=12, shadow=4, border=3)
    s6.riso_card(img, (390, 22, 434, 66), bg=YELLOW, radius=8, shadow=2, border=2)
    draw.ellipse((402, 34, 422, 54), fill=RED, outline=BLACK, width=2)

    temp_val = as_float(weather.get("temperature"))
    temp_str = f"{temp_val:.1f}\u00b0" if temp_val is not None else "--\u00b0"
    cond_lbl = as_text(weather.get("condition_label") or weather.get("condition"), "Clear").replace("-", " ").replace("_", " ").upper()
    wind_val = as_float(weather.get("wind_speed"))
    wind_str = f"{wind_val:.0f}" if wind_val is not None else "--"
    hum_val = as_float(weather.get("humidity"))
    hum_str = f"{hum_val:.0f}%" if hum_val is not None else "--%"

    headline_w = s6.fit_text_px(f"{temp_str} \u2014 {cond_lbl}", s6.ufont(18, "Black"), 320)
    sub_w = s6.fit_text_px(f"OUTSIDE \u00b7 WIND {wind_str} KM/H \u00b7 HUM {hum_str}", s6.mfont(11, True), 320)
    s6.crisp_text(img, (448, 19), headline_w, s6.ufont(18, "Black"), BLACK)
    s6.crisp_text(img, (448, 46), sub_w, s6.mfont(11, True), BLACK, threshold=100)

    # --- 2. LEFT COLUMN: PEOPLE + FRONT DOOR + BLINDS & WASHER (x=14..290) ---
    people_cards = [p for p in people_raw if isinstance(p, dict)][:2]
    while len(people_cards) < 2:
        people_cards.append({"name": f"Person {len(people_cards) + 1}", "state": "home"})

    for idx, p in enumerate(people_cards):
        cy0 = 90 + idx * 84
        cy1 = cy0 + 72
        pname = as_text(p.get("name"), f"Person {idx + 1}")
        pstate = as_text(p.get("state"), "home").lower()
        is_home = pstate == "home"
        initial = pname[0].upper() if pname else "?"
        avatar_tint = GREEN if idx == 0 else RED
        badge_bg = GREEN if is_home else RED
        badge_fg = BLACK if is_home else WHITE
        badge_txt = "HOME" if is_home else "AWAY"

        s6.riso_card(img, (14, cy0, 290, cy1), bg=WHITE, radius=12, shadow=4, border=3)
        s6.riso_card(img, (26, cy0 + 14, 70, cy0 + 58), bg=avatar_tint, halftone=(WHITE, avatar_tint, "sparse"), radius=22, shadow=2, border=2)
        s6.crisp_text(img, (39, cy0 + 23), initial, s6.ufont(20, "Black"), BLACK)
        s6.crisp_text(img, (82, cy0 + 14), s6.fit_text_px(pname, s6.ufont(18, "Bold"), 116), s6.ufont(18, "Bold"), BLACK)
        s6.crisp_text(img, (82, cy0 + 39), f"PRESENCE \u00b7 {badge_txt}", s6.mfont(10, True), BLACK, threshold=100)
        s6.pill(img, 204, cy0 + 22, badge_txt, bg=badge_bg, fg=badge_fg, size=10, pad_x=10, pad_y=5)

    # Front Door Lock Card (y=258..352)
    door_locked = as_bool(home.get("door_locked"))
    if door_locked is None:
        door_locked = True
    door_tint = GREEN if door_locked else RED
    door_title = "LOCKED" if door_locked else "UNLOCKED"
    door_lbl = as_text(labels.get("door"), "FRONT DOOR").upper()
    door_det = as_text(labels.get("door_detail"), "SECURITY").upper()

    s6.riso_card(img, (14, 258, 290, 352), bg=WHITE, halftone=(WHITE, door_tint, "sparse"), radius=12, shadow=4, border=3)
    s6.riso_card(img, (28, 276, 80, 328), bg=WHITE, radius=10, shadow=2, border=2)
    draw.arc((42, 283, 66, 307), 180, 0, fill=BLACK, width=3)
    draw.rectangle((39, 297, 69, 320), fill=BLACK if door_locked else RED)
    draw.ellipse((51, 305, 57, 311), fill=WHITE)
    s6.crisp_text(img, (94, 276), door_title, s6.ufont(21, "Black"), BLACK)
    s6.crisp_text(img, (94, 306), s6.fit_text_px(f"{door_lbl} \u00b7 {door_det}", s6.mfont(11, True), 184), s6.mfont(11, True), BLACK, threshold=100)

    # Blinds & Washer Dual Strip (y=364..462)
    blinds_open = as_bool(home.get("blinds_open"))
    if blinds_open is None:
        blinds_open = True
    blind_pos = as_float(home.get("blind_position"))
    blind_pos_str = f"POSITION {blind_pos:.0f}%" if blind_pos is not None else as_text(labels.get("blinds_detail"), "POSITION").upper()
    s6.riso_card(img, (14, 364, 146, 462), bg=WHITE, halftone=(WHITE, YELLOW, "sparse"), radius=12, shadow=4, border=3)
    s6.crisp_text(img, (26, 374), s6.fit_text_px(as_text(labels.get("blinds"), "BLINDS").upper(), s6.mfont(11, True), 108), s6.mfont(11, True), BLACK, threshold=100)
    s6.crisp_text(img, (26, 396), "OPEN" if blinds_open else "SHUT", s6.ufont(21, "Black"), BLACK)
    s6.crisp_text(img, (26, 430), s6.fit_text_px(blind_pos_str, s6.mfont(10, True), 108), s6.mfont(10, True), BLACK, threshold=100)

    washer_run = bool(as_bool(home.get("washer_running")))
    s6.riso_card(img, (158, 364, 290, 462), bg=WHITE, halftone=(WHITE, GREEN, "sparse") if washer_run else None, radius=12, shadow=4, border=3)
    s6.crisp_text(img, (170, 374), s6.fit_text_px(as_text(labels.get("washer"), "WASHER").upper(), s6.mfont(11, True), 108), s6.mfont(11, True), BLACK, threshold=100)
    s6.crisp_text(img, (170, 396), "RUN" if washer_run else "IDLE", s6.ufont(21, "Black"), BLACK)
    s6.crisp_text(img, (170, 430), s6.fit_text_px(as_text(labels.get("washer_detail"), "UTILITY").upper(), s6.mfont(10, True), 108), s6.mfont(10, True), BLACK, threshold=100)

    # --- 3. RIGHT TOP: INDOOR & HEATING (x=304..782, y=90..268) ---
    s6.riso_card(img, (304, 90, 782, 268), bg=WHITE, radius=12, shadow=4, border=3)
    s6.crisp_text(img, (322, 105), "INDOOR & HEATING", s6.ufont(15, "Black"), BLACK)
    draw.line((545, 115, 622, 115), fill=BLACK, width=3)
    s6.pill(img, 632, 101, "SCHEDULE ACTIVE", bg=YELLOW, fg=BLACK, size=9, pad_x=8, pad_y=4)

    t_in = as_float(home.get("thermostat_temp"))
    t_in_str = f"{t_in:.0f}\u00b0C" if t_in is not None else "--\u00b0C"
    s6.riso_card(img, (322, 136, 536, 250), bg=WHITE, halftone=(WHITE, YELLOW, "sparse"), radius=10, shadow=3, border=2)
    s6.crisp_text(img, (338, 145), "CURRENT TEMP", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (338, 168), t_in_str, s6.ufont(46, "Black"), BLACK)

    s6.riso_card(img, (552, 136, 764, 250), bg=WHITE, halftone=(WHITE, BLUE, "sparse"), radius=10, shadow=3, border=2)
    s6.crisp_text(img, (568, 145), "INDOOR HUMIDITY", s6.mfont(12, True), BLACK, threshold=100)
    s6.crisp_text(img, (568, 168), hum_str, s6.ufont(46, "Black"), BLACK)

    # --- 4. RIGHT BOTTOM: RISO BLUE MUSIC / SONOS CARD (x=304..782, y=282..462) ---
    s6.riso_card(img, (304, 282, 782, 462), bg=BLUE, radius=12, shadow=4, border=3)
    s6.crisp_text(img, (322, 296), "MUSIC ASSISTANT \u00b7 SONOS", s6.mfont(12, True), WHITE, threshold=100)

    active_player = next(
        (p for p in sonos_raw if isinstance(p, dict) and as_text(p.get("state"), "").lower() == "playing"),
        None,
    )
    primary_player = active_player or (sonos_raw[0] if sonos_raw and isinstance(sonos_raw[0], dict) else {})
    media_room = as_text(primary_player.get("room"), "Living Room")
    media_title = as_text(primary_player.get("title"), "")
    media_artist = as_text(primary_player.get("artist"), "")
    is_playing = active_player is not None

    status_pill_txt = "PLAYING" if is_playing else f"{max(1, len(sonos_raw))} ROOMS IDLE"
    s6.pill(img, 642, 293, status_pill_txt, bg=GREEN if is_playing else YELLOW, fg=BLACK, size=9, pad_x=8, pad_y=4)

    # Left art / poster tile inside blue card
    s6.riso_card(img, (322, 326, 416, 444), bg=YELLOW, radius=10, shadow=3, border=3)
    art_local = as_text(primary_player.get("album_art_local"), "")
    art_pasted = False
    if is_playing and art_local and Path(art_local).exists():
        try:
            with Image.open(art_local) as raw_art:
                dithered_art = s6.dither_crop_for_panel(raw_art, (88, 112))
                img.paste(dithered_art, (325, 329))
                draw.rounded_rectangle((322, 326, 416, 444), radius=10, fill=None, outline=BLACK, width=3)
                art_pasted = True
        except Exception:
            art_pasted = False

    if not art_pasted:
        draw.polygon([(325, 360), (413, 329), (413, 385), (325, 415)], fill=RED)
        draw.rounded_rectangle((322, 326, 416, 444), radius=10, fill=None, outline=BLACK, width=3)
        draw.ellipse((350, 402, 368, 418), fill=BLACK)
        draw.ellipse((378, 396, 396, 412), fill=BLACK)
        draw.rectangle((364, 356, 369, 408), fill=BLACK)
        draw.rectangle((392, 350, 397, 402), fill=BLACK)
        draw.polygon([(364, 356), (397, 350), (397, 362), (364, 368)], fill=BLACK)

    if is_playing and media_title and media_title != "--":
        s6.crisp_text(img, (434, 328), s6.fit_text_px(media_title, s6.ufont(22, "Black"), 330), s6.ufont(22, "Black"), WHITE)
        s6.crisp_text(img, (434, 362), s6.fit_text_px(f"{media_artist} \u00b7 {media_room}".upper(), s6.mfont(12, True), 330), s6.mfont(12, True), YELLOW, threshold=100)
    else:
        s6.crisp_text(img, (434, 330), s6.fit_text_px(media_room, s6.ufont(26, "Black"), 330), s6.ufont(26, "Black"), WHITE)
        s6.crisp_text(img, (434, 366), "NO ACTIVE PLAYBACK \u00b7 READY", s6.mfont(12, True), YELLOW, threshold=100)

    room_names = [as_text(p.get("room"), "").upper() for p in sonos_raw if isinstance(p, dict) and as_text(p.get("room"), "") != "--"]
    if not room_names:
        room_names = ["LIVING ROOM", "BEDROOM", "KITCHEN", "GYM"]
    zx = 434
    for idx, rname in enumerate(room_names[:5]):
        short_r = rname.replace("SONOS ", "")
        pw, _ = s6.pill(img, zx, 408, short_r, bg=YELLOW if idx == 0 else WHITE, fg=BLACK, size=8, pad_x=7, pad_y=4, border=2)
        zx += pw + 6
        if zx > 720:
            break

    img.info["spectra6_exact"] = True
    return img


def remap_to_panel_palette(img: Image.Image) -> Image.Image:
    if img.info.get("spectra6_exact"):
        return s6.quantize_for_panel(img)
    palette = Image.new("P", (1, 1))
    flat: list[int] = []
    for rgb in PANEL_PALETTE:
        flat.extend(rgb)
    flat.extend([0, 0, 0] * (256 - len(PANEL_PALETTE)))
    palette.putpalette(flat)
    return img.quantize(palette=palette, dither=Image.Dither.FLOYDSTEINBERG)


def build(payload_path: Path = DEFAULT_PAYLOAD) -> Image.Image:
    data = load_payload(payload_path)
    layout = as_text(data.get("layout_variant"), "risograph").lower()
    if layout == "risograph":
        return render_risograph_dashboard(data)
    if layout == "bento":
        return render_bento_dashboard(data)
    return render_dashboard(data)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render the HA dashboard plugin payload to a seven-colour indexed PNG.")
    parser.add_argument("--payload", type=Path, default=DEFAULT_PAYLOAD, help="TRMNL merge_variables payload or unwrapped merge variables object.")
    parser.add_argument("--output", type=Path, default=OUT_PATH, help="Panel-ready indexed PNG output path.")
    parser.add_argument("--source-output", type=Path, default=SOURCE_PATH, help="RGB source PNG output path for visual debugging.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.source_output.parent.mkdir(parents=True, exist_ok=True)

    source = build(args.payload)
    source.save(args.source_output)
    remapped = remap_to_panel_palette(source)
    remapped.save(args.output, optimize=True)

    colors = remapped.convert("RGB").getcolors(maxcolors=256) or []
    print(f"Wrote {args.output}")
    print(f"Source {args.source_output}")
    print("Palette use:")
    for count, rgb in sorted(colors, reverse=True):
        print(f"  #{rgb[0]:02X}{rgb[1]:02X}{rgb[2]:02X}: {count}")


if __name__ == "__main__":
    main()
