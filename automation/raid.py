import time

import pyautogui

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.lobby import LobbyDetector
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController
from core.template_store import TemplateStore
from core.unstuck import Unstuck


logger = get_logger("raid")


class RaidMode:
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

        max_setup_retries = 2
        setup_attempt = 0
        while True:
            if not self._enter_mode():
                return False

            setup_status = self._advance_to_battle_setup()
            if setup_status == "out_of_tickets":
                logger.info("out_of_tickets")
                self._handle_out_of_tickets_exit()
                return True
            if setup_status == "started":
                break

            setup_attempt += 1
            self._unstuck.run("raid_setup_failed")
            if setup_attempt > max_setup_retries:
                return False
            if not self._ensure_lobby():
                return False

        runs = 0
        while True:
            logger.info(f"battle_sleep seconds={config.BATTLE_DOWNTIME_SECONDS}")
            time.sleep(config.BATTLE_DOWNTIME_SECONDS)

            self._wait_for_battle_end_button("raid", "rerun", step="click_rerun", park_after_click=True)

            time.sleep(0.5)

            if self._check_out_of_tickets_after_rerun():
                logger.info("out_of_tickets")
                self._handle_out_of_tickets_exit()
                break

            runs += 1
            logger.info(f"run_complete runs={runs}")

        logger.info(f"mode_end runs={runs}")
        return True

    def _click_expected_verify_gone(
        self,
        category: str,
        name: str,
        step: str,
        timeout_s: float,
        park_after_click: bool = False,
    ) -> bool:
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
                for verify_attempt in range(3):
                    if category == "common" and name == "accept":
                        pyautogui.press("space")
                    elif category == "raid" and name == "rerun":
                        pyautogui.press("space")
                    else:
                        self._mouse.click(res.x, res.y, park=park_after_click)
                    time.sleep(0.4)

                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, spec)
                    logger.debug(
                        f"{step} verify_gone {name} found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                    )
                    if not res2.found:
                        return True
                continue

            if attempt % 20 == 0:
                self._unstuck.soft_close_once(frame, f"{step}_not_found")
            time.sleep(0.2)

        logger.warning(f"{step} timeout name={name} timeout_s={timeout_s}")
        return False

    def _advance_to_battle_setup(self) -> str:
        fail_spec = self._ctx.maybe_get("common", "fail_title")

        if not self._click_expected_verify_gone("raid", "summon", step="setup_click_summon", timeout_s=10):
            return "failed"
        if fail_spec is not None:
            frame = self._grabber.capture()
            fail_res, _ = self._matcher.match(frame, fail_spec)
            if fail_res.found:
                logger.info("setup press_esc (out_of_tickets)")
                pyautogui.press("esc")
                time.sleep(0.5)
                return "out_of_tickets"

        if not self._click_expected_verify_gone(
            "raid",
            "heroic",
            step="setup_click_heroic",
            timeout_s=10,
            park_after_click=True,
        ):
            return "failed"
        if fail_spec is not None:
            frame = self._grabber.capture()
            fail_res, _ = self._matcher.match(frame, fail_spec)
            if fail_res.found:
                logger.info("setup press_esc (out_of_tickets)")
                pyautogui.press("esc")
                time.sleep(0.5)
                return "out_of_tickets"

        if not self._click_expected_verify_gone(
            "common",
            "accept",
            step="setup_click_accept",
            timeout_s=10,
            park_after_click=True,
        ):
            return "failed"
        if fail_spec is not None:
            frame = self._grabber.capture()
            fail_res, _ = self._matcher.match(frame, fail_spec)
            if fail_res.found:
                logger.info("setup press_esc (out_of_tickets)")
                pyautogui.press("esc")
                time.sleep(0.5)
                return "out_of_tickets"

        return "started"

    def _wait_for_battle_end_button(self, category: str, name: str, step: str, park_after_click: bool = False) -> None:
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
                    if category == "raid" and name == "rerun":
                        pyautogui.press("space")
                    else:
                        self._mouse.click(res.x, res.y, park=park_after_click)
                    time.sleep(0.4)

                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, spec)
                    logger.debug(
                        f"{step} verify_gone {name} found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                    )
                    if not res2.found:
                        return
                continue

            if attempt % 20 == 0:
                self._unstuck.soft_close_once(frame, f"{step}_not_found")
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
        icon = self._ctx.get("game_modes", "raidicon")
        for attempt in range(5):
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, icon)
            logger.debug(
                f"enter_mode match raidicon found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info("click raidicon")
                self._mouse.click(res.x, res.y)
                time.sleep(1.0)
                return True
            self._unstuck.run("raidicon_not_found")
            time.sleep(0.5)
        return False

    def _check_out_of_tickets_after_rerun(self) -> bool:
        fail = self._ctx.maybe_get("common", "fail_title")
        if fail is None:
            return False

        for attempt in range(15):
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, fail)
            logger.debug(
                f"check_fail_title found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} attempt={attempt+1}/15"
            )
            if res.found:
                return True
            time.sleep(0.2)
        return False

    def _handle_out_of_tickets_exit(self) -> None:
        self._unstuck.run("out_of_tickets_exit")
        self._ensure_lobby()
