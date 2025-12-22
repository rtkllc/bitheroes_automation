from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Optional


MatchMode = Literal["gray", "color"]


@dataclass(frozen=True)
class GameZone:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Roi:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class MatchResult:
    found: bool
    confidence: float
    x: Optional[int] = None
    y: Optional[int] = None


@dataclass(frozen=True)
class ElementSpec:
    name: str
    template_path: str
    roi: Roi
    threshold: float
    match_mode: MatchMode = "gray"
