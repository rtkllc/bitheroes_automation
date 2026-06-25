import os
import time
from typing import Optional

import cv2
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


logger = get_logger("hero_switch")


class HeroSwitchMode:
    def __init__(self, ctx: AutomationContext):
        self._ctx = ctx
        self._mouse = MouseController(ctx.game_zone)
        self._grabber = FrameGrabber(ctx.game_zone)
        self._templates = TemplateStore()
        self._matcher = Matcher(ctx.game_zone, self._templates)
        self._unstuck = Unstuck(ctx, self._grabber, self._matcher, self._mouse)
        self._lobby = LobbyDetector(ctx, self._grabber, self._matcher)
        self._debug_capture_dir: Optional[str] = None

    def _start_debug_capture_session(self, step: str, current_idx: int, target_idx: int, attempt: int) -> str:
        session_ts = time.strftime("%Y%m%d_%H%M%S")
        capture_dir = os.path.join(
            "debug",
            "hero_switch",
            f"{session_ts}_{step}_cur{current_idx}_tgt{target_idx}_attempt{attempt}",
        )
        os.makedirs(capture_dir, exist_ok=True)
        logger.info(f"hero_switch_debug_capture_session dir={capture_dir}")
        return capture_dir

    def _capture_debug_frame(self, frame, label: str) -> Optional[str]:
        if self._debug_capture_dir is None:
            return None

        ts_ms = int(time.time() * 1000)
        safe_label = "".join(ch if (ch.isalnum() or ch in "_-.") else "_" for ch in label)[:80]
        path = os.path.join(self._debug_capture_dir, f"{ts_ms}_{safe_label}.png")
        cv2.imwrite(path, frame)
        logger.info(f"hero_switch_debug_capture_saved path={path}")
        return path

    def _match_any_hero_title_on_frame(self, frame) -> tuple[bool, Optional[int], float]:
        order = list(config.HERO_SWITCH_ORDER)

        requests = []
        for idx in order:
            spec = self._ctx.get("hero_switch", f"hero_{idx}_title")
            requests.append((f"hero_{idx}_title", spec, "one", 0))

        out = self._matcher.match_batch(frame, requests)

        best_idx: Optional[int] = None
        best_conf = -1.0

        for idx in order:
            key = f"hero_{idx}_title"
            res, dbg = out[key]
            if res.found and dbg.best_confidence > best_conf:
                best_conf = dbg.best_confidence
                best_idx = idx

        if best_idx is None:
            return False, None, best_conf

        return True, best_idx, best_conf

    def _verify_hero_profile_open_stable(
        self,
        checks: int = 5,
        icon_expected_missing: bool = False,
    ) -> tuple[bool, bool, Optional[int], float]:
        icon_spec = self._ctx.maybe_get("hero_switch", "hero_small_icon")
        opened_by_title = False
        best_idx: Optional[int] = None
        best_conf = -1.0

        for i in range(checks):
            frame = self._grabber.capture()

            title_found, title_idx, title_conf = self._match_any_hero_title_on_frame(frame)
            if title_found:
                opened_by_title = True
                best_idx = title_idx
                best_conf = title_conf

            icon_found: Optional[bool] = None
            icon_conf: Optional[float] = None
            if icon_spec is not None:
                icon_res, icon_dbg = self._matcher.match(frame, icon_spec)
                icon_found = icon_res.found
                icon_conf = icon_dbg.best_confidence

            profile_open = title_found
            if (not title_found) and (icon_spec is not None) and icon_expected_missing:
                profile_open = icon_found is False

            inconsistent = (
                title_found
                and (icon_spec is not None)
                and icon_expected_missing
                and (icon_found is True)
            )

            logger.debug(
                f"hero_profile_check open={profile_open} title_found={title_found} title_idx={title_idx} title_conf={title_conf:.3f} icon_expected_missing={icon_expected_missing} icon_found={icon_found} icon_conf={(icon_conf if icon_conf is not None else -1.0):.3f} inconsistent={inconsistent} check={i+1}/{checks}"
            )

            if (not profile_open) or inconsistent:
                return False, False, None, -1.0

            time.sleep(0.2)

        return True, opened_by_title, best_idx, best_conf

    def run(self) -> bool:
        logger.info("hero_switch_start")

        if not self._ensure_lobby():
            return False

        if not self._open_hero_profile():
            return False

        current_idx = self._detect_current_hero_idx(timeout_s=config.HERO_SWITCH_OPEN_PROFILE_TIMEOUT_SECONDS)
        if current_idx is None:
            logger.warning("hero_switch_current_hero_not_detected")
            return False

        next_idx = self._next_hero_idx(current_idx)
        logger.info(f"hero_switch_current={current_idx} next={next_idx}")

        if not self._open_hero_selector():
            return False

        if not self._select_hero_on_selector(current_idx=current_idx, target_idx=next_idx):
            return False

        if not self._click_confirm():
            return False

        if not self._monitor_loading_after_confirm():
            return False

        logger.info("hero_switch_clicked_confirm")
        return True

    def _monitor_loading_after_confirm(self) -> bool:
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
                f"loading_monitor match loading found={loading_res.found} conf={loading_dbg.best_confidence:.3f} thr={loading_dbg.threshold:.2f} roi={loading_dbg.roi} ms={loading_dbg.duration_ms:.1f} attempt={attempt}"
            )

            server_res, server_dbg = out["server"]
            logger.debug(
                f"loading_monitor match getting_server_data found={server_res.found} conf={server_dbg.best_confidence:.3f} thr={server_dbg.threshold:.2f} roi={server_dbg.roi} ms={server_dbg.duration_ms:.1f} attempt={attempt}"
            )

            reconnect_res, reconnect_dbg = out["reconnect"]
            logger.debug(
                f"loading_monitor match reconnect found={reconnect_res.found} conf={reconnect_dbg.best_confidence:.3f} thr={reconnect_dbg.threshold:.2f} roi={reconnect_dbg.roi} ms={reconnect_dbg.duration_ms:.1f} attempt={attempt}"
            )

            fail_found = False
            if fail_spec is not None:
                fail_res, fail_dbg = out["fail"]
                fail_found = fail_res.found
                logger.debug(
                    f"loading_monitor match fail_title found={fail_res.found} conf={fail_dbg.best_confidence:.3f} thr={fail_dbg.threshold:.2f} roi={fail_dbg.roi} ms={fail_dbg.duration_ms:.1f} attempt={attempt}"
                )

            if fail_found:
                if reconnect_res.found and reconnect_res.x is not None and reconnect_res.y is not None:
                    reconnect_clicks += 1
                    logger.warning(
                        f"loading_monitor_disconnect click_reconnect x={reconnect_res.x} y={reconnect_res.y} conf={reconnect_res.confidence:.3f} clicks={reconnect_clicks}"
                    )
                    self._mouse.click(reconnect_res.x, reconnect_res.y)
                    time.sleep(config.HERO_SWITCH_RECONNECT_WAIT_SECONDS)
                    stable_lobby = 0
                    continue

                logger.warning("loading_monitor_disconnect reconnect_not_found")
                self._unstuck.soft_close_once(frame, "loading_fail_no_reconnect")
                time.sleep(config.HERO_SWITCH_LOADING_CHECK_INTERVAL_SECONDS)
                continue

            ok, reason = self._lobby.is_lobby()
            logger.debug(
                f"loading_monitor lobby_check ok={ok} reason={reason} stable={stable_lobby}/{config.HERO_SWITCH_LOBBY_STABLE_REQUIRED}"
            )
            if ok and (not loading_res.found) and (not server_res.found):
                stable_lobby += 1
                if stable_lobby >= config.HERO_SWITCH_LOBBY_STABLE_REQUIRED:
                    logger.info("loading_monitor_done")
                    return True
            else:
                stable_lobby = 0

            time.sleep(config.HERO_SWITCH_LOADING_CHECK_INTERVAL_SECONDS)

        logger.warning("loading_monitor_timeout")
        return False

    def _ensure_lobby(self) -> bool:
        for attempt in range(5):
            ok, reason = self._lobby.is_lobby()
            logger.info(f"lobby_check ok={ok} reason={reason} attempt={attempt+1}/5")
            if ok:
                return True
            self._unstuck.run(f"lobby_not_clean:{reason}")
            time.sleep(0.5)
        return False

    def _hero_frame_click_point(self) -> tuple[int, int]:
        x = self._ctx.game_zone.x + config.HERO_FRAME_PADDING + (config.HERO_FRAME_SIZE // 2)
        y = self._ctx.game_zone.y + self._ctx.game_zone.height - config.HERO_FRAME_PADDING - (config.HERO_FRAME_SIZE // 2)
        return x, y

    def _open_hero_profile(self) -> bool:
        logger.info("hero_switch_open_profile")
        x, y = self._hero_frame_click_point()
        verify_timeout_s = min(2.0, config.HERO_SWITCH_OPEN_PROFILE_TIMEOUT_SECONDS)

        icon_spec = self._ctx.maybe_get("hero_switch", "hero_small_icon")

        for click_attempt in range(3):
            logger.info(f"open_profile click hero_frame x={x} y={y} attempt={click_attempt+1}/3")

            baseline_icon_found = False
            if icon_spec is not None:
                pre = self._grabber.capture()
                pre_icon_res, pre_icon_dbg = self._matcher.match(pre, icon_spec)
                baseline_icon_found = pre_icon_res.found
                logger.debug(
                    f"open_profile baseline_icon found={pre_icon_res.found} conf={pre_icon_dbg.best_confidence:.3f} thr={pre_icon_dbg.threshold:.2f} roi={pre_icon_dbg.roi}"
                )

            self._mouse.click(x, y)
            time.sleep(0.4)

            start = time.time()
            verify_attempt = 0
            while time.time() - start < verify_timeout_s:
                verify_attempt += 1
                opened, opened_by_title, idx, conf = self._verify_hero_profile_open_stable(
                    checks=5,
                    icon_expected_missing=baseline_icon_found,
                )
                logger.debug(
                    f"open_profile verify_present opened={opened} by_title={opened_by_title} idx={idx} conf={conf:.3f} attempt={verify_attempt}"
                )
                if opened:
                    logger.info(
                        f"open_profile_verified by={'title' if opened_by_title else 'icon'} idx={idx} conf={conf:.3f}"
                    )
                    time.sleep(0.4)
                    return True

        logger.warning("open_profile_verify_timeout")
        return False

    def _detect_current_hero_idx(self, timeout_s: float) -> Optional[int]:
        start = time.time()
        attempt = 0

        order = list(config.HERO_SWITCH_ORDER)

        while time.time() - start < timeout_s:
            attempt += 1
            frame = self._grabber.capture()

            requests = []
            for idx in order:
                spec = self._ctx.get("hero_switch", f"hero_{idx}_title")
                requests.append((f"hero_{idx}_title", spec, "one", 0))

            out = self._matcher.match_batch(frame, requests)

            best_idx: Optional[int] = None
            best_conf = -1.0

            for idx in order:
                key = f"hero_{idx}_title"
                res, dbg = out[key]
                logger.debug(
                    f"detect_current_hero match hero_{idx}_title found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f} attempt={attempt}"
                )
                if res.found and dbg.best_confidence > best_conf:
                    best_conf = dbg.best_confidence
                    best_idx = idx

            if best_idx is not None:
                logger.info(f"detect_current_hero_ok idx={best_idx} conf={best_conf:.3f}")
                return best_idx

            if attempt % 10 == 0:
                self._unstuck.soft_close_once(frame, "hero_title_not_found")

            time.sleep(0.2)

        logger.warning(f"detect_current_hero_timeout timeout_s={timeout_s}")
        return None

    def _next_hero_idx(self, current_idx: int) -> int:
        order = list(config.HERO_SWITCH_ORDER)
        pos = order.index(current_idx)
        next_pos = (pos + 1) % len(order)
        return int(order[next_pos])

    def _open_hero_selector(self) -> bool:
        logger.info("hero_switch_open_selector")
        menu_spec = self._ctx.get("hero_switch", "hero_menu")
        title_spec = self._ctx.get("hero_switch", "your_heroes_title")
        icon_spec = self._ctx.maybe_get("hero_switch", "hero_small_icon")
        menu_clicks = 0

        if self._debug_capture_dir is not None:
            self._capture_debug_frame(self._grabber.capture(), label="open_selector_00_enter")

        start = time.time()
        attempt = 0

        while time.time() - start < config.HERO_SWITCH_OPEN_SELECTOR_TIMEOUT_SECONDS:
            attempt += 1
            frame = self._grabber.capture()

            if attempt == 1 and self._debug_capture_dir is not None:
                self._capture_debug_frame(frame, label="open_selector_01_first_attempt")

            hero_title_found, hero_title_idx, hero_title_conf = self._match_any_hero_title_on_frame(frame)
            logger.debug(
                f"open_selector guard hero_title found={hero_title_found} idx={hero_title_idx} conf={hero_title_conf:.3f} attempt={attempt}"
            )

            if not hero_title_found:
                x, y = self._hero_frame_click_point()
                logger.warning(f"open_selector_profile_closed click hero_frame x={x} y={y} attempt={attempt}")

                baseline_icon_found = False
                if icon_spec is not None:
                    pre_icon_res, pre_icon_dbg = self._matcher.match(frame, icon_spec)
                    baseline_icon_found = pre_icon_res.found
                    logger.debug(
                        f"open_selector baseline_icon found={pre_icon_res.found} conf={pre_icon_dbg.best_confidence:.3f} thr={pre_icon_dbg.threshold:.2f} roi={pre_icon_dbg.roi} attempt={attempt}"
                    )

                if self._debug_capture_dir is not None:
                    self._capture_debug_frame(frame, label=f"open_selector_before_click_hero_frame_attempt{attempt}")
                self._mouse.click(x, y)
                time.sleep(0.4)
                if self._debug_capture_dir is not None:
                    self._capture_debug_frame(self._grabber.capture(), label=f"open_selector_after_click_hero_frame_attempt{attempt}")

                opened, opened_by_title, idx, conf = self._verify_hero_profile_open_stable(
                    checks=5,
                    icon_expected_missing=baseline_icon_found,
                )
                logger.debug(
                    f"open_selector post_hero_frame_click opened={opened} by_title={opened_by_title} idx={idx} conf={conf:.3f} attempt={attempt}"
                )
                if not opened:
                    time.sleep(0.2)
                    continue
                frame = self._grabber.capture()

            title_res, title_dbg = self._matcher.match(frame, title_spec)
            logger.debug(
                f"open_selector match your_heroes_title found={title_res.found} conf={title_dbg.best_confidence:.3f} thr={title_dbg.threshold:.2f} roi={title_dbg.roi} ms={title_dbg.duration_ms:.1f} attempt={attempt}"
            )
            if title_res.found:
                time.sleep(config.HERO_SWITCH_SELECTOR_SETTLE_SECONDS)
                return True

            res, dbg = self._matcher.match(frame, menu_spec)
            logger.debug(
                f"open_selector match hero_menu found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f} attempt={attempt}"
            )
            if res.found and res.x is not None and res.y is not None:
                menu_clicks += 1
                if menu_clicks > 3:
                    logger.warning(f"open_selector_menu_click_limit_reached clicks={menu_clicks}")
                    return False
                logger.info(f"open_selector click hero_menu x={res.x} y={res.y} conf={res.confidence:.3f}")
                if self._debug_capture_dir is not None:
                    self._capture_debug_frame(frame, label=f"open_selector_before_click_hero_menu_attempt{attempt}")
                self._mouse.click(res.x, res.y)
                if self._debug_capture_dir is not None:
                    self._capture_debug_frame(self._grabber.capture(), label=f"open_selector_after_click_hero_menu_attempt{attempt}")

                verify_start = time.time()
                verify_attempt = 0
                while time.time() - verify_start < 3.0:
                    verify_attempt += 1
                    post = self._grabber.capture()

                    post_title_res, post_title_dbg = self._matcher.match(post, title_spec)
                    logger.debug(
                        f"open_selector post_click verify_present your_heroes_title found={post_title_res.found} conf={post_title_dbg.best_confidence:.3f} thr={post_title_dbg.threshold:.2f} roi={post_title_dbg.roi} ms={post_title_dbg.duration_ms:.1f} attempt={verify_attempt}"
                    )

                    post_menu_res, post_menu_dbg = self._matcher.match(post, menu_spec)
                    logger.debug(
                        f"open_selector post_click verify_gone hero_menu found={post_menu_res.found} conf={post_menu_dbg.best_confidence:.3f} thr={post_menu_dbg.threshold:.2f} roi={post_menu_dbg.roi} ms={post_menu_dbg.duration_ms:.1f} attempt={verify_attempt}"
                    )

                    if post_title_res.found:
                        time.sleep(config.HERO_SWITCH_SELECTOR_SETTLE_SECONDS)
                        return True

                    time.sleep(0.2)

                logger.warning("open_selector post_click_verify_timeout")
                continue

            if attempt % 10 == 0:
                self._unstuck.soft_close_once(frame, "hero_menu_not_found")
            time.sleep(0.2)

        logger.warning("hero_switch_open_selector_timeout")
        if self._debug_capture_dir is not None:
            self._capture_debug_frame(self._grabber.capture(), label="open_selector_timeout")
        return False

    def _select_hero_on_selector(self, current_idx: int, target_idx: int) -> bool:
        title_spec = self._ctx.get("hero_switch", "your_heroes_title")
        target_spec = self._ctx.get("hero_switch", f"hero_{target_idx}_name")
        knob_spec = self._ctx.get("hero_switch", "scroll_knob")
        confirm_spec = self._ctx.get("hero_switch", "confirm")

        # Determine scroll direction (wrap case scrolls left)
        order = list(config.HERO_SWITCH_ORDER)
        current_pos = order.index(current_idx)
        next_pos = (current_pos + 1) % len(order)
        direction = -1 if next_pos == 0 and current_pos == (len(order) - 1) else 1

        start = time.time()
        attempt = 0
        drags = 0
        guard_misses = 0

        while time.time() - start < config.HERO_SWITCH_FIND_HERO_TIMEOUT_SECONDS:
            attempt += 1
            frame = self._grabber.capture()

            requests = [
                ("title", title_spec, "one", 0),
                ("target", target_spec, "one", 0),
                ("knob", knob_spec, "one", 0),
            ]
            out = self._matcher.match_batch(frame, requests)

            title_res, title_dbg = out["title"]
            logger.debug(
                f"selector_guard match your_heroes_title found={title_res.found} conf={title_dbg.best_confidence:.3f} thr={title_dbg.threshold:.2f} attempt={attempt}"
            )
            if not title_res.found:
                guard_misses += 1
                if guard_misses >= config.HERO_SWITCH_SELECTOR_GUARD_MISSES:
                    logger.warning(f"selector_guard_title_missing misses={guard_misses}")
                    return False
            else:
                guard_misses = 0

            target_res, target_dbg = out["target"]
            logger.debug(
                f"find_target match hero_{target_idx}_name found={target_res.found} conf={target_dbg.best_confidence:.3f} thr={target_dbg.threshold:.2f} roi={target_dbg.roi} ms={target_dbg.duration_ms:.1f} attempt={attempt} drags={drags}"
            )
            if target_res.found and target_res.x is not None and target_res.y is not None:
                logger.info(f"select_target click hero_{target_idx}_name x={target_res.x} y={target_res.y} conf={target_res.confidence:.3f}")
                self._mouse.click(target_res.x, target_res.y)

                verify_start = time.time()
                verify_attempt = 0
                while time.time() - verify_start < 3.0:
                    verify_attempt += 1
                    post = self._grabber.capture()
                    confirm_res, confirm_dbg = self._matcher.match(post, confirm_spec)
                    logger.debug(
                        f"select_target post_click verify_present confirm found={confirm_res.found} conf={confirm_dbg.best_confidence:.3f} thr={confirm_dbg.threshold:.2f} roi={confirm_dbg.roi} ms={confirm_dbg.duration_ms:.1f} attempt={verify_attempt}"
                    )
                    if confirm_res.found:
                        time.sleep(0.6)
                        return True
                    time.sleep(0.2)

                logger.warning("select_target_post_click_verify_timeout")
                continue

            if drags >= config.HERO_SWITCH_SCROLL_MAX_DRAGS:
                logger.warning(f"find_target_exhausted drags={drags} max={config.HERO_SWITCH_SCROLL_MAX_DRAGS}")
                return False

            knob_res, knob_dbg = out["knob"]
            logger.debug(
                f"scroll_knob match scroll_knob found={knob_res.found} conf={knob_dbg.best_confidence:.3f} thr={knob_dbg.threshold:.2f} roi={knob_dbg.roi} ms={knob_dbg.duration_ms:.1f} attempt={attempt}"
            )
            if knob_res.found and knob_res.x is not None and knob_res.y is not None:
                drag_by = int(direction * config.HERO_SWITCH_SCROLL_DRAG_PIXELS)
                logger.info(f"scroll_drag start_x={knob_res.x} start_y={knob_res.y} dx={drag_by} drag={drags+1}/{config.HERO_SWITCH_SCROLL_MAX_DRAGS}")
                self._drag(knob_res.x, knob_res.y, knob_res.x + drag_by, knob_res.y)
                drags += 1
                time.sleep(0.7)
                continue

            if attempt % 12 == 0:
                self._unstuck.soft_close_once(frame, "scroll_knob_not_found")
            time.sleep(0.2)

        logger.warning("hero_switch_find_target_timeout")
        return False

    def _click_confirm(self) -> bool:
        confirm_spec = self._ctx.get("hero_switch", "confirm")

        start = time.time()
        attempt = 0
        while time.time() - start < config.HERO_SWITCH_CONFIRM_TIMEOUT_SECONDS:
            attempt += 1
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, confirm_spec)
            logger.debug(
                f"click_confirm match confirm found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f} attempt={attempt}"
            )
            if res.found and res.x is not None and res.y is not None:
                logger.info(f"click_confirm click x={res.x} y={res.y} conf={res.confidence:.3f}")
                self._mouse.click(res.x, res.y)

                verify_start = time.time()
                verify_attempt = 0
                while time.time() - verify_start < 3.0:
                    verify_attempt += 1
                    post = self._grabber.capture()
                    post_res, post_dbg = self._matcher.match(post, confirm_spec)
                    logger.debug(
                        f"click_confirm post_click verify_gone confirm found={post_res.found} conf={post_dbg.best_confidence:.3f} thr={post_dbg.threshold:.2f} roi={post_dbg.roi} ms={post_dbg.duration_ms:.1f} attempt={verify_attempt}"
                    )
                    if not post_res.found:
                        time.sleep(0.4)
                        return True
                    time.sleep(0.2)

                logger.warning("click_confirm_post_click_verify_timeout")
                continue

            if attempt % 12 == 0:
                self._unstuck.soft_close_once(frame, "confirm_not_found")
            time.sleep(0.2)

        logger.warning("click_confirm_timeout")
        return False

    def _drag(self, x1: int, y1: int, x2: int, y2: int) -> None:
        self._mouse.move_to(x1, y1)
        time.sleep(0.05)
        pyautogui.mouseDown(button="left")
        time.sleep(0.05)
        pyautogui.moveTo(x2, y2, duration=0.15, tween=pyautogui.easeInOutQuad)
        time.sleep(0.03)
        pyautogui.mouseUp(button="left")


class HeroSwitchCycleMode(HeroSwitchMode):
    def run(self) -> bool:
        logger.info("hero_switch_cycle_start")

        if not self._ensure_lobby():
            return False

        if not self._open_hero_profile():
            return False

        current_idx = self._detect_current_hero_idx(timeout_s=config.HERO_SWITCH_OPEN_PROFILE_TIMEOUT_SECONDS)
        if current_idx is None:
            logger.warning("hero_switch_cycle_current_hero_not_detected")
            return False

        order = list(config.HERO_SWITCH_ORDER)
        steps = max(0, len(order) - 1)
        for step in range(steps):
            target_idx = self._next_hero_idx(current_idx)
            logger.info(
                f"hero_switch_cycle_step step={step+1}/{steps} current={current_idx} target={target_idx}"
            )

            if not self._switch_to_target_with_verify(current_idx=current_idx, target_idx=target_idx):
                return False

            current_idx = target_idx

        logger.info("hero_switch_cycle_done")
        return True

    def _switch_to_target_with_verify(self, current_idx: int, target_idx: int) -> bool:
        max_attempts = 3
        verify_timeout_s = 10.0

        for attempt in range(max_attempts):
            logger.info(
                f"hero_switch_cycle_attempt attempt={attempt+1}/{max_attempts} current={current_idx} target={target_idx}"
            )

            self._debug_capture_dir = self._start_debug_capture_session(
                step="single_step",
                current_idx=current_idx,
                target_idx=target_idx,
                attempt=attempt + 1,
            )
            self._capture_debug_frame(self._grabber.capture(), label="00_start")

            if not self._open_hero_selector():
                self._capture_debug_frame(self._grabber.capture(), label="open_selector_failed")
                continue

            if not self._select_hero_on_selector(current_idx=current_idx, target_idx=target_idx):
                self._capture_debug_frame(self._grabber.capture(), label="select_hero_failed")
                continue

            if not self._click_confirm():
                self._capture_debug_frame(self._grabber.capture(), label="click_confirm_failed")
                continue

            if not self._monitor_loading_after_confirm():
                self._capture_debug_frame(self._grabber.capture(), label="monitor_loading_failed")
                continue

            if self._verify_expected_hero(expected_idx=target_idx, timeout_s=verify_timeout_s):
                logger.info(f"hero_switch_cycle_verified expected={target_idx}")
                self._capture_debug_frame(self._grabber.capture(), label="verified_ok")
                self._debug_capture_dir = None
                return True

            logger.warning(f"hero_switch_cycle_verify_failed expected={target_idx}")
            self._capture_debug_frame(self._grabber.capture(), label="verify_failed")
            time.sleep(0.5)

        logger.warning(f"hero_switch_cycle_failed expected={target_idx}")
        self._debug_capture_dir = None
        return False

    def _verify_expected_hero(self, expected_idx: int, timeout_s: float) -> bool:
        if not self._open_hero_profile():
            return False

        expected_spec = self._ctx.get("hero_switch", f"hero_{expected_idx}_title")

        start = time.time()
        attempt = 0
        while time.time() - start < timeout_s:
            attempt += 1
            frame = self._grabber.capture()
            res, dbg = self._matcher.match(frame, expected_spec)
            logger.debug(
                f"hero_switch_cycle_verify match hero_{expected_idx}_title found={res.found} conf={dbg.best_confidence:.3f} thr={dbg.threshold:.2f} roi={dbg.roi} ms={dbg.duration_ms:.1f} attempt={attempt}"
            )
            if res.found:
                return True

            if attempt % 6 == 0:
                detected = self._detect_current_hero_idx(timeout_s=1.0)
                if detected is not None:
                    logger.info(
                        f"hero_switch_cycle_verify_progress expected={expected_idx} detected={detected}"
                    )

            time.sleep(0.2)

        logger.warning(f"hero_switch_cycle_verify_timeout expected={expected_idx}")
        return False
