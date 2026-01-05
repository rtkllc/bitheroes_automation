#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

usage() {
  cat <<'EOF'
Usage:
  ./run.sh <mode>

Modes:
  pvp
  quest
  gvg
  gauntlet
  invasion
  trials
  expedition
  world_boss
  raid
  quest_raid
  cycle
  full_cycle
  hero_switch
  hero_switch_cycle
  loading_test
EOF
}

if [[ ${1:-} == "" || ${1:-} == "-h" || ${1:-} == "--help" ]]; then
  usage
  exit 0
fi

MODE="$1"

case "$MODE" in
  pvp)
    exec python3 "$SCRIPT_DIR/main.py" run pvp
    ;;
  quest)
    exec python3 "$SCRIPT_DIR/main.py" run quest
    ;;
  gvg)
    exec python3 "$SCRIPT_DIR/main.py" run gvg
    ;;
  gauntlet)
    exec python3 "$SCRIPT_DIR/main.py" run gauntlet
    ;;
  invasion)
    exec python3 "$SCRIPT_DIR/main.py" run invasion
    ;;
  trials)
    exec python3 "$SCRIPT_DIR/main.py" run trials
    ;;
  expedition)
    exec python3 "$SCRIPT_DIR/main.py" run expedition
    ;;
  world_boss)
    exec python3 "$SCRIPT_DIR/main.py" run world_boss
    ;;
  raid)
    exec python3 "$SCRIPT_DIR/main.py" run raid
    ;;
  quest_raid)
    exec python3 "$SCRIPT_DIR/main.py" run quest_raid
    ;;
  cycle)
    exec python3 "$SCRIPT_DIR/main.py" run cycle
    ;;
  full_cycle)
    exec python3 "$SCRIPT_DIR/main.py" run full_cycle
    ;;
  hero_switch)
    exec python3 "$SCRIPT_DIR/main.py" run hero_switch
    ;;
  hero_switch_cycle)
    exec python3 "$SCRIPT_DIR/main.py" run hero_switch_cycle
    ;;
  loading_test)
    exec python3 "$SCRIPT_DIR/main.py" run loading_test
    ;;
  trials|boss)
    echo "Mode '$MODE' is not implemented in bh_v4 yet."
    echo "Implemented modes: pvp, quest, gvg, gauntlet, world_boss, raid, cycle, full_cycle, hero_switch, hero_switch_cycle, loading_test"
    exit 2
    ;;
  *)
    echo "Unknown mode: $MODE" >&2
    usage >&2
    exit 2
    ;;
esac
