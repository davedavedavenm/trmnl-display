#!/bin/sh
set -a
. /home/dave/.env.sonos-trmnl
set +a
. /home/dave/sonos-local/bin/activate

# Step 1: Push current playback state to LaraPaper webhook
python3 /home/dave/trmnl-sonos-local.py

# Step 2: Render colour sidecar from the updated payload and upload to LaraPaper
TRMNL_SONOS_SIDECAR_UPDATE_SCRIPT=/home/dave/trmnl-display-scripts/trmnl_update_sonos_sidecar_image.sh \
  python3 /home/dave/trmnl-display-scripts/render_sonos_sidecar.py
