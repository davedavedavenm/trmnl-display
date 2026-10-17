# Spectra 6 Risograph & Editorial Sidecar Suite Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Upgrade all 6 TRMNL sidecar renderers (`ha_dashboard`, `bus`, `sonos`, `calendar`, `jen_morning`, `jen_coming_home`) to use a shared Spectra 6 print engine (`scripts/spectra6_print.py`) with `Unbounded` + `Space Mono` thresholded typography, ordered 2×2 Bayer halftones, zero Floyd-Steinberg UI noise, and deploy them to `khpi5` and `trmnl-pi`.

**Architecture:** A shared helper module (`scripts/spectra6_print.py`) and bundled font directory (`scripts/fonts/`) provide exact 6-colour palette quantization (`Image.Dither.NONE`), 1-bit thresholded text rendering (`crisp_text`), rounded Risograph cards with hard offset drop shadows (`riso_card`), ordered halftones (`fill_halftone_box`), and pill badges (`pill`). Each of the 6 sidecar renderers imports `spectra6_print` to render its approved design while preserving its existing CLI flags, LaraPaper DB/payload readers, and plugin `settings.yml` contracts.

**Tech Stack:** Python 3.11+, Pillow (`PIL`), PyYAML, SQLite3, LaraPaper BYOS on `khpi5`, `show_img.bin` (`EP73_SPECTRA_800x480`) on `trmnl-pi`.

**Spec:** `docs/superpowers/specs/2026-10-17-spectra6-risograph-suite-design.md`

## Global Constraints

- Output images must be exact `800×480` indexed PNGs (`mode == "P"`).
- `PANEL_PALETTE` must contain only the 6 physical Spectra 6 pigments: `[(0, 0, 0), (255, 255, 255), (0, 255, 0), (0, 0, 255), (255, 0, 0), (255, 255, 0)]`. Never include `(255, 140, 0)` in `PANEL_PALETTE`; render orange via `RED` + `YELLOW` checkerboard halftones.
- UI chrome (backgrounds, cards, borders, text, icons) must be quantized with `Image.Dither.NONE`. Only embedded photographic album art inside `render_sonos_sidecar.py` / `render_colour_dashboard.py` may use `Image.Dither.FLOYDSTEINBERG` cropped strictly to its art frame before pasting.
- Preserve all plugin portability contracts: `scripts/validate_trmnl_ha_plugin_contract.py` and `scripts/validate_colour_dashboard.py` must pass.
- Never hardcode house-specific entity IDs or secrets into repo scripts; read from payload/DB/env with generic fallbacks.

## Review Focus

- Empty or partial payloads (e.g., empty `departures`, empty `sonos` or `people` lists, empty `days` in calendar, missing `updated_at`) must render clean fallback states without raising `IndexError`, `KeyError`, or `ZeroDivisionError`.
- Long strings (long bus destinations, long calendar event summaries, long Sonos track titles, long Harry Potter quotes) must truncate or wrap cleanly within their card boundaries without overflowing neighboring cards.
- Missing or corrupt base64 album art in `render_sonos_sidecar.py` must fall back gracefully to the geometric Blue Note poster sleeve.
- `validate_colour_dashboard.py` requires all 6 panel colours (`len(rgb) == 6`) to be present in every validated HA dashboard output; `render_risograph_dashboard` must guarantee all 6 colours (`BLACK`, `WHITE`, `GREEN`, `BLUE`, `RED`, `YELLOW`) appear in every frame.
- `render_calendar_dayview.py` must map `"orange"` calendar source colours to `RED` + `YELLOW` checkerboard spines/pills rather than solid `RED` so orange and red calendars remain visually distinct.

---

### Task 1: Shared Spectra 6 Print Engine & Fonts (`scripts/spectra6_print.py`, `scripts/fonts/`)

**Files:**
- Create: `scripts/fonts/Unbounded-Variable.woff2`
- Create: `scripts/fonts/SpaceMono-Bold.ttf`
- Create: `scripts/fonts/SpaceMono-Regular.ttf`
- Create: `scripts/spectra6_print.py`
- Create: `scripts/validate_spectra6_suite.py`

