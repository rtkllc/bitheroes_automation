import os
import time

import cv2
import pyautogui

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController
from core.notifications import get_notifier


logger = get_logger("unstuck")


class Unstuck:
    def __init__(self, ctx: AutomationContext, grabber: FrameGrabber, matcher: Matcher, mouse: MouseController):
        self._ctx = ctx
        self._grabber = grabber
        self._matcher = matcher
        self._mouse = mouse

    def _post_click_cooldown(self, spec, step: str) -> None:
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

    def soft_close_once(self, frame, reason: str) -> bool:
        requests = []
        exit_spec = self._ctx.maybe_get("common", "exit_title")
        fail_spec = self._ctx.maybe_get("common", "fail_title")
        close_spec = self._ctx.maybe_get("common", "close")

        if exit_spec is not None:
            requests.append(("exit", exit_spec, "one", 0))
        if fail_spec is not None:
            requests.append(("fail", fail_spec, "one", 0))
        if close_spec is not None:
            requests.append(("close", close_spec, "one", 0))

        if not requests:
            return False

        out = self._matcher.match_batch(frame, requests)

        exit_res, exit_dbg = out.get("exit", (None, None))
        if exit_res is not None and exit_res.found:
            logger.debug(
                f"soft_close_once match exit_title found={exit_res.found} conf={exit_dbg.best_confidence:.3f} thr={exit_dbg.threshold:.2f} roi={exit_dbg.roi} ms={exit_dbg.duration_ms:.1f} reason={reason}"
            )
            logger.info("soft_close_once press_space exit_title")
            pyautogui.press("space")
            self._post_click_cooldown(exit_spec, step="soft_close_once_press_space")
            return True

        fail_res, fail_dbg = out.get("fail", (None, None))
        if fail_res is not None and fail_res.found:
            logger.debug(
                f"soft_close_once match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f} reason={reason}"
            )
            logger.info("soft_close_once press_esc fail_title")
            pyautogui.press("esc")
            self._post_click_cooldown(fail_spec, step="soft_close_once_press_esc")
            return True

        if close_spec is None:
            return False

        close_res, close_dbg = out.get("close", (None, None))
        if close_res is not None:
            logger.debug(
                f"soft_close_once match close found={close_res.found} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f} reason={reason}"
            )
            if close_res.found:
                logger.info("soft_close_once press_esc close")
                pyautogui.press("esc")
                self._post_click_cooldown(close_spec, step="soft_close_once_press_esc")
                return True

        return False

    def soft_close(self, reason: str) -> bool:
        logger.warning(f"soft_close_start reason={reason}")

        did_something = False

        for i in range(config.MAX_CLOSE_CLICKS):
            frame = self._grabber.capture()

            if self.soft_close_once(frame, reason):
                did_something = True
                time.sleep(0.5)
                continue

            break

        logger.warning(f"soft_close_done did_something={did_something}")
        return did_something

    def run(self, reason: str) -> None:
        logger.warning(f"unstuck_start reason={reason}")

        # Send notification when automation gets stuck
        notifier = get_notifier()
        notifier.notify_stuck("automation", reason)

        # Use specific out of tickets exit flow if this is an out_of_tickets_exit case
        if "out_of_tickets_exit" in reason:
            self._handle_out_of_tickets_exit()
            return

        session_ts = time.strftime("%Y%m%d_%H%M%S")
        safe_reason = "".join(ch if (ch.isalnum() or ch in "_-.") else "_" for ch in reason)[:80]
        capture_dir = os.path.join("debug", "unstuck", f"{session_ts}_{safe_reason}")
        os.makedirs(capture_dir, exist_ok=True)

        for i in range(config.MAX_CLOSE_CLICKS):
            frame = self._grabber.capture()

            cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_frame.png"), frame)

            requests = []
            exit_spec = self._ctx.maybe_get("common", "exit_title")
            fail_spec = self._ctx.maybe_get("common", "fail_title")
            close_spec = self._ctx.maybe_get("common", "close")

            if exit_spec is not None:
                requests.append(("exit", exit_spec, "one", 0))
            if fail_spec is not None:
                requests.append(("fail", fail_spec, "one", 0))
            if close_spec is not None:
                requests.append(("close", close_spec, "one", 0))

            if not requests:
                break

            out = self._matcher.match_batch(frame, requests)

            exit_res, exit_dbg = out.get("exit", (None, None))
            if exit_res is not None and exit_res.found:
                logger.debug(
                    f"match exit_title found={exit_res.found} conf={exit_dbg.best_confidence:.3f} thr={exit_dbg.threshold:.2f} roi={exit_dbg.roi} ms={exit_dbg.duration_ms:.1f}"
                )
                logger.info("press_space exit_title")
                pyautogui.press("space")
                self._post_click_cooldown(exit_spec, step="unstuck_press_space")
                frame_after = self._grabber.capture()
                cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_after_space.png"), frame_after)
                continue

            fail_res, fail_dbg = out.get("fail", (None, None))
            if fail_res is not None and fail_res.found:
                logger.debug(
                    f"match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f}"
                )
                logger.info("press_esc fail_title")
                pyautogui.press("esc")
                self._post_click_cooldown(fail_spec, step="unstuck_press_esc")
                frame_after = self._grabber.capture()
                cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_after_esc.png"), frame_after)
                continue

            if close_spec is None:
                break

            close_res, close_dbg = out.get("close", (None, None))
            if close_res is not None:
                logger.debug(
                    f"match close found={close_res.found} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f}"
                )
                if close_res.found:
                    logger.info(f"press_esc close attempt={i+1}/{config.MAX_CLOSE_CLICKS}")
                    pyautogui.press("esc")
                    self._post_click_cooldown(close_spec, step="unstuck_press_esc")
                    frame_after = self._grabber.capture()
                    cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_after_esc.png"), frame_after)
                    continue

            break

        logger.warning("unstuck_done")

    def _handle_out_of_tickets_exit(self) -> None:
        logger.warning("unstuck_handle_out_of_tickets_exit_start")
        
        session_ts = time.strftime("%Y%m%d_%H%M%S")
        capture_dir = os.path.join("debug", "unstuck", f"{session_ts}_out_of_tickets_exit")
        os.makedirs(capture_dir, exist_ok=True)

        play_spec = self._ctx.maybe_get("common", "play")
        
        # Step 3-4: Exit game mode by pressing ESC while play button is present
        logger.info("unstuck_step3_exit_game_mode_press_esc")
        pyautogui.press("esc")
        time.sleep(1.0)
        
        # Step 4: Keep pressing ESC while play button is present
        for i in range(config.MAX_CLOSE_CLICKS):
            frame = self._grabber.capture()
            cv2.imwrite(os.path.join(capture_dir, f"exit_mode_{i:02d}_frame.png"), frame)
            
            if play_spec is None:
                logger.debug("unstuck_play_spec_not_available")
                break
                
            play_res, play_dbg = self._matcher.match(frame, play_spec)
            logger.debug(
                f"unstuck_exit_mode match play found={play_res.found} conf={play_dbg.best_confidence:.3f} thr={play_dbg.threshold:.2f} roi={play_dbg.roi} ms={play_dbg.duration_ms:.1f} attempt={i+1}"
            )
            
            if play_res.found:
                logger.info(f"unstuck_exit_mode play_found_press_esc attempt={i+1}/{config.MAX_CLOSE_CLICKS}")
                pyautogui.press("esc")
                self._post_click_cooldown(play_spec, step="unstuck_exit_mode_press_esc")
                time.sleep(0.5)
                continue
            else:
                logger.debug("unstuck_exit_mode play_not_found_game_mode_exited")
                break
        
        # Step 5: Verify clean lobby - all icons present and play button not present
        logger.info("unstuck_step5_verify_clean_lobby")
        for i in range(config.MAX_CLOSE_CLICKS):
            frame = self._grabber.capture()
            cv2.imwrite(os.path.join(capture_dir, f"verify_lobby_{i:02d}_frame.png"), frame)
            
            requests = []
            if play_spec is not None:
                requests.append(("play", play_spec, "one", 0))
            
            icon_specs = []
            for icon in config.WEEKLY_LOBBY_ICONS:
                icon_spec = self._ctx.maybe_get("game_modes", icon)
                icon_specs.append((icon, icon_spec))
                if icon_spec is not None:
                    requests.append((icon, icon_spec, "one", 0))
            
            if not requests:
                break
            
            out = self._matcher.match_batch(frame, requests)
            
            # Check if play button is present (should not be present in clean lobby)
            play_res, play_dbg = out.get("play", (None, None))
            if play_res is not None and play_res.found:
                logger.debug(f"unstuck_verify_lobby play_present conf={play_dbg.best_confidence:.3f}")
                logger.info("unstuck_verify_lobby play_found_press_esc_to_exit_mode")
                pyautogui.press("esc")
                time.sleep(0.5)
                continue
            
            # Check if all icons are found
            all_icons_found = True
            for icon, _ in icon_specs:
                icon_res, icon_dbg = out.get(icon, (None, None))
                if icon_res is None or not icon_res.found:
                    all_icons_found = False
                    logger.debug(f"unstuck_verify_lobby icon_not_found: {icon} conf={icon_dbg.best_confidence if icon_dbg else 0:.3f}")
                    break
            
            if all_icons_found:
                logger.debug("unstuck_verify_lobby clean: all icons found and play not present")
                break
            
            time.sleep(0.5)
        
        logger.warning("unstuck_handle_out_of_tickets_exit_done")
