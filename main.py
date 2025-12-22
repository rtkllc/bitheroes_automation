import argparse

import config
from core.logging import setup_logging
from tools.setup_game_zone import setup_game_zone
from tools.capture_element import capture_element
from automation.pvp import PVPMode
from automation.quest import QuestMode
from automation.gvg import GVGMode
from automation.gauntlet import GauntletMode
from automation.world_boss import WorldBossMode
from automation.raid import RaidMode
from automation.quest_raid import QuestRaidMode
from automation.cycle import CycleMode
from core.context import AutomationContext


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bit Heroes Automation v4")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("setup-game-zone")

    cap = sub.add_parser("capture-element")
    cap.add_argument("category", choices=["common", "game_modes", "pvp", "gvg", "gauntlet", "world_boss", "raid", "invasion", "expedition", "trials"])
    cap.add_argument("name")
    cap.add_argument("--threshold", type=float, default=config.DEFAULT_THRESHOLD)

    run = sub.add_parser("run")
    run.add_argument("mode", choices=["pvp", "quest", "gvg", "gauntlet", "world_boss", "raid", "quest_raid", "cycle"])

    return parser


def main() -> int:
    setup_logging()

    parser = build_parser()
    args = parser.parse_args()

    if args.command == "setup-game-zone":
        setup_game_zone()
        return 0

    if args.command == "capture-element":
        capture_element(category=args.category, name=args.name, threshold=args.threshold)
        return 0

    if args.command == "run":
        ctx = AutomationContext.load_from_disk()
        if args.mode == "pvp":
            return 0 if PVPMode(ctx).run() else 1
        if args.mode == "quest":
            return 0 if QuestMode(ctx).run() else 1
        if args.mode == "gvg":
            return 0 if GVGMode(ctx).run() else 1
        if args.mode == "gauntlet":
            return 0 if GauntletMode(ctx).run() else 1
        if args.mode == "world_boss":
            return 0 if WorldBossMode(ctx).run() else 1
        if args.mode == "raid":
            return 0 if RaidMode(ctx).run() else 1
        if args.mode == "quest_raid":
            return 0 if QuestRaidMode(ctx).run() else 1
        if args.mode == "cycle":
            return 0 if CycleMode(ctx).run() else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
