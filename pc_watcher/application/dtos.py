"""Data Transfer Objects for UI ↔ domain communication."""

from dataclasses import dataclass
from uuid import UUID


@dataclass
class RegionConfig:
    name: str
    x: int
    y: int
    width: int
    height: int
    threshold_pct: float
    interval_sec: float
    reference_image_path: str = ""


@dataclass
class RegionStatus:
    id: UUID
    name: str
    x: int
    y: int
    width: int
    height: int
    threshold_pct: float
    interval_sec: float
    is_active: bool
