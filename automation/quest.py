import time

import pyautogui

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController
from core.template_store import TemplateStore
from core.unstuck import Unstuck


logger = get_logger("quest")


class QuestMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx
        self._mouse = MouseController(ctx.game_zone)
        self._grabber = FrameGrabber(ctx.game_zone)
        self._templates = TemplateStore()
        self._matcher = Matcher(ctx.game_zone, self._templates)
        self._unstuck = Unstuck(ctx, self._grabber, self._matcher, self._mouse)

    def run(self) -> bool:
        logger.info("mode_start")

        rerun_spec = self._ctx.maybe_get("common", "rerun")
        if rerun_spec is None:
            rerun_spec = self._ctx.get("raid", "rerun")
        fail_spec = self._ctx.maybe_get("common", "fail_title")

        runs = 0
        rerun_attempt = 0
        while True:
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, rerun_spec)
            logger.debug(
                f"match rerun found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f}"
            )

            if not (res.found and res.x is not None and res.y is not None):
                rerun_attempt += 1
                if rerun_attempt % 20 == 0:
                    self._unstuck.soft_close("rerun_not_found")
                time.sleep(0.5)
                continue

            rerun_attempt = 0
            logger.info("press_space rerun")
            for verify_attempt in range(3):
                pyautogui.press("space")
                time.sleep(0.4)

                frame2 = self._grabber.capture()
                res2, dbg2 = self._matcher.match(frame2, rerun_spec)
                logger.debug(
                    f"click_rerun verify_gone rerun found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                )
                if not res2.found:
                    break

            time.sleep(0.5)

            if fail_spec is not None:
                for attempt in range(15):
                    frame2 = self._grabber.capture()
                    fail_res, fail_dbg = self._matcher.match(frame2, fail_spec)
                    logger.debug(
                        f"check_fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} attempt={attempt+1}/15"
                    )
                    if fail_res.found:
                        logger.info("out_of_tickets")
                        return True
                    time.sleep(0.2)

            runs += 1
            logger.info(f"battle_sleep seconds={config.BATTLE_DOWNTIME_SECONDS} runs={runs}")
            time.sleep(config.BATTLE_DOWNTIME_SECONDS)

        logger.info(f"mode_end runs={runs}")
        return True
