from dotenv import load_dotenv
import datetime
import json
import os
from pathlib import Path
import requests
from trmnl_transport import larapaper_session

load_dotenv()
load_dotenv(os.getenv("TRMNL_HA_DASHBOARD_ENV", "/home/dave/.env.trmnl-ha-dashboard"))

HA_URL = os.getenv("HA_URL", "http://192.168.1.89:8123").strip()
HA_TOKEN = os.getenv("HA_TOKEN", "").strip()
TRMNL_WEBHOOK_URL = os.getenv("TRMNL_WEBHOOK_URL", "").strip()
TRMNL_UPDATED_AT_FORMAT = os.getenv("TRMNL_UPDATED_AT_FORMAT", "%d %b %H:%M")
CACHE_FILE = os.getenv("TRMNL_CACHE_FILE", "/home/dave/.trmnl_ha_cache.json")
DASHBOARD_TITLE = os.getenv("TRMNL_DASHBOARD_TITLE", "Home Assistant").strip()
INSTANCE_LABEL = os.getenv("TRMNL_INSTANCE_LABEL", "Home").strip()
LAYOUT_VARIANT = os.getenv("TRMNL_LAYOUT_VARIANT", "risograph").strip()
COLOUR_PROFILE = os.getenv("TRMNL_COLOUR_PROFILE", "inky_spectra_7").strip()
HA_MANAGED_CONFIG = os.getenv("TRMNL_HA_MANAGED_CONFIG", "0").strip().lower() in {"1", "true", "yes", "on"}
WEATHER_ENTITY = os.getenv("TRMNL_WEATHER_ENTITY", "weather.forecast_home").strip()
PERSON_ENTITIES = [e.strip() for e in os.getenv("TRMNL_PERSON_ENTITIES", "person.example").split(",") if e.strip()]
SONOS_ENTITIES = [e.strip() for e in os.getenv("TRMNL_SONOS_ENTITIES", "").split(",") if e.strip()]
LIGHT_ENTITIES = [e.strip() for e in os.getenv("TRMNL_LIGHT_ENTITIES", "").split(",") if e.strip()]
LIGHT_LABELS = [e.strip() for e in os.getenv("TRMNL_LIGHT_LABELS", "").split(",") if e.strip()]
DOOR_ENTITY = os.getenv("TRMNL_DOOR_ENTITY", "").strip()
WASHER_ENTITY = os.getenv("TRMNL_WASHER_ENTITY", "").strip()
BLIND_ENTITY = os.getenv("TRMNL_BLIND_ENTITY", "").strip()
BLIND_OPEN_POSITION = os.getenv("TRMNL_BLIND_OPEN_POSITION", "").strip()
THERMOSTAT_ENTITY = os.getenv("TRMNL_THERMOSTAT_ENTITY", "").strip()
DOOR_LABEL = os.getenv("TRMNL_DOOR_LABEL", "Front door").strip()
DOOR_DETAIL_LABEL = os.getenv("TRMNL_DOOR_DETAIL_LABEL", "Security").strip()
WASHER_LABEL = os.getenv("TRMNL_WASHER_LABEL", "Washer").strip()
WASHER_DETAIL_LABEL = os.getenv("TRMNL_WASHER_DETAIL_LABEL", "Utility").strip()
BLIND_LABEL = os.getenv("TRMNL_BLIND_LABEL", "Blinds").strip()
BLIND_DETAIL_LABEL = os.getenv("TRMNL_BLIND_DETAIL_LABEL", "Position").strip()
THERMOSTAT_LABEL = os.getenv("TRMNL_THERMOSTAT_LABEL", "Climate").strip()
THERMOSTAT_DETAIL_LABEL = os.getenv("TRMNL_THERMOSTAT_DETAIL_LABEL", "Indoor").strip()
SONOS_LABEL = os.getenv("TRMNL_SONOS_LABEL", "Sonos").strip()
PEOPLE_LABEL = os.getenv("TRMNL_PEOPLE_LABEL", "People").strip()
MEDIA_LABEL = os.getenv("TRMNL_MEDIA_LABEL", "Media").strip()
GENERIC_ENTITY_IDS = [e.strip() for e in os.getenv("TRMNL_GENERIC_ENTITIES", "").split(",") if e.strip()]
GENERIC_ENTITY_LABELS = [e.strip() for e in os.getenv("TRMNL_GENERIC_LABELS", "").split(",") if e.strip()]
GENERIC_ENTITY_ICONS = [e.strip() for e in os.getenv("TRMNL_GENERIC_ICONS", "").split(",") if e.strip()]
GENERIC_ENTITY_COLOURS = [e.strip() for e in os.getenv("TRMNL_GENERIC_STATUS_COLOURS", "").split(",") if e.strip()]
SIDECAR_PAYLOAD_PATH = os.getenv("TRMNL_SIDECAR_PAYLOAD_PATH", "").strip()

