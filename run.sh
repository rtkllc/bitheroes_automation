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
  world_boss
  raid
  quest_raid
  cycle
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
  trials|boss)
    echo "Mode '$MODE' is not implemented in bh_v4 yet."
    echo "Implemented modes: pvp, quest, gvg, gauntlet, world_boss, raid, cycle"
    exit 2
    ;;
  *)
    echo "Unknown mode: $MODE" >&2
    usage >&2
    exit 2
    ;;
esac
