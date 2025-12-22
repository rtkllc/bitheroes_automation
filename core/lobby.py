from typing import Tuple

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.logging import get_logger
from core.matcher import Matcher


logger = get_logger("lobby")


class LobbyDetector:
    def __init__(self, ctx: AutomationContext, grabber: FrameGrabber, matcher: Matcher):
        self._ctx = ctx
        self._grabber = grabber
        self._matcher = matcher

    def is_lobby(self) -> Tuple[bool, str]:
        frame = self._grabber.capture()

        fail_spec = self._ctx.maybe_get("common", "fail_title")
        if fail_spec is not None:
            res, dbg = self._matcher.match(frame, fail_spec)
            if res.found:
                return False, "fail_title_present"

        close_spec = self._ctx.maybe_get("common", "close")
        if close_spec is not None:
            res, dbg = self._matcher.match(frame, close_spec)
            if res.found:
                return False, "close_present"

        for icon in config.WEEKLY_LOBBY_ICONS:
            icon_spec = self._ctx.maybe_get("game_modes", icon)
            if icon_spec is None:
                return False, f"missing_icon_spec:{icon}"

            res, dbg = self._matcher.match(frame, icon_spec)
            if not res.found:
                return False, f"icon_not_found:{icon}:{dbg.best_confidence:.3f}"

        return True, "ok"