**Interfaces:**
- Produces in `scripts/spectra6_print.py`:
  - `WIDTH = 800`, `HEIGHT = 480`
  - `BLACK = (0, 0, 0)`, `WHITE = (255, 255, 255)`, `GREEN = (0, 255, 0)`, `BLUE = (0, 0, 255)`, `RED = (255, 0, 0)`, `YELLOW = (255, 255, 0)`
  - `PANEL_PALETTE: list[tuple[int, int, int]]`
  - `ufont(size: int, weight: str = "Bold") -> ImageFont.FreeTypeFont | ImageFont.ImageFont`
  - `mfont(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont`
  - `crisp_text(img: Image.Image, xy: tuple[int, int], text_str: str, font: Any, fill: tuple[int, int, int] = BLACK, threshold: int = 110) -> tuple[int, int]`
  - `fit_text_px(text_str: str, font: Any, max_width: int) -> str`
  - `wrap_text_px(text_str: str, font: Any, max_width: int, max_lines: int = 3) -> list[str]`
  - `fill_halftone_box(img: Image.Image, box: tuple[int, int, int, int], c1: tuple[int, int, int], c2: tuple[int, int, int], mode: str = "sparse", radius: int = 0, border: int = 0) -> None`
  - `riso_card(img: Image.Image, box: tuple[int, int, int, int], bg: tuple[int, int, int] = WHITE, halftone: tuple[tuple[int, int, int], tuple[int, int, int], str] | None = None, radius: int = 12, shadow: int = 4, border: int = 3) -> None`
  - `pill(img: Image.Image, x: int, y: int, text_str: str, bg: tuple[int, int, int] = YELLOW, fg: tuple[int, int, int] = BLACK, size: int = 10, pad_x: int = 10, pad_y: int = 5, border: int = 2, outline_col: tuple[int, int, int] = BLACK, halftone: tuple[tuple[int, int, int], tuple[int, int, int], str] | None = None) -> tuple[int, int]`
  - `quantize_for_panel(img: Image.Image) -> Image.Image`
  - `dither_crop_for_panel(img: Image.Image, size: tuple[int, int]) -> Image.Image`

- [ ] **Step 1: Write the failing test in `scripts/validate_spectra6_suite.py`**

```python
#!/usr/bin/env python3
from __future__ import annotations
from PIL import Image
import spectra6_print as s6

def test_primitives() -> None:
    canvas = Image.new("RGB", (s6.WIDTH, s6.HEIGHT), s6.WHITE)
    s6.riso_card(canvas, (10, 10, 200, 100), bg=s6.WHITE, halftone=(s6.WHITE, s6.YELLOW, "sparse"))
    s6.pill(canvas, 20, 20, "TEST", bg=s6.GREEN, fg=s6.BLACK)
    s6.crisp_text(canvas, (20, 50), "Hello Spectra", s6.ufont(20, "Black"), s6.BLACK)
    out = s6.quantize_for_panel(canvas)
    assert out.mode == "P"
    assert out.size == (800, 480)
    colors = {rgb for _, rgb in (out.convert("RGB").getcolors(maxcolors=256) or [])}
    assert colors <= set(s6.PANEL_PALETTE)
    assert s6.fit_text_px("A very long string that must truncate", s6.ufont(24, "Black"), 120).endswith("...")
    print("OK spectra6_print primitives")

if __name__ == "__main__":
    test_primitives()
```

- [ ] **Step 2: Run `python scripts/validate_spectra6_suite.py` to verify it fails**

Run: `python scripts/validate_spectra6_suite.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'spectra6_print'`

- [ ] **Step 3: Copy fonts into `scripts/fonts/` and implement `scripts/spectra6_print.py`**

