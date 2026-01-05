import json
import os
from dataclasses import dataclass
from typing import Dict, Optional

import config
from core.logging import get_logger
from core.types import ElementSpec, GameZone, Roi


logger = get_logger("context")


def _ensure_dir(path: str) -> None:
    os.makedirs(path, exist_ok=True)


def _elements_path(category: str) -> str:
    return os.path.join(config.DATA_DIR, category, "elements.json")


def _template_path(category: str, name: str) -> str:
    return os.path.join(config.DATA_DIR, category, f"{name}.png")


@dataclass
class AutomationContext:
    game_zone: GameZone
    elements: Dict[str, Dict[str, ElementSpec]]

    @staticmethod
    def load_from_disk() -> "AutomationContext":
        game_zone = AutomationContext._load_game_zone()

        elements: Dict[str, Dict[str, ElementSpec]] = {}
        for category in [
            "common",
            "game_modes",
            "pvp",
            "gvg",
            "gauntlet",
            "world_boss",
            "raid",
            "invasion",
            "trials",
            "expedition",
            "hero_switch",
        ]:
            specs = AutomationContext._load_elements_for_category(category)
            if specs:
                elements[category] = specs

        return AutomationContext(game_zone=game_zone, elements=elements)

    @staticmethod
    def _load_game_zone() -> GameZone:
        if not os.path.exists(config.GAME_ZONE_PATH):
            raise RuntimeError(
                f"Game zone not configured. Run: python3 main.py setup-game-zone (expected {config.GAME_ZONE_PATH})"
            )

        with open(config.GAME_ZONE_PATH, "r") as f:
            data = json.load(f)

        zone = data["game_zone"]
        return GameZone(
            x=int(zone["x"]),
            y=int(zone["y"]),
            width=int(zone["width"]),
            height=int(zone["height"]),
        )

    @staticmethod
    def _load_elements_for_category(category: str) -> Dict[str, ElementSpec]:
        path = _elements_path(category)
        if not os.path.exists(path):
            return {}

        with open(path, "r") as f:
            data = json.load(f)

        specs: Dict[str, ElementSpec] = {}
        for name, spec in data.get("elements", {}).items():
            roi = spec.get("roi")
            if roi is None:
                continue

            specs[name] = ElementSpec(
                name=name,
                template_path=_template_path(category, name),
                roi=Roi(
                    x=int(roi["x"]),
                    y=int(roi["y"]),
                    width=int(roi["width"]),
                    height=int(roi["height"]),
                ),
                threshold=float(config.DEFAULT_THRESHOLD),
                match_mode=str(spec.get("match_mode", "gray")),
            )

        return specs

    def get(self, category: str, name: str) -> ElementSpec:
        shared_names = {"play", "fight"}
        try:
            return self.elements[category][name]
        except KeyError as e:
            if category != "common" and name in shared_names:
                try:
                    return self.elements["common"][name]
                except KeyError:
                    raise KeyError(
                        f"Missing shared element '{name}' in category 'common'. Capture it first."
                    ) from e
            raise KeyError(f"Missing element '{name}' in category '{category}'. Capture it first.") from e

    def maybe_get(self, category: str, name: str) -> Optional[ElementSpec]:
        shared_names = {"play", "fight"}
        spec = self.elements.get(category, {}).get(name)
        if spec is not None:
            return spec
        if category != "common" and name in shared_names:
            return self.elements.get("common", {}).get(name)
        return None


def ensure_data_layout() -> None:
    _ensure_dir(config.DATA_DIR)
    _ensure_dir(os.path.join(config.DATA_DIR, "game_zones"))

    for category in [
        "common",
        "game_modes",
        "pvp",
        "gvg",
        "gauntlet",
        "world_boss",
        "raid",
        "invasion",
        "trials",
        "expedition",
        "hero_switch",
    ]:
        _ensure_dir(os.path.join(config.DATA_DIR, category))
