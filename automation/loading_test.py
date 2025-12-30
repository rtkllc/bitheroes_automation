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


logger = get_logger("loading_test")


class LoadingTestMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx
        self._mouse = MouseController(ctx.game_zone)
        self._grabber = FrameGrabber(ctx.game_zone)
        self._templates = TemplateStore()
        self._matcher = Matcher(ctx.game_zone, self._templates)
        self._unstuck = Unstuck(ctx, self._grabber, self._matcher, self._mouse)
        self._lobby = LobbyDetector(ctx, self._grabber, self._matcher)

    def run(self) -> bool:
        logger.info("loading_test_start")

        loading_spec = self._ctx.get("hero_switch", "loading")
        server_data_spec = self._ctx.get("hero_switch", "getting_server_data")
        reconnect_spec = self._ctx.get("hero_switch", "reconnect")
        fail_spec = self._ctx.maybe_get("common", "fail_title")

        start = time.time()
        attempt = 0
        stable_lobby = 0
        reconnect_clicks = 0

        while time.time() - start < config.HERO_SWITCH_LOADING_MAX_SECONDS:
            attempt += 1
            frame = self._grabber.capture()

            requests = [
                ("loading", loading_spec, "one", 0),
                ("server", server_data_spec, "one", 0),
                ("reconnect", reconnect_spec, "one", 0),
            ]
            if fail_spec is not None:
                requests.append(("fail", fail_spec, "one", 0))

            out = self._matcher.match_batch(frame, requests)

            loading_res, loading_dbg = out["loading"]
            logger.debug(
                f"loading_test match loading found={loading_res.found} conf={loading_dbg.best_confidence:.3f} thr={loading_dbg.threshold:.2f} roi={loading_dbg.roi} ms={loading_dbg.duration_ms:.1f} attempt={attempt}"
            )

            server_res, server_dbg = out["server"]
            logger.debug(
                f"loading_test match getting_server_data found={server_res.found} conf={server_dbg.best_confidence:.3f} thr={server_dbg.threshold:.2f} roi={server_dbg.roi} ms={server_dbg.duration_ms:.1f} attempt={attempt}"
            )

            reconnect_res, reconnect_dbg = out["reconnect"]
            logger.debug(
                f"loading_test match reconnect found={reconnect_res.found} conf={reconnect_dbg.best_confidence:.3f} thr={reconnect_dbg.threshold:.2f} roi={reconnect_dbg.roi} ms={reconnect_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fail_found = False
            if fail_spec is not None:
                fail_res, fail_dbg = out["fail"]
                fail_found = fail_res.found
                logger.debug(
                    f"loading_test match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f} attempt={attempt}"
                )

            if fail_found:
                if reconnect_res.found and reconnect_res.x is not None and reconnect_res.y is not None:
                    reconnect_clicks += 1
                    logger.warning(
                        f"loading_test_disconnect click_reconnect x={reconnect_res.x} y={reconnect_res.y} conf={reconnect_res.confidence:.3f} clicks={reconnect_clicks}"
                    )
                    self._mouse.click(reconnect_res.x, reconnect_res.y)
                    time.sleep(config.HERO_SWITCH_RECONNECT_WAIT_SECONDS)
                    stable_lobby = 0
                    continue

                logger.warning("loading_test_disconnect reconnect_not_found")
                self._unstuck.soft_close_once(frame, "loading_fail_no_reconnect")
                time.sleep(config.HERO_SWITCH_LOADING_CHECK_INTERVAL_SECONDS)
                continue

            ok, reason = self._lobby.is_lobby()
            logger.debug(
                f"loading_test lobby_check ok={ok} reason={reason} stable={stable_lobby}/{config.HERO_SWITCH_LOBBY_STABLE_REQUIRED}"
            )
            if ok and (not loading_res.found) and (not server_res.found):
                stable_lobby += 1
                if stable_lobby >= config.HERO_SWITCH_LOBBY_STABLE_REQUIRED:
                    logger.info("loading_test_done")
                    return True
            else:
                stable_lobby = 0

            time.sleep(config.HERO_SWITCH_LOADING_CHECK_INTERVAL_SECONDS)

        logger.warning("loading_test_timeout")
        return False
