# Deployment

This repo stores desired deployment state. The live hosts are updated by copying the relevant files from the repo to the target host, then reloading services.

## Prerequisites

- SSH aliases: `khpi5`, `trmnl-pi`, `home-assistant`
- Docker Compose on `khpi5`
- Home Assistant packages enabled
- LaraPaper app key set outside git

Python dependencies for companion scripts are listed in `requirements.txt`.

## LaraPaper on khpi5

The deployment tracks `ghcr.io/usetrmnl/larapaper:latest`. The 04:00 job pulls the app image and tests the local colour and preview patch in a disposable container before updating the live app. If the upstream code no longer matches, the job exits before replacing the running container. Review the changes against the new release and update `deploy/larapaper/patches/colour-sidecar.patch`.

Keep the existing Laravel key and public URL in `/home/dave/larapaper/.env` as `LARAPAPER_APP_KEY` and `LARAPAPER_APP_URL`. Before a manual version change, take a SQLite online backup and save the generated images, Compose files, nginx configuration and previous image digest.

Deploy the updater and its dependencies together. The same updater runs from cron and during manual upgrades.

```bash
ssh khpi5 "mkdir -p /home/dave/larapaper/patches"
scp deploy/larapaper/patches/colour-sidecar.patch deploy/larapaper/patches/40-colour-sidecar.sh khpi5:/home/dave/larapaper/patches/
scp scripts/restore_color_model.py khpi5:/home/dave/restore_color_model.py
scp deploy/khpi5/larapaper-upgrade-and-patch.sh khpi5:/home/dave/bin/
scp deploy/larapaper/docker-compose.yml khpi5:/home/dave/larapaper/docker-compose.yml
scp deploy/larapaper/nginx/fastcgi_params deploy/larapaper/nginx/proxy_map.conf khpi5:/home/dave/larapaper/nginx/
ssh khpi5 "chmod +x /home/dave/bin/larapaper-upgrade-and-patch.sh && /home/dave/bin/larapaper-upgrade-and-patch.sh"
```

The image startup hook applies the patch before nginx, PHP-FPM and the queue worker start. The updater verifies container health, preserves upstream webhook validation, and restores the Spectra 6 device model. The 05:00 cron also runs the model guard after catalogue syncs. Inspect operational results with `journalctl -t larapaper-update` and `journalctl -t trmnl-db-restore`.

