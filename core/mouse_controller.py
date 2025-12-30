import math
import random
import time

import pyautogui

import config
from core.types import GameZone


class MouseController:
    def __init__(self, game_zone: GameZone | None = None):
        pyautogui.FAILSAFE = False
        pyautogui.PAUSE = 0
        self._game_zone = game_zone

    def park_safe(self):
        if self._game_zone is None:
            return

        safe_x = self._game_zone.x + (self._game_zone.width // 2)
        safe_y = self._game_zone.y + self._game_zone.height - config.MOUSE_PARK_BOTTOM_MARGIN_PIXELS

        safe_x += random.randint(-config.MOUSE_PARK_X_JITTER_PIXELS, config.MOUSE_PARK_X_JITTER_PIXELS)
        safe_y += random.randint(-config.MOUSE_PARK_Y_JITTER_PIXELS, config.MOUSE_PARK_Y_JITTER_PIXELS)

        self.move_to(safe_x, safe_y)

    def _movement_time(self, distance: float) -> float:
        if distance < 100:
            base = random.uniform(0.02, 0.05)
            return base * config.MOUSE_MOVE_DURATION_MULTIPLIER
        if distance < 300:
            base = random.uniform(0.04, 0.08)
            return base * config.MOUSE_MOVE_DURATION_MULTIPLIER
        if distance < 500:
            base = random.uniform(0.06, 0.12)
            return base * config.MOUSE_MOVE_DURATION_MULTIPLIER
        base = random.uniform(0.08, 0.15)
        return base * config.MOUSE_MOVE_DURATION_MULTIPLIER

    def _bezier_points(self, sx: int, sy: int, ex: int, ey: int, n: int = 20):
        mid_x = (sx + ex) / 2 + random.randint(-50, 50)
        mid_y = (sy + ey) / 2 + random.randint(-30, 30)

        c1x = sx + (mid_x - sx) * 0.3 + random.randint(-20, 20)
        c1y = sy + (mid_y - sy) * 0.3 + random.randint(-15, 15)
        c2x = ex + (mid_x - ex) * 0.3 + random.randint(-20, 20)
        c2y = ey + (mid_y - ey) * 0.3 + random.randint(-15, 15)

        pts = []
        for i in range(n + 1):
            t = i / n
            x = (1 - t) ** 3 * sx + 3 * (1 - t) ** 2 * t * c1x + 3 * (1 - t) * t**2 * c2x + t**3 * ex
            y = (1 - t) ** 3 * sy + 3 * (1 - t) ** 2 * t * c1y + 3 * (1 - t) * t**2 * c2y + t**3 * ey
            pts.append((int(x), int(y)))
        return pts

    def _move_along_path(self, path: list[tuple[int, int]], duration: float) -> None:
        if not path:
            return

        total_points = len(path)
        for i, (x, y) in enumerate(path):
            progress = i / total_points
            speed_multiplier = 1.0 + 0.5 * math.sin(progress * math.pi)
            point_duration = (duration / total_points) / speed_multiplier
            pyautogui.moveTo(x, y, duration=point_duration, tween=pyautogui.easeOutQuad)

    def _move_to_with_overshoot(self, target_x: int, target_y: int, duration: float) -> None:
        current_x, current_y = pyautogui.position()
        distance = math.sqrt((target_x - current_x) ** 2 + (target_y - current_y) ** 2)

        overshoot_x = target_x
        overshoot_y = target_y
        if distance > 50:
            overshoot_distance = random.randint(2, 8)
            angle = math.atan2(target_y - current_y, target_x - current_x)
            overshoot_x = target_x + int(overshoot_distance * math.cos(angle))
            overshoot_y = target_y + int(overshoot_distance * math.sin(angle))

        path = self._bezier_points(current_x, current_y, overshoot_x, overshoot_y)
        self._move_along_path(path, duration)

        if overshoot_x != target_x or overshoot_y != target_y:
            time.sleep(random.uniform(0.01, 0.03))
            pyautogui.moveTo(target_x, target_y, duration=random.uniform(0.02, 0.04))

        tremor_x = target_x + random.randint(-2, 2)
        tremor_y = target_y + random.randint(-2, 2)
        pyautogui.moveTo(tremor_x, tremor_y, duration=0.01)
        pyautogui.moveTo(target_x, target_y, duration=0.01)

    def move_to(self, x: int, y: int):
        cx, cy = pyautogui.position()
        dist = math.sqrt((x - cx) ** 2 + (y - cy) ** 2)
        if dist < 5:
            return

        duration = self._movement_time(dist)
        self._move_to_with_overshoot(x, y, duration)

    def click(self, x: int, y: int, park: bool = False):
        self.move_to(x, y)

        time.sleep(random.uniform(0.005, 0.02))

        click_duration = random.uniform(0.05, 0.12)
        pyautogui.mouseDown(button="left")
        time.sleep(click_duration)
        pyautogui.mouseUp(button="left")

        time.sleep(random.uniform(0.01, 0.03))
        final_x = x + random.randint(-1, 1)
        final_y = y + random.randint(-1, 1)
        pyautogui.moveTo(final_x, final_y, duration=0.02)

        if park:
            self.park_safe()

    def position(self):
        return pyautogui.position()
