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


logger = get_logger("expedition")


class ExpeditionMode:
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

        setup_status = self._setup_expedition()
        if setup_status == "out_of_tickets":
            logger.info("out_of_tickets")
            self._handle_out_of_tickets_exit()
            logger.info("mode_end runs=0")
            return True
        if setup_status != "ready":
            self._unstuck.run("setup_failed")
            return False

        runs = 0
        while True:
            start_status = self._advance_to_battle()
            if start_status == "out_of_tickets":
                logger.info("out_of_tickets")
                self._handle_out_of_tickets_exit()
                break
            if start_status != "started":
                self._unstuck.run("start_battle_failed")
                if not self._ensure_lobby():
                    return False
                if not self._enter_mode():
                    return False
                continue

            logger.info(f"battle_sleep seconds={config.BATTLE_DOWNTIME_SECONDS}")
            time.sleep(config.BATTLE_DOWNTIME_SECONDS)

            self._wait_for_town()

            runs += 1
            logger.info(f"run_complete runs={runs}")
            time.sleep(0.5)

        logger.info(f"mode_end runs={runs}")
        return True

    def _setup_expedition(self) -> str:
        play_spec = self._ctx.get("common", "play")
        zone_spec = self._ctx.get("expedition", "zone")

        fail_spec = self._ctx.maybe_get("common", "fail_title")
        close_spec = self._ctx.maybe_get("common", "close")

        start = time.time()
        attempt = 0
        last_action = ""
        last_action_ts = 0.0

        def _post_click_cooldown(spec, step: str) -> None:
            end = time.time() + config.POST_CLICK_COOLDOWN_SECONDS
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
                time.sleep(config.POST_CLICK_VERIFY_POLL_INTERVAL_SECONDS)

        while time.time() - start < 30:
            attempt += 1
            frame = self._grabber.capture()

            requests = [
                ("play", play_spec, "one", 0),
                ("zone", zone_spec, "one", 0),
            ]
            if fail_spec is not None:
                requests.append(("fail", fail_spec, "one", 0))
            if close_spec is not None:
                requests.append(("close", close_spec, "all", 2))

            out = self._matcher.match_batch(frame, requests)

            play_res, play_dbg = out["play"]
            logger.debug(
                f"setup match play found={play_res.found} conf={play_dbg.best_confidence:.3f} thr={play_dbg.threshold:.2f} roi={play_dbg.roi} ms={play_dbg.duration_ms:.1f} attempt={attempt}"
            )

            zone_res, zone_dbg = out["zone"]
            logger.debug(
                f"setup match zone found={zone_res.found} conf={zone_dbg.best_confidence:.3f} thr={zone_dbg.threshold:.2f} roi={zone_dbg.roi} ms={zone_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fail_found = False
            if fail_spec is not None:
                fail_res, fail_dbg = out["fail"]
                fail_found = fail_res.found
                logger.debug(
                    f"setup match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f}"
                )

            now = time.time()

            if fail_found:
                logger.info("setup press_esc (out_of_tickets)")
                pyautogui.press("esc")
                _post_click_cooldown(fail_spec, step="setup_press_esc")
                return "out_of_tickets"

            if play_res.found and play_res.x is not None and play_res.y is not None:
                if last_action == "play" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("setup press_space play")
                pyautogui.press("space")
                last_action = "play"
                last_action_ts = now
                _post_click_cooldown(play_spec, step="setup_click_play")
                continue

            if zone_res.found and zone_res.x is not None and zone_res.y is not None:
                if last_action == "zone" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info(f"setup click zone x={zone_res.x} y={zone_res.y} conf={zone_res.confidence:.3f}")
                self._mouse.click(zone_res.x, zone_res.y, park=True)
                last_action = "zone"
                last_action_ts = now
                _post_click_cooldown(zone_spec, step="setup_click_zone")
                return "ready"

            # if close_spec is not None:
            #     close_results, close_dbg = out["close"]
            #     logger.debug(
            #         f"setup match_all close found={len(close_results) > 0} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f}"
            #     )
            #     if close_results:
            #         logger.info("setup press_esc close")
            #         pyautogui.press("esc")
            #         last_action = "close"
            #         last_action_ts = now
            #         _post_click_cooldown(close_spec, step="setup_press_esc_close")
            #         continue

            time.sleep(config.BATCH_MATCH_FRAME_SLEEP_SECONDS)

        return "failed"

    def _advance_to_battle(self) -> str:
        enter_spec = self._ctx.get("expedition", "enter")
        accept_spec = self._ctx.get("common", "accept")

        fail_spec = self._ctx.maybe_get("common", "fail_title")
        close_spec = self._ctx.maybe_get("common", "close")

        start = time.time()
        attempt = 0
        last_action = ""
        last_action_ts = 0.0
        consecutive_none = 0

        def _post_click_cooldown(spec, step: str) -> None:
            end = time.time() + config.POST_CLICK_COOLDOWN_SECONDS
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
                time.sleep(config.POST_CLICK_VERIFY_POLL_INTERVAL_SECONDS)

        while time.time() - start < 30:
            attempt += 1
            frame = self._grabber.capture()

            requests = [
                ("enter", enter_spec, "one", 0),
                ("accept", accept_spec, "one", 0),
            ]
            if fail_spec is not None:
                requests.append(("fail", fail_spec, "one", 0))
            if close_spec is not None:
                requests.append(("close", close_spec, "all", 2))

            out = self._matcher.match_batch(frame, requests)

            enter_res, enter_dbg = out["enter"]
            logger.debug(
                f"prebattle match enter found={enter_res.found} conf={enter_dbg.best_confidence:.3f} thr={enter_dbg.threshold:.2f} roi={enter_dbg.roi} ms={enter_dbg.duration_ms:.1f} attempt={attempt}"
            )

            accept_res, accept_dbg = out["accept"]
            logger.debug(
                f"prebattle match accept found={accept_res.found} conf={accept_dbg.best_confidence:.3f} thr={accept_dbg.threshold:.2f} roi={accept_dbg.roi} ms={accept_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fail_found = False
            if fail_spec is not None:
                fail_res, fail_dbg = out["fail"]
                fail_found = fail_res.found
                logger.debug(
                    f"prebattle match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f}"
                )

            now = time.time()

            core_found = (
                enter_res.found
                or accept_res.found
                or fail_found
            )

            if core_found:
                consecutive_none = 0
            else:
                consecutive_none += 1

            if fail_found:
                logger.info("prebattle press_esc (out_of_tickets)")
                pyautogui.press("esc")
                _post_click_cooldown(fail_spec, step="prebattle_press_esc")
                return "out_of_tickets"

            if accept_res.found and accept_res.x is not None and accept_res.y is not None:
                consecutive_none = 0
                if last_action == "accept" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("prebattle press_space accept")
                pyautogui.press("space")
                last_action = "accept"
                last_action_ts = now
                _post_click_cooldown(accept_spec, step="prebattle_click_accept")
                time.sleep(3.0)
                continue

            if enter_res.found and enter_res.x is not None and enter_res.y is not None:
                consecutive_none = 0
                if last_action == "enter" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("prebattle press_space enter")
                pyautogui.press("space")
                last_action = "enter"
                last_action_ts = now
                _post_click_cooldown(enter_spec, step="prebattle_click_enter")
                continue

            if not core_found and consecutive_none >= config.BATCH_MATCH_NO_CORE_STREAK_BEFORE_FALLBACK:
                if fail_spec is not None:
                    fail_res, fail_dbg = out["fail"]
                    logger.debug(
                        f"prebattle match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f}"
                    )
                    if fail_res.found:
                        logger.info("prebattle press_esc (out_of_tickets)")
                        pyautogui.press("esc")
                        _post_click_cooldown(fail_spec, step="prebattle_press_esc")
                        return "out_of_tickets"

                if close_spec is not None:
                    close_results, close_dbg = out["close"]
                    logger.debug(
                        f"prebattle match_all close found={len(close_results) > 0} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f}"
                    )
                    if close_results:
                        logger.info("prebattle press_esc close")
                        pyautogui.press("esc")
                        last_action = "close"
                        last_action_ts = now
                        consecutive_none = 0
                        _post_click_cooldown(close_spec, step="prebattle_press_esc_close")
                        continue

            if consecutive_none >= config.BATCH_MATCH_NO_CORE_STREAK_BEFORE_FALLBACK:
                logger.info("prebattle transitions_gone assuming_battle_started")
                return "started"

            time.sleep(config.BATCH_MATCH_FRAME_SLEEP_SECONDS)

        return "failed"

    def _wait_for_town(self) -> None:
        town_spec = self._ctx.get("common", "town")
        close_spec = self._ctx.maybe_get("common", "close")

        attempt = 0

        def _post_click_cooldown(spec, step: str) -> None:
            end = time.time() + config.POST_CLICK_COOLDOWN_SECONDS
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
                time.sleep(config.POST_CLICK_VERIFY_POLL_INTERVAL_SECONDS)

        while True:
            attempt += 1
            frame = self._grabber.capture()

            requests = [("town", town_spec, "one", 0)]
            if close_spec is not None:
                requests.append(("close", close_spec, "all", 2))

            out = self._matcher.match_batch(frame, requests)

            town_res, town_dbg = out["town"]
            logger.debug(
                f"click_town match town found={town_res.found} conf={town_dbg.best_confidence:.3f} thr={town_dbg.threshold:.2f} roi={town_dbg.roi} ms={town_dbg.duration_ms:.1f} attempt={attempt}"
            )
            if town_res.found and town_res.x is not None and town_res.y is not None:
                logger.info("click_town press_space town")
                for verify_attempt in range(3):
                    pyautogui.press("space")
                    time.sleep(0.4)
                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, town_spec)
                    logger.debug(
                        f"click_town verify_gone town found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                    )
                    if not res2.found:
                        return
                continue

            if close_spec is not None:
                close_results, close_dbg = out["close"]
                logger.debug(
                    f"click_town match_all close found={len(close_results) > 0} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f} attempt={attempt}"
                )
                if close_results and attempt % 5 == 0:
                    logger.info("click_town press_esc close")
                    pyautogui.press("esc")
                    _post_click_cooldown(close_spec, step="click_town_press_esc_close")

            time.sleep(0.5)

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
                    pyautogui.press("space")
                    time.sleep(0.4)

                    frame2 = self._grabber.capture()
                    res2, dbg2 = self._matcher.match(frame2, spec)
                    logger.debug(
                        f"{step} verify_gone {name} found={res2.found} conf={dbg2.best_confidence:.3f} thr={dbg2.threshold:.2f} roi={dbg2.roi} ms={dbg2.duration_ms:.1f} attempt={verify_attempt+1}/3"
                    )
                    if not res2.found:
                        return
                continue

            if name != "town" and attempt % 20 == 0:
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
        icon = self._ctx.get("game_modes", "expeditionicon")
        for attempt in range(5):
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, icon)
            logger.debug(
                f"enter_mode match expeditionicon found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info("click expeditionicon")
                self._mouse.click(res.x, res.y, park=True)
                time.sleep(1.0)
                return True
            self._unstuck.run("expeditionicon_not_found")
            time.sleep(0.5)
        return False

    def _handle_out_of_tickets_exit(self) -> None:
        self._unstuck.run("out_of_tickets_exit")
        self._ensure_lobby()
