#!/bin/sh
set -eu

cd /var/www/html
patch_file=/etc/trmnl/colour-sidecar.patch
if ! git apply --reverse --check "$patch_file" 2>/dev/null; then
    git apply "$patch_file"
    php artisan view:clear
fi
