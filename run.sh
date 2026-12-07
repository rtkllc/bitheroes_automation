#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Use virtual environment Python if available, otherwise system Python
if [[ -f "$SCRIPT_DIR/.venv/bin/python" ]]; then
  PYTHON="$SCRIPT_DIR/.venv/bin/python"
else
  PYTHON="python3"
fi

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
  telegram-bot
EOF
}

if [[ ${1:-} == "" || ${1:-} == "-h" || ${1:-} == "--help" ]]; then
  usage
  exit 0
fi

MODE="$1"

case "$MODE" in
  pvp)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run pvp
    ;;
  quest)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run quest
    ;;
  gvg)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run gvg
    ;;
  gauntlet)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run gauntlet
    ;;
  invasion)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run invasion
    ;;
  trials)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run trials
    ;;
  expedition)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run expedition
    ;;
  world_boss)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run world_boss
    ;;
  raid)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run raid
    ;;
  quest_raid)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run quest_raid
    ;;
  cycle)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run cycle
    ;;
  full_cycle)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run full_cycle
    ;;
  hero_switch)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run hero_switch
    ;;
  hero_switch_cycle)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run hero_switch_cycle
    ;;
  loading_test)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" run loading_test
    ;;
  telegram-bot)
    exec "$PYTHON" "$SCRIPT_DIR/main.py" telegram-bot
    ;;
  trials|boss)
    echo "Mode '$MODE' is not implemented in bh_v4 yet."
    echo "Implemented modes: pvp, quest, gvg, gauntlet, world_boss, raid, cycle, full_cycle, hero_switch, hero_switch_cycle, loading_test, telegram-bot"
    exit 2
    ;;
  *)
    echo "Unknown mode: $MODE" >&2
    usage >&2
    exit 2
    ;;
esac
