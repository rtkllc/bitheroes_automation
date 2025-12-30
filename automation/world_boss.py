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


logger = get_logger("world_boss")


class WorldBossMode:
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
        summoned = False
        while True:
            if not summoned:
                summon_result = self._summon_sequence()
                if summon_result == "out_of_tickets":
                    logger.info("out_of_tickets")
                    break
                if summon_result != "ok":
                    self._unstuck.run("summon_sequence_failed")
                    if not self._ensure_lobby():
                        return False
                    if not self._enter_mode():
                        return False
                    continue
                summoned = True

            lobby_result = self._advance_world_boss_lobby()
            if lobby_result == "out_of_tickets":
                logger.info("out_of_tickets")
                break
            if lobby_result != "run_complete":
                self._unstuck.run("world_boss_lobby_failed")
                summoned = False
                continue

            runs += 1
            logger.info(f"run_complete runs={runs}")
            time.sleep(0.5)

        self._exit_world_boss_overlay()

        logger.info(f"mode_end runs={runs}")
        return True

    def _exit_world_boss_overlay(self) -> bool:
        fail_spec = self._ctx.maybe_get("common", "fail_title")
        exit_title_spec = self._ctx.maybe_get("common", "exit_title")
        close_x_spec = self._ctx.maybe_get("world_boss", "close_x")

        for attempt in range(12):
            ok, _ = self._lobby.is_lobby()
            if ok:
                in_wb, _ = self._is_world_boss_ui_present()
                if not in_wb:
                    return True

            frame = self._grabber.capture()

            if exit_title_spec is not None:
                exit_res, _ = self._matcher.match(frame, exit_title_spec)
                if exit_res.found:
                    logger.info("exit_cleanup press_space exit_title")
                    pyautogui.press("space")
                    time.sleep(0.4)
                    continue

            if fail_spec is not None:
                fail_res, _ = self._matcher.match(frame, fail_spec)
                if fail_res.found:
                    logger.info("exit_cleanup press_esc fail_title")
                    pyautogui.press("esc")
                    time.sleep(0.4)
                    continue

            if close_x_spec is not None:
                close_res, close_dbg = self._matcher.match(frame, close_x_spec)
                logger.debug(
                    f"exit_cleanup match close_x found={close_res.found} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f} attempt={attempt+1}/12"
                )
                if close_res.found and close_res.x is not None and close_res.y is not None:
                    logger.info(f"exit_cleanup click close_x x={close_res.x} y={close_res.y} conf={close_res.confidence:.3f}")
                    self._mouse.click(close_res.x, close_res.y, park=True)
                    time.sleep(0.5)
                    continue

            pyautogui.press("esc")
            time.sleep(0.5)

        return False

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
            time.sleep(0.5)

    def _ensure_lobby(self) -> bool:
        for attempt in range(5):
            ok, reason = self._lobby.is_lobby()
            if ok:
                in_wb, wb_reason = self._is_world_boss_ui_present()
                if in_wb:
                    ok = False
                    reason = wb_reason

            logger.info(f"lobby_check ok={ok} reason={reason} attempt={attempt+1}/5")
            if ok:
                return True
            self._unstuck.run(f"lobby_not_clean:{reason}")
            time.sleep(0.5)
        return False

    def _enter_mode(self) -> bool:
        icon = self._ctx.get("game_modes", "bossicon")
        for attempt in range(5):
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, icon)
            logger.debug(
                f"enter_mode match bossicon found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info("click bossicon")
                self._mouse.click(res.x, res.y)
                time.sleep(1.0)
                return True
            self._unstuck.run("bossicon_not_found")
            time.sleep(0.5)
        return False

    def _summon_sequence(self) -> str:
        if not self._click_expected_verify_gone(
            "world_boss",
            "summon_medium",
            step="click_summon_medium",
            timeout_s=10,
        ):
            return "failed"

        if not self._click_expected_verify_gone(
            "world_boss",
            "summon_large",
            step="click_summon_large",
            timeout_s=10,
        ):
            return "failed"

        if not self._click_expected_verify_gone(
            "world_boss",
            "summon_small",
            step="click_summon_small",
            timeout_s=10,
        ):
            return "failed"

        if self._is_out_of_tickets():
            self._handle_out_of_tickets_during_summon()
            return "out_of_tickets"

        return "ok"

    def _is_world_boss_ui_present(self) -> tuple[bool, str]:
        frame = self._grabber.capture()
        for name in ["start", "regroup", "summon_medium", "summon_large", "summon_small"]:
            spec = self._ctx.maybe_get("world_boss", name)
            if spec is None:
                continue
            res, dbg = self._matcher.match(frame, spec)
            if res.found:
                return True, f"world_boss_ui_present:{name}:{dbg.best_confidence:.3f}"
        return False, "ok"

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
            time.sleep(0.2)

        logger.warning(f"{step} timeout name={name} timeout_s={timeout_s}")
        return False

    def _advance_world_boss_lobby(self) -> str:
        start_spec = self._ctx.get("world_boss", "start")
        confirm_title_spec = self._ctx.get("world_boss", "confirm_title")
        regroup_spec = self._ctx.get("world_boss", "regroup")

        fail_spec = self._ctx.maybe_get("common", "fail_title")
        exit_title_spec = self._ctx.maybe_get("common", "exit_title")
        close_spec = self._ctx.maybe_get("common", "close")

        center_x = self._ctx.game_zone.x + (self._ctx.game_zone.width // 2)
        center_y = self._ctx.game_zone.y + (self._ctx.game_zone.height // 2)

        start = time.time()
        attempt = 0
        last_action = ""
        last_action_ts = 0.0
        no_core_streak = 0

        def _post_click_cooldown(spec, step: str) -> None:
            end = time.time() + 1.0
            verify_attempt = 0
            while time.time() < end:
                verify_attempt += 1
                frame2 = self._grabber.capture()
                res2, dbg2 = self._matcher.match(frame2, spec)
                logger.debug(
                    f"{step} post_click verify_gone found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt}"
                )
                if not res2.found:
                    return
                time.sleep(0.1)

        while time.time() - start < 120:
            attempt += 1
            frame = self._grabber.capture()

            core_specs = [
                ("start", start_spec, "one", 0),
                ("confirm_title", confirm_title_spec, "one", 0),
                ("regroup", regroup_spec, "one", 0),
            ]
            if fail_spec is not None:
                core_specs.append(("fail", fail_spec, "one", 0))
            if exit_title_spec is not None:
                core_specs.append(("exit_title", exit_title_spec, "one", 0))

            core_out = self._matcher.match_batch(frame, core_specs)

            start_res, start_dbg = core_out["start"]
            logger.debug(
                f"wb match start found={start_res.found} conf={start_dbg.best_confidence:.3f} thr={start_dbg.threshold:.2f} roi={start_dbg.roi} ms={start_dbg.duration_ms:.1f} attempt={attempt}"
            )

            confirm_title_res, confirm_title_dbg = core_out["confirm_title"]
            logger.debug(
                f"wb match confirm_title found={confirm_title_res.found} conf={confirm_title_dbg.best_confidence:.3f} thr={confirm_title_dbg.threshold:.2f} roi={confirm_title_dbg.roi} ms={confirm_title_dbg.duration_ms:.1f} attempt={attempt}"
            )

            regroup_res, regroup_dbg = core_out["regroup"]
            logger.debug(
                f"wb match regroup found={regroup_res.found} conf={regroup_dbg.best_confidence:.3f} thr={regroup_dbg.threshold:.2f} roi={regroup_dbg.roi} ms={regroup_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fail_found = False
            if fail_spec is not None:
                fail_res, fail_dbg = core_out["fail"]
                fail_found = fail_res.found
                logger.debug(
                    f"wb match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f} attempt={attempt}"
                )

            exit_title_res = None
            exit_title_dbg = None
            if exit_title_spec is not None:
                exit_title_res, exit_title_dbg = core_out["exit_title"]
                logger.debug(
                    f"wb match exit_title found={exit_title_res.found} conf={exit_title_dbg.best_confidence:.3f} thr={exit_title_dbg.threshold:.2f} roi={exit_title_dbg.roi} ms={exit_title_dbg.duration_ms:.1f} attempt={attempt}"
                )

            now = time.time()

            core_found = (
                regroup_res.found
                or confirm_title_res.found
                or start_res.found
                or fail_found
                or (exit_title_res is not None and exit_title_res.found)
            )

            if core_found:
                no_core_streak = 0
            else:
                no_core_streak += 1

            close_results = None
            close_dbg = None
            if not core_found and no_core_streak >= config.BATCH_MATCH_NO_CORE_STREAK_BEFORE_FALLBACK:
                if close_spec is not None:
                    close_results, close_dbg = self._matcher.match_all(frame, close_spec, max_results=2)
                    logger.debug(
                        f"wb match_all close found={len(close_results) > 0} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f}"
                    )

            if fail_found:
                logger.info("wb press_esc (out_of_tickets)")
                pyautogui.press("esc")
                _post_click_cooldown(fail_spec, step="wb_press_esc")
                if self._ensure_lobby():
                    return "out_of_tickets"
                return "failed"

            if exit_title_res is not None and exit_title_res.found:
                if last_action == "exit_title" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("wb press_space exit_title")
                pyautogui.press("space")
                last_action = "exit_title"
                last_action_ts = now
                _post_click_cooldown(exit_title_spec, step="wb_press_space_exit_title")
                if self._ensure_lobby():
                    return "out_of_tickets"
                return "failed"

            if confirm_title_res.found:
                if last_action == "confirm_title" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("wb press_space confirm_title")
                pyautogui.press("space")
                last_action = "confirm_title"
                last_action_ts = now
                _post_click_cooldown(confirm_title_spec, step="wb_press_space_confirm_title")
                continue

            if regroup_res.found and regroup_res.x is not None and regroup_res.y is not None:
                if last_action == "regroup" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info(
                    f"wb click regroup x={regroup_res.x} y={regroup_res.y} conf={regroup_res.confidence:.3f}"
                )
                for verify_attempt in range(3):
                    self._mouse.click(regroup_res.x, regroup_res.y, park=True)
                    time.sleep(0.4)

                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, regroup_spec)
                    logger.debug(
                        f"wb verify_gone regroup found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                    )
                    if not res2.found:
                        return "run_complete"
                last_action = "regroup"
                last_action_ts = now
                continue

            if start_res.found and start_res.x is not None and start_res.y is not None:
                if last_action == "start" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info(f"wb click start x={start_res.x} y={start_res.y} conf={start_res.confidence:.3f}")
                self._mouse.click(start_res.x, start_res.y, park=True)
                last_action = "start"
                last_action_ts = now
                _post_click_cooldown(start_spec, step="wb_click_start")
                continue

            if not core_found and no_core_streak >= config.BATCH_MATCH_NO_CORE_STREAK_BEFORE_FALLBACK:
                if close_spec is not None and close_results:
                    logger.info("wb press_esc close")
                    pyautogui.press("esc")
                    last_action = "close"
                    last_action_ts = now
                    _post_click_cooldown(close_spec, step="wb_press_esc_close")
                    continue

            time.sleep(config.BATCH_MATCH_FRAME_SLEEP_SECONDS)

        return "failed"

    def _click_expected(self, category: str, name: str, step: str, timeout_s: float) -> bool:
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
                self._mouse.click(res.x, res.y)
                end = time.time() + 1.0
                verify_attempt = 0
                while time.time() < end:
                    verify_attempt += 1
                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, spec)
                    logger.debug(
                        f"{step} post_click verify_gone {name} found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt}"
                    )
                    if not res2.found:
                        break
                    time.sleep(0.1)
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

    def _handle_out_of_tickets_during_summon(self) -> None:
        logger.info("out_of_tickets_during_summon press_esc")
        pyautogui.press("esc")
        time.sleep(0.5)

        for i in range(3):
            if not self._click_expected("common", "close", step=f"out_of_tickets_click_close_{i+1}", timeout_s=4):
                break
            time.sleep(0.5)

        self._ensure_lobby()

    def _handle_out_of_tickets_after_yes(self) -> None:
        logger.info("out_of_tickets_after_yes press_esc")
        pyautogui.press("esc")
        time.sleep(0.5)
        self._ensure_lobby()
