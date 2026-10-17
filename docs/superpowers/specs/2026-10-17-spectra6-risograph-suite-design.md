# Spectra 6 Risograph & Editorial Sidecar Suite — Design Spec

Date: 2026-10-17
Status: Draft for Review
Target Hardware: Raspberry Pi Zero 2 W (`trmnl-pi`) driving Pimoroni Inky Impression 7.3 (`EP73_SPECTRA_800x480`) via LaraPaper BYOS on `khpi5`

---

## 1. Problem & Goal

The live `trmnl-pi` panel is an 800×480 6-pigment ACeP Spectra 6 display (`BLACK`, `WHITE`, `GREEN`, `BLUE`, `RED`, `YELLOW`). Several sidecar renderers (`render_colour_dashboard.py`, `render_bus_departures.py`, `render_sonos_sidecar.py`, and grey text elements in `render_calendar_dayview.py`) suffered from degraded visual quality on hardware due to three legacy workarounds:

1. **Whole-Canvas Floyd-Steinberg Rainbow Confetti:** Off-white backgrounds `(250, 248, 239)`, light-grey cards `(245, 245, 245)`, and pastel RGB fills quantized with `Image.Dither.FLOYDSTEINBERG` across a 6-colour palette with no grey pigment diffused residual RGB error across Red, Green, Blue, and Yellow pixels, peppering flat surfaces with rainbow speckles.
2. **Anti-Aliased Font Fringing:** Standard Pillow grayscale anti-aliasing around text edges quantized into coloured/speckled halos or broke small grey sub-labels (`SATURDAY 17 OCT`, `2 EVENTS THIS WEEK`) into unreadable dots.
3. **`ORANGE` Mapped to Solid `RED` in `show_img.bin` (`u8Colors_spectra`):** In `bb_epaper`'s `u8Colors_spectra` lookup table on `trmnl-pi`, palette index 6 (`ORANGE = (255, 140, 0)`) maps to hardware code `0x03` (`RED`). True orange on Spectra 6 requires an alternating `RED` + `YELLOW` pixel pattern rather than a 7th palette index.

### Goal
Upgrade all 6 custom sidecar screens to use a shared, deterministic **Spectra 6 Print Engine** (`scripts/spectra6_print.py`) with:
- **Zero Floyd-Steinberg dithering on UI chrome:** All backgrounds, cards, borders, drop shadows, icons, and typography use exact native pigments (`BLACK`, `WHITE`, `GREEN`, `BLUE`, `RED`, `YELLOW`) or deterministic ordered 2×2 Bayer halftone dot patterns (`sparse` 25%, `checker` 50%).
- **1-Bit Thresholded Typography (`Unbounded` + `Space Mono`):** Self-hosted `Unbounded-Variable.woff2` and `SpaceMono-Bold.ttf` / `SpaceMono-Regular.ttf` in `scripts/fonts/` rendered through a high-contrast alpha-threshold mask (`crisp_text`) so glyph curves are smooth with zero grey fringe.
- **Distinct Domain-Appropriate Design Per Screen:** Each of the 6 dashboards gets its approved custom visual design while preserving 100% plugin portability (`settings.yml`, `merge_variables`, and LaraPaper DB configuration).

---

## 2. Shared Component: `scripts/spectra6_print.py` & `scripts/fonts/`

A small reusable helper module in `scripts/spectra6_print.py` imported by all 6 renderers:

- **Canonical Palette (`PANEL_PALETTE`):**
  `[(0, 0, 0), (255, 255, 255), (0, 255, 0), (0, 0, 255), (255, 0, 0), (255, 255, 0)]`
- **Typography Loaders (`ufont(size, weight)`, `mfont(size, bold)`):**
  Loads `scripts/fonts/Unbounded-Variable.woff2` (with variable weight selection: `Medium`, `Bold`, `ExtraBold`, `Black`), `scripts/fonts/SpaceMono-Bold.ttf`, and `scripts/fonts/SpaceMono-Regular.ttf` (with fallback to `Outfit` / `DejaVuSans` if missing).
- **Crisp Text Renderer (`crisp_text(img, xy, text, font, fill, threshold=110)`):**
  Renders text to an `L`-mode alpha buffer and thresholds at `alpha >= threshold` into a `1`-mode mask before pasting `fill`, eliminating grayscale anti-aliasing fringes.
