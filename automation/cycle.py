from __future__ import annotations

from typing import Callable, List, Tuple

from automation.gauntlet import GauntletMode
from automation.gvg import GVGMode
from automation.pvp import PVPMode
from automation.raid import RaidMode
from automation.world_boss import WorldBossMode
from core.context import AutomationContext
from core.logging import get_logger


logger = get_logger("cycle")


class CycleMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx

    def run(self) -> bool:
        modes: List[Tuple[str, Callable[[], bool]]] = [
            ("pvp", lambda: PVPMode(self._ctx).run()),
            ("gvg", lambda: GVGMode(self._ctx).run()),
            ("gauntlet", lambda: GauntletMode(self._ctx).run()),
            ("world_boss", lambda: WorldBossMode(self._ctx).run()),
            ("raid", lambda: RaidMode(self._ctx).run()),
        ]

        logger.info("cycle_start")
        for name, fn in modes:
            logger.info(f"cycle_mode_start mode={name}")
            ok = fn()
            logger.info(f"cycle_mode_end mode={name} ok={ok}")
            if not ok:
                logger.warning(f"cycle_abort mode={name}")
                return False

        logger.info("cycle_end")
        return True
