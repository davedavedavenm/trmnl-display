#!/usr/bin/env bash
set -euo pipefail

SOURCE="${BASH_SOURCE[0]}"
while [ -h "$SOURCE" ]; do
  DIR="$( cd -P "$( dirname "$SOURCE" )" >/dev/null 2>&1 && pwd )"
  SOURCE="$(readlink "$SOURCE")"
  [[ $SOURCE != /* ]] && SOURCE="$DIR/$SOURCE"
done
SCRIPT_DIR="$( cd -P "$( dirname "$SOURCE" )" >/dev/null 2>&1 && pwd )"
SIDECAR_IMAGE="/home/dave/sidecar_wishlist_deals_next.png"
HANDOFF_SCRIPT="${SCRIPT_DIR}/trmnl_update_deals_sidecar_image.sh"

python3 "${SCRIPT_DIR}/render_wishlist_deals.py" --out "${SIDECAR_IMAGE}"

export TRMNL_DEALS_SIDECAR_IMAGE_PATH="${SIDECAR_IMAGE}"
bash "${HANDOFF_SCRIPT}"

echo "Wishlist deals sidecar refresh complete"