- **Ordered Halftone & Risograph Primitives (`fill_halftone_box`, `riso_card`, `pill`, `save_panel_png`):**
  - `riso_card`: Draws rounded rectangles with a `3px` solid `BLACK` border, optional hard offset `BLACK` "misprint" drop shadow (`3–5px`), and optional interior ordered halftone fill (`sparse` 1-in-4 or `checker` 1-in-2).
  - `pill`: Draws auto-sized rounded status badges with `2px` outlines and thresholded `Unbounded Bold` labels.
  - `save_panel_png`: Quantizes the final canvas to `mode="P"` using `Image.Dither.NONE` (since all UI pixels are already exact palette members).

---

## 3. Per-Screen Designs & Portability Contracts

### 3.1 Home Assistant Dashboard (`scripts/render_colour_dashboard.py`) — *Fire M4 Risograph Edition*
- **Plugin Contract (`plugins/trmnl-ha-dashboard/`):**
  - Adds `"risograph"` to `layout_variant` allowed values in `settings.yml` and `fields.schema.json` (`["risograph", "bento", "compact_grid"]`) and sets `"risograph"` as the default in `settings.yml`, `fields.schema.json`, `scripts/trmnl_ha_dashboard.py`, `scripts/render_colour_dashboard.py`, and `/home/dave/.env.trmnl-ha-dashboard` on `khpi5`.
  - Retains `render_bento_dashboard()` and `render_dashboard()` (`compact_grid`) so existing `validate_colour_dashboard.py` slot/card-type tests continue to pass alongside `risograph` validation.
- **Visual Layout (`render_risograph_dashboard(data)`):**
  - **Background:** White paper with subtle 4px ordered yellow Riso registration grain.
  - **Top Banner (`y=12..76`):**
    - Yellow clock/updated card (`updated_at` time in `36px Unbounded Black` + date in `Space Mono Bold`).
    - Red instance/title badge (`instance_label` / `dashboard_title` in `Unbounded Black` + `RISO EDITION` sub-label).
    - White weather banner with yellow icon box, temperature + condition in `Unbounded Black`, and `OUTSIDE · WIND · HUMIDITY` in `Space Mono Bold`.
  - **Left Column (`x=14..290`):**
    - Up to 2 Person cards (`people` array from payload) with initial avatar circle (`sparse` green/red halftone), name in `Unbounded Bold`, and `HOME`/`AWAY` pill (`GREEN` when home, `RED` when away).
    - Front Door Lock card (`home.door_locked` + `labels.door` / `labels.door_detail`): `sparse` green halftone when locked (`sparse` red when unlocked), vector padlock box, `LOCKED`/`UNLOCKED` in `Unbounded Black`.
    - Dual Status Strip: Blinds card (`home.blinds_open`, `home.blind_position`, `labels.blinds`) in `sparse` yellow halftone + Washer card (`home.washer_running`, `labels.washer`) in white/green.
  - **Right Top (`x=304..782, y=90..268`) — Indoor & Heating Card:**
    - Header `INDOOR & HEATING` with `SCHEDULE ACTIVE` yellow pill + two large sub-cards: `CURRENT TEMP` (`home.thermostat_temp` in `48px Unbounded Black` on `sparse` yellow halftone) and `INDOOR HUMIDITY` (`weather.humidity` in `48px Unbounded Black` on `sparse` blue halftone).
  - **Right Bottom (`x=304..782, y=282..462`) — Riso Blue Music / Sonos Poster Card:**
    - Solid `BLUE` card with `3px BLACK` border and `4px` hard shadow.
    - Displays active playing Sonos room, track title, artist, and album art (dithered to `PANEL_PALETTE` inside the `94×118` left art frame when available, or Riso yellow/red musical note poster tile when idle), plus room pills from `sonos` payload array.

### 3.2 UK Bus Departures (`scripts/render_bus_departures.py`) — *UK Transit Split-Flap Station Board*
- **Data Contract:** Reads live TransportAPI payload from LaraPaper SQLite (`BUS_PLUGIN_ID = 11`) or `plugins/trmnl-bus-departures/payload.example.json` (`stop_name`, `departures` list, `request_time`).
- **Visual Layout:**
  - **Header (`y=0..72`):** Solid `BLACK` bar with `4px YELLOW` bottom rule, yellow `BUS` badge, dynamic `stop_name.upper()` in `24px Unbounded Black`, `LIVE DEPARTURES` subtitle, and white clock box showing `request_time`.
  - **Column Header Bar (`y=72..100`):** `sparse` yellow halftone with `LINE`, `DESTINATION & VIA`, `EXPECTED`, `STATUS` in `Space Mono Bold`.
  - **Departure Rows (up to 4 rows, `y=110..440`):**
    - White rounded cards with `3px BLACK` border and `3px` hard shadow.
    - Route shield (`75` = `RED`+`YELLOW` checkerboard orange, `25`/`77` = `YELLOW`, `74` = `GREEN`, `70` = `BLUE`, `76` = `RED`).
    - Destination in `21px Unbounded Bold` + countdown/aimed-time subtitle in `Space Mono Bold`.
    - Expected time in `24px Unbounded Black` + status pill (`DUE NOW` in `YELLOW` when `<= 2 min`, `ON TIME` in `GREEN`, `LATE +Xm` in `RED`).
  - **Footer (`y=448..480`):** Solid `BLACK` bar with `SHOWING NEXT X OF Y DEPARTURES`.

