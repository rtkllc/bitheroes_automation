#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Use virtual environment Python if available, otherwise system Python
if [[ -f "$SCRIPT_DIR/.venv/bin/python" ]]; then
  PYTHON="$SCRIPT_DIR/.venv/bin/python"
else
  PYTHON="python3"
fi

GAME_ZONE_JSON="$SCRIPT_DIR/data/game_zones/game_zone.json"

COMMON_REQUIRED=(
  play
  fight
  accept
  town
  fail_title
  exit_title
  close
)

GAME_MODES_REQUIRED=(
  pvpicon
  gvgicon
  gauntleticon
  trialsicon
  bossicon
  raidicon
  invasionicon
  expeditionicon
)

PVP_REQUIRED=(
)

WORLD_BOSS_REQUIRED=(
  summon_medium
  summon_large
  summon_small
  start
  confirm_title
  regroup
)

RAID_REQUIRED=(
  summon
  heroic
  rerun
)

TRIALS_REQUIRED=(
  play
)

EXPEDITION_REQUIRED=(
  zone
  enter
)

HERO_SWITCH_REQUIRED=(
  hero_0_title
  hero_0_name
  hero_1_title
  hero_1_name
  hero_2_title
  hero_2_name
  hero_menu
  your_heroes_title
  scroll_knob
  confirm
  loading
  getting_server_data
  reconnect
)

usage() {
  cat <<'EOF'
Usage:
  ./capture.sh                 # interactive menu
  ./capture.sh setup-zone      # configure game zone
  ./capture.sh global_lobby    # capture global elements (not needed)
  ./capture.sh common
  ./capture.sh game_modes
  ./capture.sh world_boss
  ./capture.sh raid
  ./capture.sh trials
  ./capture.sh expedition
  ./capture.sh hero_switch
  ./capture.sh missing
  ./capture.sh element <category> <name> [threshold]

Groups:
  global_lobby
  common
  game_modes
  world_boss
  raid
  trials
  expedition
  hero_switch

Notes:
  - 'missing' checks the currently-defined required lists for all groups shown above.
EOF
}

capture_prompt() {
  local category="$1"
  local name="$2"
  local threshold="${3:-}"

  while true; do
    echo ""
    read -r -p "Capture ${category}/${name}? [ENTER=capture, s=skip, q=quit] " ans
    case "${ans}" in
      "")
        capture_one "$category" "$name" "$threshold"
        return $?
        ;;
      s|S)
        echo "Skipped: ${category}/${name}"
        return 0
        ;;
      q|Q)
        echo "Quit."
        exit 0
        ;;
      *)
        echo "Invalid choice: '${ans}'"
        ;;
    esac
  done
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
    "$PYTHON" "$SCRIPT_DIR/main.py" capture-element "$category" "$name" --threshold "$threshold"
  else
    "$PYTHON" "$SCRIPT_DIR/main.py" capture-element "$category" "$name"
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

  "$PYTHON" - "$src_json" "$dst_json" "$name" <<'PY'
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

  "$PYTHON" - "$json_path" "$name" <<'PY'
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
        capture_prompt common "$name"
      done
      ;;
    game_modes)
      for name in "${GAME_MODES_REQUIRED[@]}"; do
        capture_prompt game_modes "$name"
      done
      ;;
    world_boss)
      for name in "${WORLD_BOSS_REQUIRED[@]}"; do
        capture_prompt world_boss "$name"
      done
      ;;
    raid)
      for name in "${RAID_REQUIRED[@]}"; do
        capture_prompt raid "$name"
      done
      ;;
    trials)
      for name in "${TRIALS_REQUIRED[@]}"; do
        capture_prompt trials "$name"
      done
      ;;
    expedition)
      for name in "${EXPEDITION_REQUIRED[@]}"; do
        capture_prompt expedition "$name"
      done
      ;;
    hero_switch)
      for name in "${HERO_SWITCH_REQUIRED[@]}"; do
        capture_prompt hero_switch "$name"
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
      capture_prompt common "$name"
      missing_any=1
    fi
  done

  for name in "${GAME_MODES_REQUIRED[@]}"; do
    if ! is_captured game_modes "$name"; then
      echo "Missing: game_modes/$name"
      capture_prompt game_modes "$name"
      missing_any=1
    fi
  done

  for name in "${WORLD_BOSS_REQUIRED[@]}"; do
    if ! is_captured world_boss "$name"; then
      echo "Missing: world_boss/$name"
      capture_prompt world_boss "$name"
      missing_any=1
    fi
  done

  for name in "${RAID_REQUIRED[@]}"; do
    if ! is_captured raid "$name"; then
      echo "Missing: raid/$name"
      capture_prompt raid "$name"
      missing_any=1
    fi
  done

  for name in "${TRIALS_REQUIRED[@]}"; do
    if ! is_captured trials "$name"; then
      echo "Missing: trials/$name"
      capture_prompt trials "$name"
      missing_any=1
    fi
  done

  for name in "${EXPEDITION_REQUIRED[@]}"; do
    if ! is_captured expedition "$name"; then
      echo "Missing: expedition/$name"
      capture_prompt expedition "$name"
      missing_any=1
    fi
  done

  for name in "${HERO_SWITCH_REQUIRED[@]}"; do
    if ! is_captured hero_switch "$name"; then
      echo "Missing: hero_switch/$name"
      capture_prompt hero_switch "$name"
      missing_any=1
    fi
  done

  if [[ $missing_any -eq 0 ]]; then
    echo "No missing assets detected for: common, game_modes, world_boss, raid, trials, expedition, hero_switch"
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
    "Capture World Boss required" \
    "Capture Raid required" \
    "Capture Trials required" \
    "Capture Expedition required" \
    "Capture Hero Switch required" \
    "Capture missing (all defined groups)" \
    "Manual capture-element" \
    "Quit"; do

    case "$REPLY" in
      1)
        "$PYTHON" "$SCRIPT_DIR/main.py" setup-game-zone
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
        capture_group world_boss
        ;;
      6)
        capture_group raid
        ;;
      7)
        capture_group trials
        ;;
      8)
        capture_group expedition
        ;;
      9)
        capture_group hero_switch
        ;;
      10)
        capture_missing
        ;;
      11)
        read -r -p "Category (common/game_modes/pvp/...): " cat
        read -r -p "Name: " name
        read -r -p "Threshold (blank for default): " thr
        capture_one "$cat" "$name" "$thr"
        ;;
      12)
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
    exec "$PYTHON" "$SCRIPT_DIR/main.py" setup-game-zone
    ;;
  missing)
    capture_missing
    ;;
  global_lobby|common|game_modes|world_boss|raid|trials|expedition|hero_switch)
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
