import argparse

import config
from core.logging import setup_logging
from core.notifications import get_notifier
from tools.setup_game_zone import setup_game_zone
from tools.capture_element import capture_element
from automation.pvp import PVPMode
from automation.quest import QuestMode
from automation.gvg import GVGMode
from automation.gauntlet import GauntletMode
from automation.trials import TrialsMode
from automation.invasion import InvasionMode
from automation.world_boss import WorldBossMode
from automation.raid import RaidMode
from automation.quest_raid import QuestRaidMode
from automation.cycle import CycleMode
from automation.cycle import FullCycleHeroesMode
from automation.hero_switch import HeroSwitchMode
from automation.hero_switch import HeroSwitchCycleMode
from automation.loading_test import LoadingTestMode
from automation.expedition import ExpeditionMode
from core.context import AutomationContext


def start_telegram_bot() -> None:
    """Start the Telegram bot"""
    import telegram_bot
    telegram_bot.main()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Bit Heroes Automation v4")

    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("setup-game-zone")
    sub.add_parser("telegram-bot")

    cap = sub.add_parser("capture-element")
    cap.add_argument(
        "category",
        choices=[
            "common",
            "game_modes",
            "pvp",
            "gvg",
            "gauntlet",
            "world_boss",
            "raid",
            "invasion",
            "trials",
            "expedition",
            "hero_switch",
        ],
    )
    cap.add_argument("name")
    cap.add_argument("--threshold", type=float, default=config.DEFAULT_THRESHOLD)

    run = sub.add_parser("run")
    run.add_argument(
        "mode",
        choices=[
            "pvp",
            "quest",
            "gvg",
            "gauntlet",
            "invasion",
            "trials",
            "world_boss",
            "raid",
            "quest_raid",
            "expedition",
            "cycle",
            "full_cycle",
            "hero_switch",
            "hero_switch_cycle",
            "loading_test",
        ],
    )

    return parser


def main() -> int:
    setup_logging()

    parser = build_parser()
    args = parser.parse_args()

    if args.command == "setup-game-zone":
        setup_game_zone()
        return 0

    if args.command == "telegram-bot":
        start_telegram_bot()
        return 0

    if args.command == "capture-element":
        capture_element(category=args.category, name=args.name, threshold=args.threshold)
        return 0

    if args.command == "run":
        ctx = AutomationContext.load_from_disk()
        notifier = get_notifier()
        notifier.notify_start(args.mode)

        success = False
        if args.mode == "pvp":
            success = PVPMode(ctx).run()
        elif args.mode == "quest":
            success = QuestMode(ctx).run()
        elif args.mode == "gvg":
            success = GVGMode(ctx).run()
        elif args.mode == "gauntlet":
            success = GauntletMode(ctx).run()
        elif args.mode == "invasion":
            success = InvasionMode(ctx).run()
        elif args.mode == "trials":
            success = TrialsMode(ctx).run()
        elif args.mode == "world_boss":
            success = WorldBossMode(ctx).run()
        elif args.mode == "raid":
            success = RaidMode(ctx).run()
        elif args.mode == "quest_raid":
            success = QuestRaidMode(ctx).run()
        elif args.mode == "expedition":
            success = ExpeditionMode(ctx).run()
        elif args.mode == "cycle":
            success = CycleMode(ctx).run()
        elif args.mode == "full_cycle":
            success = FullCycleHeroesMode(ctx).run()
        elif args.mode == "hero_switch":
            success = HeroSwitchMode(ctx).run()
        elif args.mode == "hero_switch_cycle":
            success = HeroSwitchCycleMode(ctx).run()
        elif args.mode == "loading_test":
            success = LoadingTestMode(ctx).run()

        if success:
            notifier.notify_success(args.mode)
            return 0
        else:
            notifier.notify_failure(args.mode)
            return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
