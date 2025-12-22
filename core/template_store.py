import os
from dataclasses import dataclass
from typing import Dict

import cv2
import numpy as np

from core.logging import get_logger


logger = get_logger("template_store")


@dataclass(frozen=True)
class LoadedTemplate:
    path: str
    bgr: np.ndarray
    gray: np.ndarray


class TemplateStore:
    def __init__(self):
        self._cache: Dict[str, LoadedTemplate] = {}

    def load(self, path: str) -> LoadedTemplate:
        cached = self._cache.get(path)
        if cached is not None:
            return cached

        if not os.path.exists(path):
            raise FileNotFoundError(path)

        bgr = cv2.imread(path)
        if bgr is None:
            raise RuntimeError(f"Failed to load template: {path}")

        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        tpl = LoadedTemplate(path=path, bgr=bgr, gray=gray)
        self._cache[path] = tpl
        return tpl