Copy `Unbounded-Variable.woff2` from `C:\Users\Dave\repos\home-assistant\www\fire\fonts-riso\Unbounded-Variable.woff2` and `SpaceMono-Bold.ttf` / `SpaceMono-Regular.ttf` from `C:\Users\Dave\AppData\Local\Temp\opencode\` into `scripts/fonts/`, and implement all functions listed in Task 1 Interfaces in `scripts/spectra6_print.py`.

- [ ] **Step 4: Run `python scripts/validate_spectra6_suite.py` to verify it passes**

Run: `python scripts/validate_spectra6_suite.py`
Expected: `OK spectra6_print primitives`

- [ ] **Step 5: Commit Task 1**

```bash
git add scripts/fonts/ scripts/spectra6_print.py scripts/validate_spectra6_suite.py
git commit -m "feat(renderer): add shared Spectra 6 Risograph print engine and fonts"
```

---

### Task 2: Home Assistant Risograph Dashboard (`scripts/render_colour_dashboard.py` & `plugins/trmnl-ha-dashboard/`)

**Files:**
- Modify: `plugins/trmnl-ha-dashboard/settings.yml`
- Modify: `plugins/trmnl-ha-dashboard/fields.schema.json`
- Modify: `plugins/trmnl-ha-dashboard/payload.example.json`
- Modify: `scripts/trmnl_ha_dashboard.py`
- Modify: `scripts/render_colour_dashboard.py`
- Modify: `scripts/validate_colour_dashboard.py`

**Interfaces:**
- Consumes: `spectra6_print` primitives from Task 1.
- Produces in `scripts/render_colour_dashboard.py`:
  - `render_risograph_dashboard(data: dict[str, Any]) -> Image.Image`
  - `build(payload_path: Path = DEFAULT_PAYLOAD) -> Image.Image` dispatching `"risograph"` (default), `"bento"`, and `"compact_grid"`.

- [ ] **Step 1: Add Risograph test to `scripts/validate_colour_dashboard.py`**

Update `scripts/validate_colour_dashboard.py` so `main()` also validates `renderer.render_risograph_dashboard(base)` and an empty-payload edge case `renderer.render_risograph_dashboard({})`, asserting `mode == "P"`, `size == (800, 480)`, and `len(rgb) == 6`.

- [ ] **Step 2: Run `python scripts/validate_colour_dashboard.py` to verify it fails**

Run: `python scripts/validate_colour_dashboard.py`
Expected: FAIL with `AttributeError: module 'render_colour_dashboard' has no attribute 'render_risograph_dashboard'`

- [ ] **Step 3: Implement `render_risograph_dashboard` and update plugin contract**

1. In `plugins/trmnl-ha-dashboard/settings.yml` and `fields.schema.json`, set `layout_variant` default to `"risograph"` and `allowed_values` to `["risograph", "bento", "compact_grid"]`. Update `payload.example.json` and `scripts/trmnl_ha_dashboard.py` default `LAYOUT_VARIANT` to `"risograph"`.
2. In `scripts/render_colour_dashboard.py`, implement `render_risograph_dashboard(data: dict[str, Any]) -> Image.Image` per Section 3.1 of the spec, reading `updated_at`, `dashboard_title`, `instance_label`, `weather`, `people`, `home`, `labels`, and `sonos` from `data` with safe fallbacks for empty/missing keys and guaranteeing all 6 `PANEL_PALETTE` colours appear.

- [ ] **Step 4: Run validation scripts to verify they pass**

Run: `python scripts/validate_trmnl_ha_plugin_contract.py` and `python scripts/validate_colour_dashboard.py`
Expected: Both exit 0 with `OK` on all cases.

- [ ] **Step 5: Commit Task 2**

```bash
git add plugins/trmnl-ha-dashboard/ scripts/trmnl_ha_dashboard.py scripts/render_colour_dashboard.py scripts/validate_colour_dashboard.py
git commit -m "feat(ha-dashboard): add Risograph layout variant and make it default"
```

---

### Task 3: UK Bus Departures & Sonos Hi-Fi Sidecar Renderers (`scripts/render_bus_departures.py`, `scripts/render_sonos_sidecar.py`)

**Files:**
- Modify: `scripts/render_bus_departures.py`
- Modify: `scripts/render_sonos_sidecar.py`
- Modify: `scripts/validate_spectra6_suite.py`

**Interfaces:**
- Consumes: `spectra6_print` primitives from Task 1.
- Produces:
  - `scripts/render_bus_departures.py`: `render(data: dict) -> Image.Image`, `index_for_panel(img: Image.Image) -> Image.Image`
  - `scripts/render_sonos_sidecar.py`: `render(payload: dict, out_path: Path, source_path: Path) -> None`

- [ ] **Step 1: Add Bus and Sonos tests to `scripts/validate_spectra6_suite.py`**

Add `test_bus_renderer()` (testing both `plugins/trmnl-bus-departures/payload.example.json` and empty `{"departures": []}`) and `test_sonos_renderer()` (testing playing state with `next_tracks`, long track titles, and empty `{}` payload) to `scripts/validate_spectra6_suite.py`, asserting `800×480`, `mode == "P"`, and colours strictly in `PANEL_PALETTE` (no `(255, 140, 0)` or `(128, 0, 0)`).

- [ ] **Step 2: Run `python scripts/validate_spectra6_suite.py` to verify it fails**

Run: `python scripts/validate_spectra6_suite.py`
Expected: FAIL on Sonos palette check (`PALETTE_COLORS` currently contains `ORANGE` and `(128, 0, 0)`).

- [ ] **Step 3: Implement the UK Transit Bus renderer and Blue Note Hi-Fi Sonos renderer**

1. Update `scripts/render_bus_departures.py` per Section 3.2 of the spec using `spectra6_print` (`BLACK` header with `YELLOW` `BUS` badge, `stop_name`, `request_time`, `sparse` yellow column strip, up to 4 departure cards with `RED`+`YELLOW` checkerboard orange shield for route `75`, countdown sub-labels, and `DUE NOW` / `ON TIME` / `LATE` pills, quantized with `Dither.NONE`).
2. Update `scripts/render_sonos_sidecar.py` per Section 3.3 of the spec using `spectra6_print` (Cobalt `BLUE` left stage with vinyl disc + album sleeve; `dither_crop_for_panel` used strictly inside the `238×238` jacket when base64 album art is present and `show_album_art` is truthy, otherwise Blue Note geometric poster sleeve; active speaker group card below; right stage with non-overlapping `HI-FI NOW PLAYING` / `UPDATED` bar, `Unbounded` title/artist/album, and `UP NEXT IN QUEUE` card).

- [ ] **Step 4: Run `python scripts/validate_spectra6_suite.py` to verify it passes**

Run: `python scripts/validate_spectra6_suite.py`
Expected: `OK bus renderer` and `OK sonos renderer`.

- [ ] **Step 5: Commit Task 3**

```bash
git add scripts/render_bus_departures.py scripts/render_sonos_sidecar.py scripts/validate_spectra6_suite.py
git commit -m "feat(bus,sonos): upgrade bus and sonos sidecars to Spectra 6 print engine"
```

---

### Task 4: Calendar Day View, Jen Morning Mashup & Jen Coming Home Renderers (`scripts/render_calendar_dayview.py`, `scripts/render_morning_mashup.py`, `scripts/render_jen_coming_home.py`)

**Files:**
- Modify: `scripts/render_calendar_dayview.py`
- Modify: `scripts/render_morning_mashup.py`
- Modify: `scripts/render_jen_coming_home.py`
- Modify: `scripts/validate_spectra6_suite.py`

**Interfaces:**
- Consumes: `spectra6_print` primitives from Task 1.
- Produces:
  - `scripts/render_calendar_dayview.py`: `render_day_view(payload: dict) -> Image.Image`, `index_for_panel(img: Image.Image) -> Image.Image`
  - `scripts/render_morning_mashup.py`: `render_mashup(commute_data: dict, quote_data: dict, config: dict | None = None) -> Image.Image`, `remap_to_panel_palette(img: Image.Image) -> Image.Image`
  - `scripts/render_jen_coming_home.py`: `render(data: dict[str, Any]) -> Image.Image`, `quantize(img: Image.Image) -> Image.Image`

- [ ] **Step 1: Add Calendar, Morning Mashup, and Jen Coming Home tests to `scripts/validate_spectra6_suite.py`**

Add `test_calendar_renderer()`, `test_morning_mashup_renderer()`, and `test_jen_coming_home_renderer()` to `scripts/validate_spectra6_suite.py` exercising multi-day events (including `"orange"` calendar sources), empty payloads, long route names, and house themes (`Gryffindor`, `Slytherin`, `Ravenclaw`, `Hufflepuff`), asserting `mode == "P"`, `size == (800, 480)`, and zero non-palette colours.

- [ ] **Step 2: Run `python scripts/validate_spectra6_suite.py` to verify the new tests run**

Run: `python scripts/validate_spectra6_suite.py`
Expected: FAIL on calendar/morning/coming-home assertions until updated.

- [ ] **Step 3: Implement the Calendar Editorial, Morning Mashup Folio, and Jen Coming Home Radar renderers**

1. Update `scripts/render_calendar_dayview.py` per Section 3.4 of the spec: black masthead, 7-day week ribbon (`TODAY` in `YELLOW`, event days in `sparse` yellow halftone with colour-coded event dots), solid/checkerboard-orange left-spine event cards, and black editorial footer, quantized with `Dither.NONE`.
2. Update `scripts/render_morning_mashup.py` per Section 3.5 of the spec: left Cobalt `BLUE` telemetry stage (black route header card, segmented arc dial card, yellow Leave-By + Morning Weather ticket) and right warm parchment Wizarding Folio (house-coloured battlement banner, double-ruled quote card, diamond divider, attribution).
3. Update `scripts/render_jen_coming_home.py` per Section 3.6 of the spec: blue/yellow hero header with split `MIN AWAY` / `ETA HOME` card, `sparse` blue radar stage with 4 waypoint nodes and yellow distance callout tracking the car token, and bottom Home-Prep readiness card.

- [ ] **Step 4: Run full validation suite**

Run:
- `python -m py_compile scripts/spectra6_print.py scripts/trmnl_calendar_multi.py scripts/trmnl_ha_dashboard.py scripts/trmnl-mode-bridge.py scripts/trmnl_sonos_local.py scripts/render_colour_dashboard.py scripts/nango_calendar_fetch.py scripts/render_calendar_dayview.py scripts/render_jen_coming_home.py scripts/fire_calendar_fetch.py scripts/render_bus_departures.py scripts/render_sonos_sidecar.py scripts/render_morning_mashup.py scripts/validate_spectra6_suite.py`
- `python scripts/validate_trmnl_ha_plugin_contract.py`
- `python scripts/validate_colour_dashboard.py`
- `python scripts/validate_spectra6_suite.py`
Expected: All commands exit 0 with `OK`.

- [ ] **Step 5: Commit Task 4**

```bash
git add scripts/render_calendar_dayview.py scripts/render_morning_mashup.py scripts/render_jen_coming_home.py scripts/validate_spectra6_suite.py
git commit -m "feat(calendar,morning,commute): upgrade remaining sidecar renderers to Spectra 6 print engine"
```

---

### Task 5: Live Deployment to `khpi5`, Refresh of All 6 Sidecars, and Hardware Verification on `trmnl-pi`

**Files:**
- Modify: `docs/SOURCE_OF_TRUTH.md`

- [ ] **Step 1: Update `docs/SOURCE_OF_TRUTH.md` with `scripts/spectra6_print.py` and `scripts/fonts/`**

Add `scripts/spectra6_print.py` and `scripts/fonts/` to the Managed Surfaces table in `docs/SOURCE_OF_TRUTH.md`.

- [ ] **Step 2: Deploy fonts, `spectra6_print.py`, and all 6 renderers to `khpi5`**

1. Copy `scripts/fonts/*` to `khpi5:/home/dave/trmnl-display-scripts/fonts/` and `khpi5:/home/dave/fonts/`.
2. Copy `scripts/spectra6_print.py` to `khpi5:/home/dave/trmnl-display-scripts/spectra6_print.py` and `khpi5:/home/dave/spectra6_print.py`.
3. Copy `scripts/render_colour_dashboard.py`, `scripts/trmnl_ha_dashboard.py`, `scripts/render_bus_departures.py`, `scripts/render_sonos_sidecar.py`, `scripts/render_calendar_dayview.py`, `scripts/render_morning_mashup.py`, and `scripts/render_jen_coming_home.py` to `/home/dave/trmnl-display-scripts/` (and `/home/dave/render_colour_dashboard.py` + `/home/dave/trmnl_ha_dashboard.py`).
4. Update `TRMNL_LAYOUT_VARIANT=risograph` in `/home/dave/.env.trmnl-ha-dashboard` on `khpi5`.

- [ ] **Step 3: Run all sidecar refresh scripts on `khpi5` and verify generated images**

Run on `khpi5`:
- `/home/dave/bin/trmnl-refresh-ha-sidecar`
- `/home/dave/bin/trmnl-refresh-calendar-sidecar`
- `/home/dave/bin/trmnl-refresh-morning-mashup --force` (or direct `render_morning_mashup.py` + handoff)
- `/home/dave/bin/trmnl-refresh-jen-coming-home-sidecar --force` (or direct `render_jen_coming_home.py` + handoff)
- `python3 /home/dave/trmnl-display-scripts/render_bus_departures.py && /home/dave/bin/trmnl-update-bus-sidecar-image`
- `python3 /home/dave/trmnl-display-scripts/render_sonos_sidecar.py`
- `/home/dave/bin/trmnl-reconcile-device-screen`

- [ ] **Step 4: Verify physical display on `trmnl-pi` and commit/push**

Check `trmnl-pi` display logs and pull `/tmp/trmnl-display.last.png` to confirm the live Risograph HA dashboard is displayed on the panel, then commit `docs/SOURCE_OF_TRUTH.md` and `git push origin main`.
