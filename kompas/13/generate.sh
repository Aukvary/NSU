#!/usr/bin/env bash
set -euo pipefail
src=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
scheme=${1:-kompas}
case "$scheme" in kompas|monochrome) ;; *) exit 2 ;; esac
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
mkdir -p "$temp"/{config,cache,data}
dest=${2:-"$src/output"}
mkdir -p "$dest" "$dest/$scheme" "$dest/models" "$dest/verification"
env PYTHONDONTWRITEBYTECODE=1 QT_QPA_PLATFORM="${KOMPAS_QT_PLATFORM:-offscreen}" \
 XDG_CONFIG_HOME="$temp/config" XDG_CACHE_HOME="$temp/cache" XDG_DATA_HOME="$temp/data" \
 TASK13_ROOT="$src" TASK13_OUTPUT="$dest" TASK13_SESSION="$temp" KOMPAS_SCHEME="$scheme" \
 timeout 900 "${FREECAD:-freecad}" -u "$temp/user.cfg" -s "$temp/system.cfg" "$src/generate.FCMacro"
test -f "$temp/complete"
for f in "$dest/$scheme/"*-outlines.svg; do
 rsvg-convert --background-color=white --dpi-x=300 --dpi-y=300 -o "${f%-outlines.svg}.png" "$f"
 rsvg-convert --format=pdf -o "${f%-outlines.svg}.pdf" "$f"
done
pdfunite "$dest/$scheme/13-assembly-1.pdf" "$dest/$scheme/13-assembly-2.pdf" "$temp/13-assembly.pdf"
mv "$temp/13-assembly.pdf" "$dest/$scheme/13-assembly.pdf"
