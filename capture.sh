#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

GAME_ZONE_JSON="$SCRIPT_DIR/data/game_zones/game_zone.json"

COMMON_REQUIRED=(
  close
  fail_title
  no
  yes
  exit_title
  accept
  town
  play
  fight
)

GAME_MODES_REQUIRED=(
  pvpicon
  gvgicon
  gauntleticon
  bossicon
  raidicon
)

PVP_REQUIRED=(
)

EXPEDITION_REQUIRED=(
  expedition_level_icon
  enter
)

WORLD_BOSS_REQUIRED=(
  summon_medium
  summon_large
  summon_small
  start
  yes
  regroup
)

RAID_REQUIRED=(
  summon
  heroic
  rerun
)

usage() {
  cat <<'EOF'
Usage:
  ./capture.sh                 # interactive menu
  ./capture.sh setup-zone
  ./capture.sh global_lobby
  ./capture.sh common
  ./capture.sh game_modes
  ./capture.sh expedition
  ./capture.sh world_boss
  ./capture.sh raid
  ./capture.sh missing
  ./capture.sh element <category> <name> [threshold]

Groups:
  global_lobby
  common
  game_modes
  expedition
  world_boss
  raid

Notes:
  - 'missing' checks the currently-defined required lists for all groups shown above.
EOF
}

capture_one() {
  local category="$1"
  local name="$2"
  local threshold="${3:-}"

  if [[ ! -f "$GAME_ZONE_JSON" ]]; then
    echo "Game zone not configured." >&2
    echo "Run first: ./capture.sh setup-zone" >&2
    echo "Expected: $GAME_ZONE_JSON" >&2
    exit 2
  fi

  if [[ -n "$threshold" ]]; then
    python3 "$SCRIPT_DIR/main.py" capture-element "$category" "$name" --threshold "$threshold"
  else
    python3 "$SCRIPT_DIR/main.py" capture-element "$category" "$name"
  fi
}

replicate_element() {
  local src_category="$1"
  local dst_category="$2"
  local name="$3"

  local src_png="$SCRIPT_DIR/data/$src_category/$name.png"
  local src_json="$SCRIPT_DIR/data/$src_category/elements.json"
  local dst_dir="$SCRIPT_DIR/data/$dst_category"
  local dst_png="$dst_dir/$name.png"
  local dst_json="$dst_dir/elements.json"

  if [[ ! -f "$src_png" || ! -f "$src_json" ]]; then
    echo "Cannot replicate missing source: $src_category/$name" >&2
    echo "Capture it first: ./capture.sh element $src_category $name" >&2
    return 1
  fi

  mkdir -p "$dst_dir"

  cp -f "$src_png" "$dst_png"

  python3 - "$src_json" "$dst_json" "$name" <<'PY'
import json
import os
import sys

src_path = sys.argv[1]
dst_path = sys.argv[2]
name = sys.argv[3]

with open(src_path, 'r') as f:
    src = json.load(f)

src_el = src.get('elements', {}).get(name)
if not isinstance(src_el, dict):
    sys.exit(1)

dst = {'elements': {}}
if os.path.exists(dst_path):
    try:
        with open(dst_path, 'r') as f:
            dst = json.load(f)
    except Exception:
        dst = {'elements': {}}

dst.setdefault('elements', {})
dst['elements'][name] = src_el

with open(dst_path, 'w') as f:
    json.dump(dst, f, indent=2)
PY
}

is_captured() {
  local category="$1"
  local name="$2"

  local png_path="$SCRIPT_DIR/data/$category/$name.png"
  local json_path="$SCRIPT_DIR/data/$category/elements.json"

  if [[ ! -f "$png_path" || ! -f "$json_path" ]]; then
    return 1
  fi

  python3 - "$json_path" "$name" <<'PY'
import json
import sys

path = sys.argv[1]
name = sys.argv[2]

try:
    with open(path, 'r') as f:
        data = json.load(f)
except Exception:
    sys.exit(1)

els = data.get('elements', {})
if name in els and isinstance(els[name], dict) and 'roi' in els[name]:
    sys.exit(0)

sys.exit(1)
PY
}

