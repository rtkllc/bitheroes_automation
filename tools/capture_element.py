import json
import os
import time
from typing import Dict

import cv2
import pyautogui

import config
from core.context import AutomationContext, ensure_data_layout
from core.frame_grabber import FrameGrabber
from core.logging import get_logger


logger = get_logger("capture_element")


def _category_dir(category: str) -> str:
    return os.path.join(config.DATA_DIR, category)


def _elements_path(category: str) -> str:
    return os.path.join(_category_dir(category), "elements.json")


def _template_path(category: str, name: str) -> str:
    return os.path.join(_category_dir(category), f"{name}.png")


def _load_elements_json(category: str) -> Dict:
    path = _elements_path(category)
    if not os.path.exists(path):
        return {"elements": {}}
    with open(path, "r") as f:
        return json.load(f)


def _save_elements_json(category: str, data: Dict) -> None:
    path = _elements_path(category)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def capture_element(category: str, name: str, threshold: float) -> None:
    ensure_data_layout()

    ctx = AutomationContext.load_from_disk()
    grabber = FrameGrabber(ctx.game_zone)

    print("\nElement Capture")
    print(f"Category: {category}")
    print(f"Name: {name}")
    print("\nStep 1: Define ROI (search area) inside the game zone")
    print("Move mouse to ROI TOP-LEFT, press ENTER")
    input("Ready: ")
    rx1, ry1 = pyautogui.position()

    time.sleep(0.2)

    print("Move mouse to ROI BOTTOM-RIGHT, press ENTER")
    input("Ready: ")
    rx2, ry2 = pyautogui.position()

    roi_x1 = int(rx1 - ctx.game_zone.x)
    roi_y1 = int(ry1 - ctx.game_zone.y)
    roi_w = int(rx2 - rx1)
    roi_h = int(ry2 - ry1)

    if roi_w <= 0 or roi_h <= 0:
        raise RuntimeError("Invalid ROI")

    print("\nStep 2: Define TEMPLATE crop region (usually tight around the button)")
    print("Move mouse to TEMPLATE TOP-LEFT, press ENTER")
    input("Ready: ")
    tx1, ty1 = pyautogui.position()

    time.sleep(0.2)

    print("Move mouse to TEMPLATE BOTTOM-RIGHT, press ENTER")
    input("Ready: ")
    tx2, ty2 = pyautogui.position()

    tpl_x1 = int(tx1 - ctx.game_zone.x)
    tpl_y1 = int(ty1 - ctx.game_zone.y)
    tpl_w = int(tx2 - tx1)
    tpl_h = int(ty2 - ty1)

    if tpl_w <= 0 or tpl_h <= 0:
        raise RuntimeError("Invalid template crop")

    frame = grabber.capture()

    crop = frame[tpl_y1:tpl_y1 + tpl_h, tpl_x1:tpl_x1 + tpl_w]
    if crop.size == 0:
        raise RuntimeError("Template crop produced empty image")

    os.makedirs(_category_dir(category), exist_ok=True)
    tpl_path = _template_path(category, name)
    cv2.imwrite(tpl_path, crop)

    data = _load_elements_json(category)
    data.setdefault("elements", {})
    data["elements"][name] = {
        "roi": {"x": roi_x1, "y": roi_y1, "width": roi_w, "height": roi_h},
        "threshold": float(threshold),
        "match_mode": "gray",
    }
    _save_elements_json(category, data)

    logger.info(f"Saved template: {tpl_path}")
    logger.info(f"Updated elements.json for {category}: {name}")
    print(f"✅ Saved template: {tpl_path}")
    print(f"✅ Updated ROI for {category}/{name}")
