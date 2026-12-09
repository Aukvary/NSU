#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
scheme=${1:-${KOMPAS_SCHEME:-kompas}}
case "$scheme" in
    kompas|monochrome) ;;
    *) echo "Неизвестная цветовая схема: $scheme" >&2; exit 2 ;;
esac
output_dir=${2:-"$source_dir/output/$scheme"}
case "${KOMPAS_TASK11_TARGET:-complete}" in
    complete|assembly|specification|plates) ;;
    *) echo "Неизвестная цель задания 11: $KOMPAS_TASK11_TARGET" >&2; exit 2 ;;
esac
session=$(mktemp -d)
trap 'rm -rf -- "$session"' EXIT
mkdir -p "$session"/{config,cache,data,result}

XDG_CONFIG_HOME="$session/config" XDG_CACHE_HOME="$session/cache" \
XDG_DATA_HOME="$session/data" QT_QPA_PLATFORM="${KOMPAS_QT_PLATFORM:-offscreen}" \
KOMPAS_SOURCE="$source_dir" KOMPAS_OUTPUT="$session/result" KOMPAS_SCHEME="$scheme" \
PYTHONDONTWRITEBYTECODE=1 timeout 360 "${FREECAD:-freecad}" \
    -u "$session/user.cfg" -s "$session/system.cfg" "$source_dir/generate.FCMacro"
test -f "$session/result/.complete"
for svg in "$session/result/"*-outlines.svg; do
    rsvg-convert --background-color=white --dpi-x=300 --dpi-y=300 \
        --output="${svg%-outlines.svg}.png" "$svg"
done
mkdir -p -- "$output_dir"
mv -- "$session/result/"*.{FCStd,svg,png} "$output_dir/"