capture_group() {
  local group="$1"

  case "$group" in
    global_lobby)
      capture_group common
      capture_group game_modes
      ;;
    common)
      for name in "${COMMON_REQUIRED[@]}"; do
        capture_one common "$name"
      done
      ;;
    game_modes)
      for name in "${GAME_MODES_REQUIRED[@]}"; do
        capture_one game_modes "$name"
      done
      ;;
    expedition)
      for name in "${EXPEDITION_REQUIRED[@]}"; do
        capture_one expedition "$name"
      done
      ;;
    world_boss)
      for name in "${WORLD_BOSS_REQUIRED[@]}"; do
        capture_one world_boss "$name"
      done
      ;;
    raid)
      for name in "${RAID_REQUIRED[@]}"; do
        capture_one raid "$name"
      done
      ;;
    *)
      echo "Unknown group: $group" >&2
      usage >&2
      exit 2
      ;;
  esac
}

capture_missing() {
  local missing_any=0

  for name in "${COMMON_REQUIRED[@]}"; do
    if ! is_captured common "$name"; then
      echo "Missing: common/$name"
      capture_one common "$name"
      missing_any=1
    fi
  done

  for name in "${GAME_MODES_REQUIRED[@]}"; do
    if ! is_captured game_modes "$name"; then
      echo "Missing: game_modes/$name"
      capture_one game_modes "$name"
      missing_any=1
    fi
  done

  for name in "${EXPEDITION_REQUIRED[@]}"; do
    if ! is_captured expedition "$name"; then
      echo "Missing: expedition/$name"
      capture_one expedition "$name"
      missing_any=1
    fi
  done

  for name in "${WORLD_BOSS_REQUIRED[@]}"; do
    if ! is_captured world_boss "$name"; then
      echo "Missing: world_boss/$name"
      capture_one world_boss "$name"
      missing_any=1
    fi
  done

  for name in "${RAID_REQUIRED[@]}"; do
    if ! is_captured raid "$name"; then
      echo "Missing: raid/$name"
      capture_one raid "$name"
      missing_any=1
    fi
  done

  if [[ $missing_any -eq 0 ]]; then
    echo "No missing assets detected for: common, game_modes, expedition, world_boss, raid"
  fi
}

menu() {
  echo ""
  echo "bh_v4 Capture Menu"
  echo "------------------"
  select choice in \
    "Setup game zone" \
    "Capture global lobby (common + game_modes)" \
    "Capture common required" \
    "Capture weekly icons (game_modes)" \
    "Capture Expedition required" \
    "Capture World Boss required" \
    "Capture Raid required" \
    "Capture missing (all defined groups)" \
    "Manual capture-element" \
    "Quit"; do

    case "$REPLY" in
      1)
        python3 "$SCRIPT_DIR/main.py" setup-game-zone
        ;;
      2)
        capture_group global_lobby
        ;;
      3)
        capture_group common
        ;;
      4)
        capture_group game_modes
        ;;
      5)
        capture_group expedition
        ;;
      6)
        capture_group world_boss
        ;;
      7)
        capture_group raid
        ;;
      8)
        capture_missing
        ;;
      9)
        read -r -p "Category (common/game_modes/pvp/...): " cat
        read -r -p "Name: " name
        read -r -p "Threshold (blank for default): " thr
        capture_one "$cat" "$name" "$thr"
        ;;
      10)
        break
        ;;
      *)
        echo "Invalid selection"
        ;;
    esac

    echo ""
    echo "---"
  done
}

if [[ ${1:-} == "" ]]; then
  menu
  exit 0
fi

case "${1:-}" in
  -h|--help)
    usage
    exit 0
    ;;
  setup-zone)
    exec python3 "$SCRIPT_DIR/main.py" setup-game-zone
    ;;
  missing)
    capture_missing
    ;;
  global_lobby|common|game_modes|expedition|world_boss|raid)
    capture_group "$1"
    ;;
  element)
    if [[ ${2:-} == "" || ${3:-} == "" ]]; then
      echo "Missing arguments for 'element'" >&2
      usage >&2
      exit 2
    fi
    capture_one "$2" "$3" "${4:-}"
    ;;
  *)
    echo "Unknown command: ${1:-}" >&2
    usage >&2
    exit 2
    ;;
esac
