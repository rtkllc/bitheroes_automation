from __future__ import annotations

from automation.quest import QuestMode
from automation.raid import RaidMode
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController
from core.template_store import TemplateStore
from core.unstuck import Unstuck


logger = get_logger("quest_raid")


class QuestRaidMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx

        self._mouse = MouseController(ctx.game_zone)
        self._grabber = FrameGrabber(ctx.game_zone)
        self._templates = TemplateStore()
        self._matcher = Matcher(ctx.game_zone, self._templates)
        self._unstuck = Unstuck(ctx, self._grabber, self._matcher, self._mouse)

    def run(self) -> bool:
        logger.info("mode_start")

        logger.info("quest_start")
        ok = QuestMode(self._ctx).run()
        logger.info(f"quest_end ok={ok}")
        if not ok:
            return False

        self._unstuck.run("quest_out_of_tickets")

        logger.info("raid_start")
        ok = RaidMode(self._ctx).run()
        logger.info(f"raid_end ok={ok}")
        return ok