On 1 December 2026, version `0.50.0` replaced `0.49.0`. The release adds cross-playlist dragging and an optional cache for polling timeouts. It also preserves polling headers across recipe export and import. [Upstream release notes](https://github.com/usetrmnl/larapaper/releases/tag/0.50.0)

## khpi5 Companion Scripts

Repo files:

- `scripts/trmnl_calendar_multi.py`
- `scripts/trmnl_ha_dashboard.py`
- `scripts/render_colour_dashboard.py`
- `scripts/trmnl_sonos_local.py`
- `scripts/run_trmnl_sonos.sh`
- `scripts/trmnl-mode-bridge.py`
- `scripts/trmnl_set_display_mode.sh`
- `scripts/trmnl_refresh_ha_sidecar.sh`
- `scripts/trmnl_update_ha_sidecar_image.sh`
- `config/packages/trmnl_ha_dashboard.yaml`
- `config/lovelace/trmnl_ha_dashboard_control.yaml`
- `deploy/khpi5/trmnl-ha-dashboard.env.example`

Deploy:

```bash
scp scripts/trmnl_calendar_multi.py khpi5:/home/dave/trmnl-calendar/main.py
scp scripts/trmnl_ha_dashboard.py khpi5:/home/dave/trmnl_ha_dashboard.py
scp scripts/render_colour_dashboard.py khpi5:/home/dave/render_colour_dashboard.py
scp scripts/trmnl_sonos_local.py khpi5:/home/dave/trmnl-sonos-local.py
scp scripts/run_trmnl_sonos.sh khpi5:/home/dave/run_trmnl_sonos.sh
scp scripts/trmnl-mode-bridge.py khpi5:/home/dave/bin/trmnl-mode-bridge.py
scp scripts/trmnl_set_display_mode.sh khpi5:/home/dave/bin/trmnl-set-display-mode
scp scripts/trmnl_refresh_ha_sidecar.sh khpi5:/home/dave/bin/trmnl-refresh-ha-sidecar
scp scripts/trmnl_update_ha_sidecar_image.sh khpi5:/home/dave/bin/trmnl-update-ha-sidecar-image
ssh khpi5 "chmod +x /home/dave/run_trmnl_sonos.sh /home/dave/bin/trmnl-mode-bridge.py /home/dave/bin/trmnl-set-display-mode /home/dave/bin/trmnl-refresh-ha-sidecar /home/dave/bin/trmnl-update-ha-sidecar-image"
ssh khpi5 "sudo systemctl restart trmnl-mode-bridge.service"
scp config/packages/trmnl_ha_dashboard.yaml home-assistant:/config/packages/trmnl_ha_dashboard.yaml
ssh home-assistant "mkdir -p /config/lovelace"
scp config/lovelace/trmnl_ha_dashboard_control.yaml home-assistant:/config/lovelace/trmnl_ha_dashboard_control.yaml
ssh home-assistant "ha core check"
```

Create `/home/dave/.env.trmnl-ha-dashboard` on `khpi5` from `deploy/khpi5/trmnl-ha-dashboard.env.example`, filling in the live Home Assistant token, LaraPaper webhook URL, and entity IDs. The companion script loads that file automatically when run from cron.

For the live installation, `TRMNL_HA_MANAGED_CONFIG=1` lets Home Assistant helpers choose sidecar slots and generic entities. For a shared LaraPaper/TRMNL plugin install, leave that disabled and configure the same slot fields through the plugin UI or environment variables.

## Pi Display Client

Repo files:

- `scripts/trmnl-display-shell.sh`
- `config/trmnl/show_img.json`
- `config/trmnl/config.example.json`
- `deploy/trmnl-pi/environment`
- `deploy/systemd/trmnl-display.service`

Deploy:

```bash
scp scripts/trmnl-display-shell.sh trmnl-pi:/home/dave/bin/trmnl-display-shell.sh
scp config/trmnl/show_img.json trmnl-pi:/home/dave/.config/trmnl/show_img.json
scp deploy/trmnl-pi/environment trmnl-pi:/tmp/trmnl-pi-environment
scp deploy/systemd/trmnl-display.service trmnl-pi:/tmp/trmnl-display.service
ssh trmnl-pi "sudo mv /tmp/trmnl-pi-environment /etc/environment"
ssh trmnl-pi "sudo mv /tmp/trmnl-display.service /etc/systemd/system/trmnl-display.service && sudo systemctl daemon-reload && sudo systemctl restart trmnl-display.service"
```

`config/trmnl/config.example.json` documents the expected shape, but the live file contains the device API key and must not be committed.

## Home Assistant

Repo files:

- `config/packages/trmnl_display_orchestration.yaml`
- `config/packages/trmnl_ha_dashboard.yaml`
- `config/packages/trmnl_jen_morning.yaml`

Deploy:

```bash
scp config/packages/trmnl_display_orchestration.yaml home-assistant:/config/packages/trmnl_display_orchestration.yaml
scp config/packages/trmnl_ha_dashboard.yaml home-assistant:/config/packages/trmnl_ha_dashboard.yaml
scp config/packages/trmnl_jen_morning.yaml home-assistant:/config/packages/trmnl_jen_morning.yaml
ssh home-assistant "ha core check"
ssh home-assistant "ha core restart"
```

The mode bridge bearer token must be stored in Home Assistant `secrets.yaml` as `trmnl_mode_bridge_bearer`.

## Post-Deploy Checks

```bash
ssh khpi5 "/home/dave/bin/trmnl-set-display-mode status"
ssh khpi5 "docker logs --tail 80 larapaper-app-1"
ssh trmnl-pi "journalctl -u trmnl-display.service --no-pager -n 80"
```

Confirm the physical display after the next Pi poll.
