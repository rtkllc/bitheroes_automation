import numpy as np
import cv2

from core.types import GameZone

try:
    import mss
    _USE_MSS = True
except ImportError:
    _USE_MSS = False
    from PIL import ImageGrab


class FrameGrabber:
    def __init__(self, game_zone: GameZone):
        self._zone = game_zone
        if _USE_MSS:
            self._sct = mss.mss()

    def capture(self) -> np.ndarray:
        if _USE_MSS:
            monitor = {
                "left": self._zone.x,
                "top": self._zone.y,
                "width": self._zone.width,
                "height": self._zone.height
            }
            img = self._sct.grab(monitor)
            frame = np.array(img)
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        else:
            x1 = self._zone.x
            y1 = self._zone.y
            x2 = self._zone.x + self._zone.width
            y2 = self._zone.y + self._zone.height
            img = ImageGrab.grab(bbox=(x1, y1, x2, y2))
            frame = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        return frame
