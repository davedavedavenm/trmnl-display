#!/usr/bin/env bash
# Build the Pi's colour display writer on Raspberry Pi OS with g++, make, git
# and libgpiod-dev installed. The final binary stays in the build directory.
set -euo pipefail

patch_dir=$(cd "$(dirname "$0")" && pwd)
root=$(mktemp -d "${TMPDIR:-/tmp}/trmnl-show-img.XXXXXX")
cd "$root"

fetch_source() {
    local repo=$1 revision=$2
    git init -q "$repo"
    git -C "$repo" fetch -q --depth=1 "https://github.com/bitbank2/$repo.git" "$revision"
    git -C "$repo" checkout -q --detach "$revision"
}

fetch_source bb_epaper 74e05d89f481079bf210fcf5f248284061364c26
fetch_source PNGdec 24c7bf759430f8a16993d05fe230093b827e480a
fetch_source JPEGDEC ff585f2fd2bdc2c5776a368aaae818071e1b60a5
git -C bb_epaper apply "$patch_dir/spectra-palette.patch"

# Build objects directly. The upstream install targets write into /usr.
make -C PNGdec/linux PNGdec.o adler32.o crc32.o infback.o inffast.o inflate.o inftrees.o zutil.o
make -C JPEGDEC/linux JPEGDEC.o
make -C bb_epaper/rpi bb_epaper.o
cd bb_epaper/rpi/examples/show_img
make cJSON.o cJSON_Utils.o
g++ -ggdb -O2 -Wall -D__LINUX__ -I"$root/bb_epaper/src" -I"$root/PNGdec/src" -I"$root/JPEGDEC/src" -c main.cpp
g++ -o "$root/show_img.bin" main.o cJSON.o cJSON_Utils.o "$root/bb_epaper/rpi/bb_epaper.o" "$root"/PNGdec/linux/*.o "$root/JPEGDEC/linux/JPEGDEC.o" -lgpiod
echo "Built $root/show_img.bin"
