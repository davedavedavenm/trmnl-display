#!/usr/bin/env bash
set -euo pipefail

cd /home/dave/larapaper
patch_file="$PWD/patches/colour-sidecar.patch"
exec 9>"$PWD/.upgrade.lock"
flock 9
test -s "$patch_file"
docker compose pull app
image=$(docker compose config --images app)

# Verify the complete patch against an isolated upstream image before replacing
# the running service. An upstream source change needs review if this fails.
docker run --rm -i --network none --entrypoint git "$image" apply --check - < "$patch_file"
docker compose up -d --wait --wait-timeout 120 --pull never --no-deps app

if ! docker compose exec -T app git apply --reverse --check - < "$patch_file" 2>/dev/null; then
    # A host patch can change while Compose still has the same image and mounts.
    docker compose up -d --force-recreate --wait --wait-timeout 120 --pull never --no-deps app
fi

docker compose exec -T app git apply --reverse --check - < "$patch_file"
sudo -n python3 /home/dave/restore_color_model.py
echo "LaraPaper is healthy and the colour sidecar and preview patches are present."
