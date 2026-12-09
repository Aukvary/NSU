#!/usr/bin/env bash
set -euo pipefail

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
target=${1:-all}
case "$target" in
    all) targets="upper lower bolt nut washer stud" ;;
    complete) targets="upper lower bolt nut washer stud assembly" ;;
    A4|upper) targets=upper ;;
    lower|bolt|nut|washer|stud|assembly) targets="$target" ;;
    *) echo "Использование: $0 [all|complete|upper|lower|bolt|nut|washer|stud|assembly] [каталог результатов] [kompas|monochrome]" >&2
       exit 2 ;;
esac
scheme=${3:-${KOMPAS_SCHEME:-kompas}}
case "$scheme" in
    kompas|monochrome) ;;
    *) echo "Неизвестная цветовая схема: $scheme" >&2; exit 2 ;;
esac
output_dir=${2:-"$source_dir/output/$scheme"}
mkdir -p -- "$output_dir"
output_dir=$(cd -- "$output_dir" && pwd)
session=$(mktemp -d)
trap 'rm -rf -- "$session"' EXIT
mkdir -p "$session"/{config,cache,data,result}

XDG_CONFIG_HOME="$session/config" XDG_CACHE_HOME="$session/cache" \
XDG_DATA_HOME="$session/data" QT_QPA_PLATFORM="${KOMPAS_QT_PLATFORM:-offscreen}" \
KOMPAS_SOURCE="$source_dir" KOMPAS_OUTPUT="$session/result" KOMPAS_TARGETS="$targets" \
KOMPAS_MODELS="${KOMPAS_MODELS:-$output_dir}" KOMPAS_SCHEME="$scheme" \
PYTHONDONTWRITEBYTECODE=1 timeout 90 "${FREECAD:-freecad}" \
    -u "$session/user.cfg" -s "$session/system.cfg" "$source_dir/generate.FCMacro"
test -f "$session/result/.complete"
for svg in "$session/result/"*-outlines.svg; do
    rsvg-convert --background-color=white --dpi-x=300 --dpi-y=300 \
        --output="${svg%-outlines.svg}.png" "$svg"
done
mv -- "$session/result/"*.{FCStd,svg,png} "$output_dir/"