SLOT_NAMES = (
    "top_left",
    "top_right",
    "status_1",
    "status_2",
    "status_3",
    "bottom_left",
    "bottom_right",
)
DEFAULT_SLOT_TYPES = {
    "top_left": "weather",
    "top_right": "indoor",
    "status_1": "door_lock",
    "status_2": "cover",
    "status_3": "washer",
    "bottom_left": "person_group",
    "bottom_right": "media",
}
DEFAULT_SLOT_LABELS = {
    "status_1": ("Front door", "Security"),
    "status_2": ("Blinds", "Position"),
    "status_3": ("Washer", "Utility"),
    "bottom_left": ("People", ""),
    "bottom_right": ("Media", "Sonos"),
}


def helper_value(entity_id: str, fallback: str = "") -> str:
    if not HA_MANAGED_CONFIG:
        return fallback
    try:
        state = fetch_entity(entity_id).get("state", "")
    except Exception as err:
        print(f"WARN helper {entity_id}: {err}")
        return fallback
    if state in ("unknown", "unavailable", None):
        return fallback
    return str(state).strip()


def load_cache() -> dict:
    try:
        with open(CACHE_FILE) as f:
            return json.load(f)
    except Exception:
        return {}


def save_cache(cache: dict) -> None:
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump(cache, f)
    except Exception as e:
        print(f"WARN cache write failed: {e}")


