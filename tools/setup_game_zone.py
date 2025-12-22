import json
import os
import time

import pyautogui

import config
from core.context import ensure_data_layout
from core.logging import get_logger


logger = get_logger("setup_game_zone")


def setup_game_zone() -> None:
    ensure_data_layout()

    print("\nGame Zone Setup")
    print("1) Move your mouse to the TOP-LEFT corner of the game zone, then press ENTER")
    input("Ready: ")
    x1, y1 = pyautogui.position()

    time.sleep(0.2)

    print("2) Move your mouse to the BOTTOM-RIGHT corner of the game zone, then press ENTER")
    input("Ready: ")
    x2, y2 = pyautogui.position()

    width = int(x2 - x1)
    height = int(y2 - y1)

    if width <= 0 or height <= 0:
        raise RuntimeError(f"Invalid game zone: ({x1},{y1}) -> ({x2},{y2})")

    payload = {
        "game_zone": {
            "x": int(x1),
            "y": int(y1),
            "width": width,
            "height": height,
        }
    }

    os.makedirs(os.path.dirname(config.GAME_ZONE_PATH), exist_ok=True)
    with open(config.GAME_ZONE_PATH, "w") as f:
        json.dump(payload, f, indent=2)

    logger.info(f"Saved game zone to {config.GAME_ZONE_PATH}: {payload['game_zone']}")
    print(f"✅ Saved game zone: {payload['game_zone']}")
