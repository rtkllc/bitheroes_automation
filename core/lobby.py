from typing import List, Tuple

import config
from core.context import AutomationContext
from core.frame_grabber import FrameGrabber
from core.logging import get_logger
from core.matcher import Matcher
from core.types import ElementSpec


logger = get_logger("lobby")


class LobbyDetector:
    def __init__(self, ctx: AutomationContext, grabber: FrameGrabber, matcher: Matcher):
        self._ctx = ctx
        self._grabber = grabber
        self._matcher = matcher

    def is_lobby(self) -> Tuple[bool, str]:
        frame = self._grabber.capture()

        requests = []

        fail_spec = self._ctx.maybe_get("common", "fail_title")
        if fail_spec is not None:
            requests.append(("fail", fail_spec, "one", 0))

        close_spec = self._ctx.maybe_get("common", "close")
        if close_spec is not None:
            requests.append(("close", close_spec, "one", 0))

        icon_specs: List[Tuple[str, ElementSpec]] = []
        for icon in config.WEEKLY_LOBBY_ICONS:
            icon_spec = self._ctx.maybe_get("game_modes", icon)
            if icon_spec is None:
                return False, f"missing_icon_spec:{icon}"
            icon_specs.append((icon, icon_spec))
            requests.append((icon, icon_spec, "one", 0))

        out = self._matcher.match_batch(frame, requests)

        fail_res, fail_dbg = out.get("fail", (None, None))
        if fail_res is not None and fail_res.found:
            return False, "fail_title_present"

        close_res, close_dbg = out.get("close", (None, None))
        if close_res is not None and close_res.found:
            return False, "close_present"

        for icon, _ in icon_specs:
            icon_res, icon_dbg = out[icon]
            if not icon_res.found:
                return False, f"icon_not_found:{icon}:{icon_dbg.best_confidence:.3f}"

        return True, "ok"
