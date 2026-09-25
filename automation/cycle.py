from __future__ import annotations

import time
from typing import Callable, List, Tuple

import config
from automation.gauntlet import GauntletMode
from automation.invasion import InvasionMode
from automation.trials import TrialsMode
from automation.gvg import GVGMode
from automation.pvp import PVPMode
from automation.expedition import ExpeditionMode
from automation.raid import RaidMode
from automation.world_boss import WorldBossMode
from automation.hero_switch import HeroSwitchCycleMode
from core.frame_grabber import FrameGrabber
from core.lobby import LobbyDetector
from core.context import AutomationContext
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController
from core.template_store import TemplateStore
from core.unstuck import Unstuck
from core.notifications import get_notifier


logger = get_logger("cycle")


class CycleMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx

    def run(self) -> bool:
        icon_to_mode: dict[str, Tuple[str, Callable[[], bool]]] = {
            "pvpicon": ("pvp", lambda: PVPMode(self._ctx).run()),
            "gvgicon": ("gvg", lambda: GVGMode(self._ctx).run()),
            "gauntleticon": ("gauntlet", lambda: GauntletMode(self._ctx).run()),
            "invasionicon": ("invasion", lambda: InvasionMode(self._ctx).run()),
            "trialsicon": ("trials", lambda: TrialsMode(self._ctx).run()),
            "expeditionicon": ("expedition", lambda: ExpeditionMode(self._ctx).run()),
            "bossicon": ("world_boss", lambda: WorldBossMode(self._ctx).run()),
            "raidicon": ("raid", lambda: RaidMode(self._ctx).run()),
        }

        modes: List[Tuple[str, Callable[[], bool]]] = []
        for icon in config.WEEKLY_LOBBY_ICONS:
            mode = icon_to_mode.get(icon)
            if mode is None:
                logger.error(f"cycle_unknown_weekly_icon icon={icon}")
                return False
            modes.append(mode)

        notifier = get_notifier()
        logger.info("cycle_start")
        completed_modes = []
        total_modes = len(modes)

        for name, fn in modes:
            logger.info(f"cycle_mode_start mode={name}")
            ok = fn()
            logger.info(f"cycle_mode_end mode={name} ok={ok}")

            if ok:
                completed_modes.append(name)
                notifier.notify_cycle_progress(name, completed_modes, total_modes)
            else:
                logger.warning(f"cycle_abort mode={name}")
                notifier.notify_failure(f"cycle ({name})", f"Failed at mode: {name}")
                return False

        logger.info("cycle_end")
        return True


class FullCycleHeroesMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx
        self._mouse = MouseController(ctx.game_zone)
        self._grabber = FrameGrabber(ctx.game_zone)
        self._templates = TemplateStore()
        self._matcher = Matcher(ctx.game_zone, self._templates)
        self._unstuck = Unstuck(ctx, self._grabber, self._matcher, self._mouse)
        self._lobby = LobbyDetector(ctx, self._grabber, self._matcher)

    def run(self) -> bool:
        logger.info("full_cycle_start")

        hero_switch = HeroSwitchCycleMode(self._ctx)
        if not hero_switch._ensure_lobby():
            return False
        if not hero_switch._open_hero_profile():
            return False
        current_hero = hero_switch._detect_current_hero_idx(
            timeout_s=config.HERO_SWITCH_OPEN_PROFILE_TIMEOUT_SECONDS
        )
        if current_hero is None:
            logger.warning("full_cycle_current_hero_not_detected")
            return False

        order = list(config.HERO_SWITCH_ORDER)
        start_pos = order.index(current_hero)
        heroes = order[start_pos:] + order[:start_pos]
        logger.info(f"full_cycle_heroes_order start={current_hero} order={heroes}")

        for i, hero_idx in enumerate(heroes):
            logger.info(f"full_cycle_hero_start hero={hero_idx} idx={i+1}/{len(heroes)}")

            if not self._ensure_clean_lobby(timeout_s=60.0):
                return False

            ok = CycleMode(self._ctx).run()
            if not ok:
                logger.warning(f"full_cycle_abort_cycle_failed hero={hero_idx}")
                return False

            if not self._ensure_clean_lobby(timeout_s=90.0):
                return False

            if i == len(heroes) - 1:
                break

            target_hero = heroes[i + 1]
            logger.info(f"full_cycle_switch_hero current={hero_idx} target={target_hero}")
            if not hero_switch._switch_to_target_with_verify(
                current_idx=hero_idx, target_idx=target_hero
            ):
                return False

        logger.info("full_cycle_done")
        return True

    def _ensure_clean_lobby(self, timeout_s: float) -> bool:
        start = time.time()
        attempt = 0
        stable = 0

        while time.time() - start < timeout_s:
            attempt += 1
            ok, reason = self._lobby.is_lobby()
            logger.info(
                f"full_cycle_lobby_check ok={ok} reason={reason} stable={stable}/{config.HERO_SWITCH_LOBBY_STABLE_REQUIRED} attempt={attempt}"
            )
            if ok:
                stable += 1
                if stable >= config.HERO_SWITCH_LOBBY_STABLE_REQUIRED:
                    return True
                time.sleep(0.5)
                continue

            stable = 0
            self._unstuck.run(f"full_cycle_lobby_not_clean:{reason}")
            time.sleep(0.5)

        logger.warning(f"full_cycle_lobby_timeout timeout_s={timeout_s}")
        return False
