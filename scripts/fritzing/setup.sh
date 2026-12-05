#!/bin/bash
# setup.sh <fritzing.AppImage> : extract the AppImage's parts library to ~/.cache/jetcar-fritzing
# (the generator reads core part definitions and SVGs from it).
set -e
APP="${1:-$FRITZING_APPIMAGE}"
[ -f "$APP" ] || { echo "usage: $0 <path to fritzing AppImage>  (or set FRITZING_APPIMAGE)"; exit 1; }
APP="$(realpath "$APP")"
CACHE="${XDG_CACHE_HOME:-$HOME/.cache}/jetcar-fritzing"
mkdir -p "$CACHE" && cd "$CACHE"
"$APP" --appimage-extract 'fritzing-parts/*' > /dev/null 2>&1 || "$APP" --appimage-extract > /dev/null
ls -d "$CACHE/squashfs-root/fritzing-parts/core" > /dev/null && echo "parts library: $CACHE/squashfs-root/fritzing-parts"