def fetch_entity(entity_id: str) -> dict:
    if not entity_id:
        raise ValueError("entity_id is required")
    resp = requests.get(
        f"{HA_URL}/api/states/{entity_id}",
        headers={"Authorization": f"Bearer {HA_TOKEN}"},
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()


def fetch_people() -> list:
    people = []
    for eid in PERSON_ENTITIES:
        try:
            e = fetch_entity(eid)
            people.append({
                "name": e["attributes"].get("friendly_name", eid).split("'s")[0].split("'")[0],
                "state": e["state"],
            })
        except Exception as err:
            print(f"Error fetching {eid}: {err}")
            people.append({"name": eid, "state": "unknown"})
    return people


CONDITION_LABELS = {
    "partlycloudy": "Partly Cloudy",
    "clear-night": "Clear Night",
    "sunny": "Sunny",
    "cloudy": "Cloudy",
    "fog": "Foggy",
    "hail": "Hail",
    "lightning": "Lightning",
    "lightning-rainy": "Thunderstorm",
    "pouring": "Pouring Rain",
    "rainy": "Rainy",
    "snowy": "Snowy",
    "snowy-rainy": "Sleet",
    "windy": "Windy",
    "windy-variant": "Windy",
    "exceptional": "Unusual",
}


def fetch_weather() -> dict:
    try:
        e = fetch_entity(WEATHER_ENTITY)
        attrs = e["attributes"]
        raw = e["state"]
        label = CONDITION_LABELS.get(raw, raw.replace("-", " ").title())
        return {
            "condition": raw,
            "condition_label": label,
            "temperature": attrs.get("temperature"),
            "humidity": attrs.get("humidity"),
            "wind_speed": attrs.get("wind_speed"),
        }
    except Exception as err:
        print(f"Error fetching weather: {err}")
        return {}


def _download_album_art(picture_url: str, room: str) -> str:
    cache_dir = Path(os.getenv("TRMNL_ALBUM_ART_DIR", "/home/dave/tmp/album_art"))
    cache_dir.mkdir(parents=True, exist_ok=True)
    safe_room = "".join(c for c in room if c.isalnum() or c in " _-").rstrip().replace(" ", "_")
    cache_path = cache_dir / f"{safe_room}_art.png"

    try:
        resp = requests.get(picture_url, headers={"Authorization": f"Bearer {HA_TOKEN}"}, timeout=10)
        resp.raise_for_status()
        cache_path.write_bytes(resp.content)
        return str(cache_path)
    except Exception as e:
        print(f"Album art download failed for {room}: {e}")
        return ""


def fetch_sonos() -> list:
    rooms = []
    for eid in SONOS_ENTITIES:
        try:
            e = fetch_entity(eid)
            if e["state"] in ("unavailable", "unknown"):
                continue

            picture = e["attributes"].get("entity_picture", "")
            if picture and picture.startswith("/"):
                picture = f"{HA_URL}{picture}"

            room_name = e["attributes"].get("friendly_name", eid)
            album_art_local = ""
            if picture:
                album_art_local = _download_album_art(picture, room_name)

            rooms.append({
                "room": room_name,
                "state": e["state"],
                "title": e["attributes"].get("media_title", ""),
                "artist": e["attributes"].get("media_artist", ""),
                "picture": picture,
                "album_art_local": album_art_local,
            })
        except Exception:
            continue
    return rooms


def fetch_lights() -> list:
    lights = []
    for index, eid in enumerate(LIGHT_ENTITIES):
        try:
            e = fetch_entity(eid)
            state = e["state"]
            lights.append({
                "label": LIGHT_LABELS[index] if index < len(LIGHT_LABELS) else e["attributes"].get("friendly_name", eid),
                "state": state,
                "on": state == "on",
            })
        except Exception as err:
            print(f"Error fetching {eid}: {err}")
            lights.append({"label": LIGHT_LABELS[index] if index < len(LIGHT_LABELS) else eid, "state": "unknown", "on": False})
    return lights


def fetch_generic_entities() -> list:
    entities = []
    entity_ids = [e.strip() for e in helper_value("input_text.trmnl_ha_dashboard_generic_entities", ",".join(GENERIC_ENTITY_IDS)).split(",") if e.strip()]
    labels = [e.strip() for e in helper_value("input_text.trmnl_ha_dashboard_generic_labels", ",".join(GENERIC_ENTITY_LABELS)).split(",") if e.strip()]
    icons = [e.strip() for e in helper_value("input_text.trmnl_ha_dashboard_generic_icons", ",".join(GENERIC_ENTITY_ICONS)).split(",") if e.strip()]
    colours = [e.strip() for e in helper_value("input_text.trmnl_ha_dashboard_generic_status_colours", ",".join(GENERIC_ENTITY_COLOURS)).split(",") if e.strip()]

    for index, eid in enumerate(entity_ids):
        try:
            e = fetch_entity(eid)
            attrs = e.get("attributes", {})
            unit = attrs.get("unit_of_measurement", "")
            entities.append({
                "id": eid,
                "label": labels[index] if index < len(labels) else attrs.get("friendly_name", eid),
                "state": e.get("state", "unknown"),
                "detail": unit or attrs.get("device_class", "") or eid,
                "unit": unit,
                "icon": icons[index] if index < len(icons) else attrs.get("device_class", "generic"),
                "status_colour": colours[index] if index < len(colours) else "white",
            })
        except Exception as err:
            print(f"Error fetching generic entity {eid}: {err}")
            entities.append({
                "id": eid,
                "label": labels[index] if index < len(labels) else eid,
                "state": "unknown",
                "detail": "Unavailable",
                "unit": "",
                "icon": icons[index] if index < len(icons) else "generic",
                "status_colour": colours[index] if index < len(colours) else "white",
            })
    return entities


def slot_config() -> dict:
    slots = {}
    for name in SLOT_NAMES:
        env_prefix = f"TRMNL_{name.upper()}"
        helper_prefix = f"input_text.trmnl_ha_dashboard_{name}"
        default_label, default_detail = DEFAULT_SLOT_LABELS.get(name, ("", ""))
        default_type = os.getenv(f"{env_prefix}_CARD_TYPE", DEFAULT_SLOT_TYPES[name]).strip() or DEFAULT_SLOT_TYPES[name]
        slots[name] = {
            "type": helper_value(f"input_select.trmnl_ha_dashboard_{name}_card_type", default_type) or default_type,
            "entity": helper_value(f"{helper_prefix}_entity", os.getenv(f"{env_prefix}_ENTITY", "").strip()),
            "label": helper_value(f"{helper_prefix}_label", os.getenv(f"{env_prefix}_LABEL", default_label).strip()),
            "detail_label": helper_value(f"{helper_prefix}_detail_label", os.getenv(f"{env_prefix}_DETAIL_LABEL", default_detail).strip()),
        }
    return slots


def fetch_home_status(cache: dict) -> dict:
    result = {}
    cached_home = cache.get("home", {})

    try:
        door = fetch_entity(DOOR_ENTITY)
        result["door_locked"] = door["state"] == "off"  # device_class:lock — off=locked, on=unlocked
    except Exception as e:
        print(f"ERROR door: {e}")
        result["door_locked"] = cached_home.get("door_locked", None)

    try:
        washer = fetch_entity(WASHER_ENTITY)
        result["washer_running"] = washer["state"] == "on"
    except Exception as e:
        print(f"ERROR washer: {e}")
        result["washer_running"] = cached_home.get("washer_running", None)

    try:
        blind = fetch_entity(BLIND_ENTITY)
        pos = blind["attributes"].get("current_position", None)
        if pos is not None:
            result["blind_position"] = pos
            if BLIND_OPEN_POSITION:
                result["blinds_open"] = float(pos) == float(BLIND_OPEN_POSITION)
            else:
                result["blinds_open"] = blind["state"] == "open"
        else:
            raise ValueError("current_position is None")
    except Exception as e:
        print(f"ERROR blinds: {e} — using cached value")
        result["blind_position"] = cached_home.get("blind_position", "unavailable")
        result["blinds_open"] = cached_home.get("blinds_open", False)

    try:
        temp = fetch_entity(THERMOSTAT_ENTITY)
        if temp["state"] not in ("unavailable", "unknown"):
            result["thermostat_temp"] = float(
                temp["attributes"].get("current_temperature")
                or temp["attributes"].get("temperature")
                or temp["state"]
            )
        else:
            raise ValueError(f"temp state={temp['state']}")
    except Exception as e:
        print(f"ERROR temp: {e} — using cached value")
        result["thermostat_temp"] = cached_home.get("thermostat_temp", None)

    return result


def write_sidecar_payload(payload: dict) -> None:
    if not SIDECAR_PAYLOAD_PATH:
        return
    path = Path(SIDECAR_PAYLOAD_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")


def main() -> None:
    if not TRMNL_WEBHOOK_URL:
        raise RuntimeError("TRMNL_WEBHOOK_URL is required")
    if not HA_TOKEN:
        raise RuntimeError("HA_TOKEN is required")

    cache = load_cache()
    home = fetch_home_status(cache)

    # Update cache with any good values we got this run
    cache["home"] = {
        k: v for k, v in home.items()
        if v is not None and v != "unavailable"
    }
    save_cache(cache)

    payload = {
        "merge_variables": {
            "dashboard_title": DASHBOARD_TITLE,
            "instance_label": INSTANCE_LABEL,
            "layout_variant": LAYOUT_VARIANT,
            "colour_profile": COLOUR_PROFILE,
            "updated_at": datetime.datetime.now().strftime(TRMNL_UPDATED_AT_FORMAT),
            "labels": {
                "door": DOOR_LABEL,
                "door_detail": DOOR_DETAIL_LABEL,
                "washer": WASHER_LABEL,
                "washer_detail": WASHER_DETAIL_LABEL,
                "blinds": BLIND_LABEL,
                "blinds_detail": BLIND_DETAIL_LABEL,
                "thermostat": THERMOSTAT_LABEL,
                "thermostat_detail": THERMOSTAT_DETAIL_LABEL,
                "sonos": SONOS_LABEL,
                "people": PEOPLE_LABEL,
                "media": MEDIA_LABEL,
            },
            "slots": slot_config(),
            "generic_entities": fetch_generic_entities(),
            "people": fetch_people(),
            "weather": fetch_weather(),
            "sonos": fetch_sonos(),
            "lights": fetch_lights(),
            "home": home,
        }
    }

    write_sidecar_payload(payload)

    resp = larapaper_session().post(TRMNL_WEBHOOK_URL, json=payload, timeout=20)
    if resp.status_code != 200:
        raise RuntimeError(f"Webhook failed: {resp.status_code} {resp.text}")
    print(f"OK - dashboard pushed at {payload['merge_variables']['updated_at']}")


if __name__ == "__main__":
    main()
