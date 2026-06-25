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


logger = get_logger("pvp")


class PVPMode:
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
            status = self._advance_until_town()
            if status == "out_of_tickets":
                logger.info("out_of_tickets")
                self._handle_out_of_tickets_exit()
                break
            if status != "town":
                self._unstuck.run("cycle_failed")
                if not self._ensure_lobby():
                    return False
                if not self._enter_mode():
                    return False
                continue

            runs += 1
            logger.info(f"run_complete runs={runs}")
            time.sleep(0.5)

        logger.info(f"mode_end runs={runs}")
        return True

    def _advance_until_town(self) -> str:
        play_spec = self._ctx.get("pvp", "play")
        fight_spec = self._ctx.get("pvp", "fight")
        accept_spec = self._ctx.get("common", "accept")
        town_spec = self._ctx.get("common", "town")

        fail_spec = self._ctx.maybe_get("common", "fail_title")
        close_spec = self._ctx.maybe_get("common", "close")

        center_x = self._ctx.game_zone.x + (self._ctx.game_zone.width // 2)
        center_y = self._ctx.game_zone.y + (self._ctx.game_zone.height // 2)

        start = time.time()
        attempt = 0
        last_action = ""
        last_action_ts = 0.0
        no_core_streak = 0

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

        while time.time() - start < 120:
            attempt += 1
            frame = self._grabber.capture()

            requests = [
                ("play", play_spec, "one", 0),
                ("accept", accept_spec, "one", 0),
                ("fight", fight_spec, "all", 6),
                ("town", town_spec, "one", 0),
            ]
            if fail_spec is not None:
                requests.append(("fail", fail_spec, "one", 0))
            if close_spec is not None:
                requests.append(("close", close_spec, "all", 2))

            out = self._matcher.match_batch(frame, requests)

            play_res, play_dbg = out["play"]
            logger.debug(
                f"prebattle match play found={play_res.found} conf={play_dbg.best_confidence:.3f} thr={play_dbg.threshold:.2f} roi={play_dbg.roi} ms={play_dbg.duration_ms:.1f} attempt={attempt}"
            )

            accept_res, accept_dbg = out["accept"]
            logger.debug(
                f"prebattle match accept found={accept_res.found} conf={accept_dbg.best_confidence:.3f} thr={accept_dbg.threshold:.2f} roi={accept_dbg.roi} ms={accept_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fight_results, fight_dbg = out["fight"]
            logger.debug(
                f"prebattle match_all fight found={len(fight_results) > 0} conf={fight_dbg.best_confidence:.3f} thr={fight_dbg.threshold:.2f} roi={fight_dbg.roi} ms={fight_dbg.duration_ms:.1f} attempt={attempt}"
            )

            town_res, town_dbg = out["town"]
            logger.debug(
                f"cycle match town found={town_res.found} conf={town_dbg.best_confidence:.3f} thr={town_dbg.threshold:.2f} roi={town_dbg.roi} ms={town_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fail_found = False
            if fail_spec is not None:
                fail_res, fail_dbg = out["fail"]
                fail_found = fail_res.found
                logger.debug(
                    f"prebattle match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f}"
                )

            now = time.time()

            core_found = town_res.found or accept_res.found or bool(fight_results) or play_res.found or fail_found

            if core_found:
                no_core_streak = 0
            else:
                no_core_streak += 1

            if fail_found:
                logger.info("prebattle press_esc (out_of_tickets)")
                pyautogui.press("esc")
                _post_click_cooldown(fail_spec, step="prebattle_press_esc")
                return "out_of_tickets"

            if town_res.found and town_res.x is not None and town_res.y is not None:
                if last_action == "town" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("cycle press_space town")
                pyautogui.press("space")
                last_action = "town"
                last_action_ts = now
                _post_click_cooldown(town_spec, step="cycle_click_town")
                return "town"

            if accept_res.found and accept_res.x is not None and accept_res.y is not None:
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

            if fight_results:
                valid = [r for r in fight_results if (r.x is not None and r.y is not None)]
                if valid:
                    best = max(valid, key=lambda r: r.y)
                    if best.x is not None and best.y is not None:
                        if last_action == "fight" and now - last_action_ts < 0.35:
                            time.sleep(0.1)
                            continue
                        logger.info(
                            f"prebattle click fight x={best.x} y={best.y} conf={best.confidence:.3f} candidates={len(valid)}"
                        )
                        self._mouse.click(best.x, best.y, park=True)
                        last_action = "fight"
                        last_action_ts = now
                        _post_click_cooldown(fight_spec, step="prebattle_click_fight")
                        continue

            if play_res.found and play_res.x is not None and play_res.y is not None:
                if last_action == "play" and now - last_action_ts < 0.35:
                    time.sleep(0.1)
                    continue
                logger.info("prebattle press_space play")
                pyautogui.press("space")
                last_action = "play"
                last_action_ts = now
                _post_click_cooldown(play_spec, step="prebattle_click_play")
                continue

            if not core_found and no_core_streak >= config.BATCH_MATCH_NO_CORE_STREAK_BEFORE_FALLBACK:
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
                        _post_click_cooldown(close_spec, step="prebattle_press_esc_close")
                        continue

            time.sleep(config.BATCH_MATCH_FRAME_SLEEP_SECONDS)

        return "failed"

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
        icon = self._ctx.get("game_modes", "pvpicon")
        for attempt in range(5):
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, icon)
            logger.debug(
                f"enter_mode match pvpicon found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info("click pvpicon")
                self._mouse.click(res.x, res.y, park=True)
                time.sleep(1.0)
                return True
            self._unstuck.run("pvpicon_not_found")
            time.sleep(0.5)
        return False

    def _handle_out_of_tickets_exit(self) -> None:
        self._unstuck.run("out_of_tickets_exit")
        self._ensure_lobby()
