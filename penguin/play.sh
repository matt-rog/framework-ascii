#!/usr/bin/env bash
# loop the ascii penguin at 24fps, orange glyphs come from orange.json
base=$(dirname "$(realpath "$0")")
dir="${1:-$base/ascii}"

declare -A marks
[ -f "$base/orange.json" ] && while read -r fid li co; do
  marks[$fid]+="$li:$co "
done < <(python3 -c '
import json, sys
for fid, ms in json.load(open(sys.argv[1])).items():
    for m in ms: print(fid, m["line"], m["col"])
' "$base/orange.json")

frames=()
for f in "$dir"/*.txt; do
  mapfile -t L < "$f"
  id=$(basename "$f" .txt)
  for m in ${marks[$id]}; do
    li=${m%%:*} co=${m##*:}
    line=${L[li]}
    L[li]="${line:0:co}"$'\033[38;5;208m'"${line:co:1}"$'\033[39m'"${line:co+1}"
  done
  frames+=("$(printf '%s\n' "${L[@]}")")
done
[ ${#frames[@]} -gt 0 ] || { echo "no frames in $dir" >&2; exit 1; }

tput civis
trap 'tput cnorm; printf "\033[0m\n"; exit' INT TERM
clear
next=${EPOCHREALTIME/./}
while :; do
  for fr in "${frames[@]}"; do
    printf '\033[?2026h\033[H%s\033[?2026l' "$fr"
    next=$((next + 41667))
    now=${EPOCHREALTIME/./}
    if (( next > now )); then
      printf -v pause '%d.%06d' $(((next - now) / 1000000)) $(((next - now) % 1000000))
      sleep "$pause"
    else
      next=$now
    fi
  done
done
