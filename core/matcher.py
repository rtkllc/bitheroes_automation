from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np

import config
from core.logging import get_logger
from core.template_store import LoadedTemplate, TemplateStore
from core.types import ElementSpec, GameZone, MatchResult, Roi


logger = get_logger("matcher")


@dataclass(frozen=True)
class MatchDebug:
    template: str
    roi: Roi
    threshold: float
    best_confidence: float
    duration_ms: float


def _match_single_task(
    key: str,
    spec: ElementSpec,
    tpl_bgr: np.ndarray,
    tpl_gray: np.ndarray,
    roi_frame: Optional[np.ndarray],
    roi_gray: Optional[np.ndarray],
    zone_x: int,
    zone_y: int,
    mode: str,
    max_results: int,
) -> Tuple[str, Any, MatchDebug]:
    import time

    start = time.perf_counter()

    if roi_frame is None or roi_gray is None:
        dbg = MatchDebug(spec.name, spec.roi, spec.threshold, 0.0, 0.0)
        if mode == "all":
            return key, [], dbg
        else:
            return key, MatchResult(found=False, confidence=0.0), dbg

    if spec.match_mode == "color":
        img = roi_frame
        template = tpl_bgr
        if template.shape[0] > img.shape[0] or template.shape[1] > img.shape[1]:
            template = cv2.resize(
                template,
                (min(template.shape[1], img.shape[1]), min(template.shape[0], img.shape[0])),
                interpolation=cv2.INTER_AREA,
            )
        result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
    else:
        img_gray = roi_gray
        template = tpl_gray
        if template.shape[0] > img_gray.shape[0] or template.shape[1] > img_gray.shape[1]:
            template = cv2.resize(
                template,
                (min(template.shape[1], img_gray.shape[1]), min(template.shape[0], img_gray.shape[0])),
                interpolation=cv2.INTER_AREA,
            )
        result = cv2.matchTemplate(img_gray, template, cv2.TM_CCOEFF_NORMED)

    if mode == "all":
        matches: list[MatchResult] = []
        best_conf = 0.0

        for _ in range(max_results):
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            best_conf = max(best_conf, float(max_val))
            if max_val < spec.threshold:
                break

            center_x = max_loc[0] + (template.shape[1] // 2)
            center_y = max_loc[1] + (template.shape[0] // 2)

            abs_x = zone_x + spec.roi.x + center_x
            abs_y = zone_y + spec.roi.y + center_y

            matches.append(MatchResult(found=True, confidence=float(max_val), x=int(abs_x), y=int(abs_y)))

            x1 = max(0, max_loc[0] - template.shape[1] // 2)
            y1 = max(0, max_loc[1] - template.shape[0] // 2)
            x2 = min(result.shape[1], max_loc[0] + template.shape[1] // 2)
            y2 = min(result.shape[0], max_loc[1] + template.shape[0] // 2)
            result[y1:y2, x1:x2] = -1

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        dbg = MatchDebug(spec.name, spec.roi, spec.threshold, float(best_conf), elapsed_ms)
        return key, matches, dbg

    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    elapsed_ms = (time.perf_counter() - start) * 1000.0
    dbg = MatchDebug(spec.name, spec.roi, spec.threshold, float(max_val), elapsed_ms)

    if max_val < spec.threshold:
        return key, MatchResult(found=False, confidence=float(max_val)), dbg

    center_x = max_loc[0] + (template.shape[1] // 2)
    center_y = max_loc[1] + (template.shape[0] // 2)

    abs_x = zone_x + spec.roi.x + center_x
    abs_y = zone_y + spec.roi.y + center_y

    return key, MatchResult(found=True, confidence=float(max_val), x=int(abs_x), y=int(abs_y)), dbg


class Matcher:
    def __init__(self, game_zone: GameZone, template_store: TemplateStore):
        self._zone = game_zone
        self._templates = template_store

    def match_batch(self, frame_bgr: np.ndarray, requests: list[tuple[str, ElementSpec, str, int]]) -> Dict[str, Tuple[Any, MatchDebug]]:
        frame_gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)

        tasks = []
        for key, spec, mode, max_results in requests:
            tpl = self._templates.load(spec.template_path)
            roi_frame = self._crop_roi(frame_bgr, spec.roi)
            roi_gray = self._crop_roi(frame_gray, spec.roi)
            tasks.append((key, spec, tpl.bgr, tpl.gray, roi_frame, roi_gray, self._zone.x, self._zone.y, mode, max_results))

        out: Dict[str, Tuple[Any, MatchDebug]] = {}

        if len(tasks) == 1:
            key, result, dbg = _match_single_task(*tasks[0])
            out[key] = (result, dbg)
        elif len(tasks) > 1:
            with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
                futures = [executor.submit(_match_single_task, *task) for task in tasks]
                for future in futures:
                    key, result, dbg = future.result()
                    out[key] = (result, dbg)

        return out

    def match(self, frame_bgr: np.ndarray, spec: ElementSpec) -> Tuple[MatchResult, MatchDebug]:
        tpl = self._templates.load(spec.template_path)

        roi_frame = self._crop_roi(frame_bgr, spec.roi)
        if roi_frame is None:
            dbg = MatchDebug(spec.name, spec.roi, spec.threshold, 0.0, 0.0)
            return MatchResult(found=False, confidence=0.0), dbg

        import time
        start = time.perf_counter()

        if spec.match_mode == "color":
            img = roi_frame
            template = tpl.bgr
            if template.shape[0] > img.shape[0] or template.shape[1] > img.shape[1]:
                template = cv2.resize(template, (min(template.shape[1], img.shape[1]), min(template.shape[0], img.shape[0])), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
        else:
            img_gray = cv2.cvtColor(roi_frame, cv2.COLOR_BGR2GRAY)
            template = tpl.gray
            if template.shape[0] > img_gray.shape[0] or template.shape[1] > img_gray.shape[1]:
                template = cv2.resize(template, (min(template.shape[1], img_gray.shape[1]), min(template.shape[0], img_gray.shape[0])), interpolation=cv2.INTER_AREA)
            result = cv2.matchTemplate(img_gray, template, cv2.TM_CCOEFF_NORMED)

        _, max_val, _, max_loc = cv2.minMaxLoc(result)
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        dbg = MatchDebug(spec.name, spec.roi, spec.threshold, float(max_val), elapsed_ms)

        if max_val < spec.threshold:
            return MatchResult(found=False, confidence=float(max_val)), dbg

        center_x = max_loc[0] + (template.shape[1] // 2)
        center_y = max_loc[1] + (template.shape[0] // 2)

        abs_x = self._zone.x + spec.roi.x + center_x
        abs_y = self._zone.y + spec.roi.y + center_y

        return MatchResult(found=True, confidence=float(max_val), x=int(abs_x), y=int(abs_y)), dbg

    def match_all(self, frame_bgr: np.ndarray, spec: ElementSpec, max_results: int = 2) -> Tuple[list[MatchResult], MatchDebug]:
        tpl = self._templates.load(spec.template_path)

        roi_frame = self._crop_roi(frame_bgr, spec.roi)
        if roi_frame is None:
            dbg = MatchDebug(spec.name, spec.roi, spec.threshold, 0.0, 0.0)
            return [], dbg

        import time
        start = time.perf_counter()

        if spec.match_mode == "color":
            img = roi_frame
            template = tpl.bgr
            if template.shape[0] > img.shape[0] or template.shape[1] > img.shape[1]:
                template = cv2.resize(
                    template,
                    (min(template.shape[1], img.shape[1]), min(template.shape[0], img.shape[0])),
                    interpolation=cv2.INTER_AREA,
                )
            result = cv2.matchTemplate(img, template, cv2.TM_CCOEFF_NORMED)
        else:
            img_gray = cv2.cvtColor(roi_frame, cv2.COLOR_BGR2GRAY)
            template = tpl.gray
            if template.shape[0] > img_gray.shape[0] or template.shape[1] > img_gray.shape[1]:
                template = cv2.resize(
                    template,
                    (min(template.shape[1], img_gray.shape[1]), min(template.shape[0], img_gray.shape[0])),
                    interpolation=cv2.INTER_AREA,
                )
            result = cv2.matchTemplate(img_gray, template, cv2.TM_CCOEFF_NORMED)

        matches: list[MatchResult] = []
        best_conf = 0.0

        # Iteratively take the best match and suppress its neighborhood.
        for _ in range(max_results):
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            best_conf = max(best_conf, float(max_val))
            if max_val < spec.threshold:
                break

            center_x = max_loc[0] + (template.shape[1] // 2)
            center_y = max_loc[1] + (template.shape[0] // 2)

            abs_x = self._zone.x + spec.roi.x + center_x
            abs_y = self._zone.y + spec.roi.y + center_y

            matches.append(MatchResult(found=True, confidence=float(max_val), x=int(abs_x), y=int(abs_y)))

            x1 = max(0, max_loc[0] - template.shape[1] // 2)
            y1 = max(0, max_loc[1] - template.shape[0] // 2)
            x2 = min(result.shape[1], max_loc[0] + template.shape[1] // 2)
            y2 = min(result.shape[0], max_loc[1] + template.shape[0] // 2)
            result[y1:y2, x1:x2] = -1

        elapsed_ms = (time.perf_counter() - start) * 1000.0
        dbg = MatchDebug(spec.name, spec.roi, spec.threshold, float(best_conf), elapsed_ms)
        return matches, dbg

    def _crop_roi(self, frame_bgr: np.ndarray, roi: Roi) -> Optional[np.ndarray]:
        h, w = frame_bgr.shape[:2]
        x1 = max(0, roi.x)
        y1 = max(0, roi.y)
        x2 = min(w, roi.x + roi.width)
        y2 = min(h, roi.y + roi.height)

        if x2 <= x1 or y2 <= y1:
            return None

        return frame_bgr[y1:y2, x1:x2]
