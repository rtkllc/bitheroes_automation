import numpy as np
from PIL import ImageGrab
import cv2

from core.types import GameZone


class FrameGrabber:
    def __init__(self, game_zone: GameZone):
        self._zone = game_zone

    def capture(self) -> np.ndarray:
        x1 = self._zone.x
        y1 = self._zone.y
        x2 = self._zone.x + self._zone.width
        y2 = self._zone.y + self._zone.height

        img = ImageGrab.grab(bbox=(x1, y1, x2, y2))
        frame = cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR)
        return frame
