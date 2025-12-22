import time

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.lobby import LobbyDetector
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController
from core.template_store import TemplateStore
from core.unstuck import Unstuck


logger = get_logger("gvg")


class GVGMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx
        self._mouse = MouseController(ctx.game_zone)
        self._grabber = FrameGrabber(ctx.game_zone)
        self._templates = TemplateStore()
        self._matcher = Matcher(ctx.game_zone, self._templates)
        self._unstuck = Unstuck(ctx, self._grabber, self._matcher, self._mouse)
        self._lobby = LobbyDetector(ctx, self._grabber, self._matcher)

    def run(self) -> bool:
        logger.info("mode_start")

        if not self._ensure_lobby():
            return False

        if not self._enter_mode():
            return False

        runs = 0
        while True:
            if not self._click_expected("gvg", "play", step="click_play", timeout_s=10):
                self._unstuck.run("play_not_found")
                if not self._ensure_lobby():
                    return False
                if not self._enter_mode():
                    return False
                continue

            time.sleep(0.5)

            if self._is_out_of_tickets():
                logger.info("out_of_tickets")
                self._handle_out_of_tickets_exit()
                break

            if not self._click_expected("gvg", "fight", step="click_fight", timeout_s=10):
                self._unstuck.run("fight_not_found")
                continue

            time.sleep(0.5)

            if not self._click_expected("common", "accept", step="click_accept", timeout_s=10, park_after_click=True):
                self._unstuck.run("accept_not_found")
                continue

            logger.info(f"battle_sleep seconds={config.QUICK_BATTLE_DOWNTIME_SECONDS}")
            time.sleep(config.QUICK_BATTLE_DOWNTIME_SECONDS)

            self._wait_for_battle_end_button("common", "town", step="click_town")

            runs += 1
            logger.info(f"run_complete runs={runs}")
            time.sleep(0.5)

        logger.info(f"mode_end runs={runs}")
        return True

    def _wait_for_battle_end_button(self, category: str, name: str, step: str) -> None:
        spec = self._ctx.get(category, name)
        attempt = 0

        while True:
            attempt += 1
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, spec)
            logger.debug(
                f"{step} match {name} found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f} attempt={attempt}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info(f"{step} click {name} x={res.x} y={res.y} conf={res.confidence:.3f}")
                for verify_attempt in range(3):
                    self._mouse.click(res.x, res.y)
                    time.sleep(0.4)

                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, spec)
                    logger.debug(
                        f"{step} verify_gone {name} found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                    )
                    if not res2.found:
                        return
                continue
            time.sleep(0.5)

    def _ensure_lobby(self) -> bool:
        for attempt in range(5):
            ok, reason = self._lobby.is_lobby()
            logger.info(f"lobby_check ok={ok} reason={reason} attempt={attempt+1}/5")
            if ok:
                return True
            self._unstuck.run(f"lobby_not_clean:{reason}")
            time.sleep(0.5)
        return False

    def _enter_mode(self) -> bool:
        icon = self._ctx.get("game_modes", "gvgicon")
        for attempt in range(5):
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, icon)
            logger.debug(
                f"enter_mode match gvgicon found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info("click gvgicon")
                self._mouse.click(res.x, res.y)
                time.sleep(1.0)
                return True
            self._unstuck.run("gvgicon_not_found")
            time.sleep(0.5)
        return False

    def _click_expected(self, category: str, name: str, step: str, timeout_s: float, park_after_click: bool = False) -> bool:
        spec = self._ctx.get(category, name)
        start = time.time()
        attempt = 0

        while time.time() - start < timeout_s:
            attempt += 1
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, spec)
            logger.debug(
                f"{step} match {name} found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f} attempt={attempt}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info(f"{step} click {name} x={res.x} y={res.y} conf={res.confidence:.3f}")
                self._mouse.click(res.x, res.y, park=park_after_click)
                return True
            time.sleep(0.2)

        logger.warning(f"{step} timeout name={name} timeout_s={timeout_s}")
        return False

    def _is_out_of_tickets(self) -> bool:
        fail = self._ctx.maybe_get("common", "fail_title")
        if fail is None:
            return False
        start = time.time()
        attempt = 0
        while time.time() - start < config.FAIL_TITLE_CHECK_TIMEOUT_SECONDS:
            attempt += 1
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, fail)
            logger.debug(
                f"check_fail_title found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} attempt={attempt}"
            )
            if res.found:
                return True
            time.sleep(0.2)
        return False

    def _handle_out_of_tickets_exit(self) -> None:
        self._unstuck.run("out_of_tickets_exit")
        self._ensure_lobby()