### 3.3 Sonos Now Playing (`scripts/render_sonos_sidecar.py`) — *Blue Note / Hi-Fi Vinyl Sleeve*
- **Data Contract:** Reads `merge_variables` + `plugins.configuration` from LaraPaper DB (`Sonos Local`) or `--payload` JSON (`title`, `artist`, `album`, `state`, `room_name`, `source`, `updated_at`, `group_rooms`, `same_content_rooms`, `next_tracks`, `show_album`, `show_album_art`, `show_next_tracks`, `album_art_mode`).
- **Visual Layout:**
  - **Left Stage (`x=0..350`, Cobalt `BLUE` background):**
    - Top `SONOS` red badge + state pill (`PLAYING` in `GREEN`, `PAUSED` in `YELLOW`, `IDLE`/`STOPPED` in `RED`).
    - Vinyl record disc peeking out to the right of the `244×244` album sleeve frame (`3px BLACK` border + `6px` hard shadow). When `show_album_art` is enabled and art data URI is present, the album cover is quantized to `PANEL_PALETTE` (with Floyd-Steinberg dithering isolated strictly inside the `238×238` jacket square); otherwise renders the geometric Blue Note yellow/red/black poster sleeve.
    - Bottom-left Active Speaker Group card (`WHITE` with `3px` border) showing `room_name` in `Unbounded Black` plus pills for grouped rooms and `source`.
  - **Right Stage (`x=352..800`, Pure `WHITE` studio readout):**
    - Top bar (`sparse` yellow halftone) with `HI-FI NOW PLAYING` on left and non-overlapping `UPDATED <updated_at>` on right.
    - Track `title` (up to 2 lines in `Unbounded Black`), `artist` in `RED Unbounded Bold`, and (when `show_album` is true) a framed `ALBUM` banner with `sparse` blue halftone tag.
    - Bottom **Up Next in Queue** card (when `show_next_tracks` is true; falls back to playback telemetry card if queue is empty) with black header bar and numbered track badges (`01`, `02`, `03`).

### 3.4 Calendar Day View (`scripts/render_calendar_dayview.py`) — *Editorial Broadsheet + 7-Day Week Ribbon*
- **Data Contract:** Reads `--payload` (`nango_calendar_payload.json`) and LaraPaper `Calendar Day View` plugin configuration (`theme`, `layout`, calendar labels/colours).
- **Visual Layout:**
  - **Top Masthead (`y=0..56`):** Solid `BLACK` bar with current day/date in `22px Unbounded Black` (`WHITE`) and total upcoming events pill in `YELLOW`.
  - **7-Day Week Ribbon (`y=66..136`):** 7 day cells starting from `today`. Today's cell uses solid `YELLOW` fill, `3px` border, `3px` hard shadow, and `TODAY` tag in `RED`. Future days with events get `sparse` yellow halftone fill and up to 3 colour-coded event dots (`GREEN`, `RED`, `BLUE`, `YELLOW`) in the top-right corner of the cell.
  - **Event Cards (`y=150..438`):** Up to 3 upcoming event cards (auto-scaling height for 1, 2, or 3 cards) with `3px BLACK` border, `4px` hard shadow, solid colour left spine matching the calendar source colour (using `RED`+`YELLOW` checkerboard for `orange` sources), yellow date pill, bold time range, source badge pill on right, `Unbounded Black` summary, and `Space Mono Bold` location/description.
  - **Bottom Editorial Footer (`y=446..480`):** Solid `BLACK` bar showing active calendar summary and weekend status (`SATURDAY & SUNDAY FREE` in `GREEN` or weekend event count in `YELLOW`).

