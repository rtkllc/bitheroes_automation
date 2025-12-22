import os
import time

import cv2

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.logging import get_logger
from core.matcher import Matcher
from core.mouse_controller import MouseController


logger = get_logger("unstuck")


class Unstuck:
    def __init__(self, ctx: AutomationContext, grabber: FrameGrabber, matcher: Matcher, mouse: MouseController):
        self._ctx = ctx
        self._grabber = grabber
        self._matcher = matcher
        self._mouse = mouse

    def run(self, reason: str) -> None:
        logger.warning(f"unstuck_start reason={reason}")

        session_ts = time.strftime("%Y%m%d_%H%M%S")
        safe_reason = "".join(ch if (ch.isalnum() or ch in "_-.") else "_" for ch in reason)[:80]
        capture_dir = os.path.join("debug", "unstuck", f"{session_ts}_{safe_reason}")
        os.makedirs(capture_dir, exist_ok=True)

        center_x = self._ctx.game_zone.x + (self._ctx.game_zone.width // 2)
        center_y = self._ctx.game_zone.y + (self._ctx.game_zone.height // 2)

        for i in range(config.MAX_CLOSE_CLICKS):
            frame = self._grabber.capture()

            cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_frame.png"), frame)

            exit_spec = self._ctx.maybe_get("common", "exit_title")
            if exit_spec is not None:
                exit_res, exit_dbg = self._matcher.match(frame, exit_spec)
                logger.debug(
                    f"match exit_title found={exit_res.found} conf={exit_dbg.best_confidence:.3f} thr={exit_dbg.threshold:.2f} roi={exit_dbg.roi} ms={exit_dbg.duration_ms:.1f}"
                )
                if exit_res.found:
                    yes_spec = self._ctx.maybe_get("common", "yes")
                    if yes_spec is None:
                        logger.warning("exit_title found but missing common/yes element; capture it first")
                    else:
                        yes_res, yes_dbg = self._matcher.match(frame, yes_spec)
                        logger.debug(
                            f"match yes found={yes_res.found} conf={yes_dbg.best_confidence:.3f} thr={yes_dbg.threshold:.2f} roi={yes_dbg.roi} ms={yes_dbg.duration_ms:.1f}"
                        )
                        if yes_res.found and yes_res.x is not None and yes_res.y is not None:
                            logger.info("click yes")
                            self._mouse.click(yes_res.x, yes_res.y)
                            time.sleep(0.5)
                            frame_after = self._grabber.capture()
                            cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_after_yes.png"), frame_after)
                            continue

            fail_spec = self._ctx.maybe_get("common", "fail_title")
            if fail_spec is not None:
                fail_res, fail_dbg = self._matcher.match(frame, fail_spec)
                logger.debug(
                    f"match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f}"
                )
                if fail_res.found:
                    no_spec = self._ctx.get("common", "no")
                    no_res, no_dbg = self._matcher.match(frame, no_spec)
                    logger.debug(
                        f"match no found={no_res.found} conf={no_dbg.best_confidence:.3f} thr={no_dbg.threshold:.2f} roi={no_dbg.roi} ms={no_dbg.duration_ms:.1f}"
                    )
                    if no_res.found and no_res.x is not None and no_res.y is not None:
                        logger.info("click no")
                        self._mouse.click(no_res.x, no_res.y)
                        time.sleep(0.5)
                        frame_after = self._grabber.capture()
                        cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_after_no.png"), frame_after)
                        continue

            close_spec = self._ctx.maybe_get("common", "close")
            if close_spec is None:
                break

            close_results, close_dbg = self._matcher.match_all(frame, close_spec, max_results=2)
            logger.debug(
                f"match close found={len(close_results) > 0} conf={close_dbg.best_confidence:.3f} thr={close_dbg.threshold:.2f} roi={close_dbg.roi} ms={close_dbg.duration_ms:.1f}"
            )

            if close_results:
                best = min(
                    close_results,
                    key=lambda r: ((r.x - center_x) ** 2 + (r.y - center_y) ** 2) if (r.x is not None and r.y is not None) else float("inf"),
                )
                if best.x is not None and best.y is not None:
                    logger.info(f"click close attempt={i+1}/{config.MAX_CLOSE_CLICKS} x={best.x} y={best.y} conf={best.confidence:.3f} candidates={len(close_results)}")
                    self._mouse.click(best.x, best.y)
                    time.sleep(0.5)
                    frame_after = self._grabber.capture()
                    cv2.imwrite(os.path.join(capture_dir, f"{i:02d}_after_close.png"), frame_after)
                    continue
                time.sleep(0.5)
                continue

            all_icons_found = True
            for icon in config.WEEKLY_LOBBY_ICONS:
                icon_spec = self._ctx.maybe_get("game_modes", icon)
                if icon_spec is None:
                    all_icons_found = False
                    break

                icon_res, icon_dbg = self._matcher.match(frame, icon_spec)
                if not icon_res.found:
                    all_icons_found = False
                    break

            if all_icons_found:
                break

            time.sleep(0.5)
            continue

        logger.warning("unstuck_done")