### 3.5 Jen Morning Mashup (`scripts/render_morning_mashup.py`) — *Cockpit Telemetry + Wizarding Folio*
- **Data Contract:** Reads `Jen Morning` plugin payload/config (`eta_minutes`, `route_summary`, `leave_by`, `traffic_status`, `distance_km`, `weather_temp`, `weather_condition`) + `quotes.json` (`quote`, `author`, `book`, `house`).
- **Visual Layout:**
  - **Left Half (`x=0..400`, Cobalt `BLUE` stage):**
    - Black route header card (`COMMUTE` yellow pill + clean route title + distance/via in `Space Mono Bold`).
    - White gauge card (`3px` border + `4px` hard shadow) with segmented `GREEN`/`YELLOW`/`BLACK` arc dial, `60px Unbounded Black` ETA minutes, and traffic status pill.
    - Yellow Leave-By & Morning Weather split ticket at bottom (`LEAVE BY <leave_by>` on left, weather summary on right).
  - **Right Half (`x=402..800`, Warm parchment `sparse` yellow halftone stage):**
    - House-coloured top banner (`RED`/`YELLOW` for Gryffindor, `GREEN`/`WHITE` for Slytherin, `BLUE`/`YELLOW` for Ravenclaw, `YELLOW`/`BLACK` for Hufflepuff) with house pill and `DAILY WIZARDING FOLIO` subtitle.
    - Double-ruled white folio card with vector quote blocks, auto-wrapped `Unbounded Bold` quote text, diamond divider rule, and author/book attribution in `Unbounded Black` + `Space Mono Bold`.

### 3.6 Jen Coming Home (`scripts/render_jen_coming_home.py`) — *Live Tube-Map / Flight-Tracker Stage*
- **Data Contract:** Reads `Jen Coming Home` webhook payload (`headline`, `eta_minutes`, `route_label`, `distance_km`, `commute_state`, `heading_home`, `home_prep_status`, `prep_note`, `map_url`, `updated_at`).
- **Visual Layout:**
  - **Top Hero Banner (`y=0..95`, Solid `BLUE` with `YELLOW` bottom rule):** `LIVE TRACKER` green pill, `headline` (`JEN IS HEADING HOME`) in `28px Unbounded Black`, and split countdown card (`<eta_minutes> MIN AWAY NOW` in `RED` + `ETA HOME <arrival_time>` in `WHITE`).
  - **Center Route Stage (`y=110..336`):** White card (`3px` border + `4px` shadow) with `sparse` blue radar-grid top section, progress bar (`GREEN` completed portion up to current progress fraction), 4 waypoint nodes (`WORK`, intermediate route markers derived from `route_label`, `HOME`), yellow callout bubble (`<distance_km> KM LEFT`) tracking the car token, and route/timestamp telemetry strip below.
  - **Bottom Home-Prep Card (`y=352..464`):** Split card with `HOME PREP` status (`ALL SET` / `PREP NEEDED` on `sparse` green or yellow halftone) on the left and 3 readiness tiles derived from `home_prep_status` / `prep_note` on the right.

---

## 4. Validation & Deployment Plan

1. **Local Automated Checks:**
   - `python -m py_compile` across all modified scripts and `scripts/spectra6_print.py`.
   - `python scripts/validate_trmnl_ha_plugin_contract.py`
   - `python scripts/validate_colour_dashboard.py`
   - Render all 6 screens locally and verify every output PNG is `800×480`, `mode == "P"`, and uses only `PANEL_PALETTE` RGB values.
2. **Live Deployment to `khpi5`:**
   - Copy `scripts/fonts/*` to `/home/dave/trmnl-display-scripts/fonts/` and `/home/dave/fonts/`.
   - Deploy `scripts/spectra6_print.py` and all 6 updated renderer scripts to `/home/dave/trmnl-display-scripts/` (and `/home/dave/render_colour_dashboard.py` + `/home/dave/trmnl_ha_dashboard.py`).
   - Update `/home/dave/.env.trmnl-ha-dashboard` on `khpi5` to `TRMNL_LAYOUT_VARIANT=risograph`.
   - Run all sidecar refresh scripts on `khpi5` and verify the generated PNGs in LaraPaper storage.
3. **Hardware Verification on `trmnl-pi`:**
   - Trigger display refresh on `trmnl-pi`, pull `/tmp/trmnl-display.last.png` back from `trmnl-pi`, and verify `journalctl -u trmnl-display.service` shows `800 x 480, 8-bpp` → `Preparing image for EPD as 4-bpp` → `Refresh complete`.
