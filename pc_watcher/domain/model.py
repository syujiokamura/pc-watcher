"""Domain model: value objects and WatchRegion aggregate root."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional
from uuid import UUID, uuid4

import cv2
import numpy as np

from pc_watcher.domain.events import ChangeDetected


@dataclass(frozen=True)
class ScreenArea:
    x: int
    y: int
    width: int
    height: int

    def __post_init__(self):
        if self.width <= 0 or self.height <= 0:
            raise ValueError("width and height must be positive")

    def as_dict(self) -> dict:
        return {"left": self.x, "top": self.y, "width": self.width, "height": self.height}


@dataclass(frozen=True)
class Threshold:
    percentage: float

    def __post_init__(self):
        if not (0.0 <= self.percentage <= 100.0):
            raise ValueError("percentage must be between 0 and 100")


@dataclass(frozen=True)
class PollingInterval:
    seconds: float

    def __post_init__(self):
        if not (1.0 <= self.seconds <= 1800.0):
            raise ValueError("seconds must be between 1 and 1800")


@dataclass(frozen=True)
class Snapshot:
    pixels: np.ndarray
    captured_at: datetime

    def diff_percentage(self, other: Snapshot) -> float:
        if self.pixels.shape != other.pixels.shape:
            raise ValueError("Snapshot dimensions do not match")
        diff = np.abs(self.pixels.astype(np.int16) - other.pixels.astype(np.int16))
        changed_pixels = np.any(diff > 20, axis=-1).sum()
        total_pixels = self.pixels.shape[0] * self.pixels.shape[1]
        return (changed_pixels / total_pixels) * 100.0


class WatchRegion:
    """Aggregate root for a monitored screen region."""

    def __init__(
        self,
        name: str,
        area: ScreenArea,
        threshold: Threshold,
        interval: PollingInterval,
        id: Optional[UUID] = None,
        reference_image_path: Optional[str] = None,
    ):
        self.id = id or uuid4()
        self.name = name
        self.area = area
        self.threshold = threshold
        self.interval = interval
        self._baseline: Optional[Snapshot] = None
        self._active: bool = False
        self._reference_image_path = reference_image_path
        self._reference_snapshot: Optional[Snapshot] = None
        if reference_image_path:
            self._load_reference_image(reference_image_path)

    @property
    def is_match_mode(self) -> bool:
        return self._reference_snapshot is not None

    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def baseline(self) -> Optional[Snapshot]:
        return self._baseline

    def start(self):
        self._active = True

    def stop(self):
        self._active = False

    def update_baseline(self, snapshot: Snapshot):
        self._baseline = snapshot

    def compare_with(self, snapshot: Snapshot) -> tuple[Optional[ChangeDetected], float]:
        """Returns (event_or_None, comparison_value).

        comparison_value is change% in normal mode, match% in reference mode.
        """
        if self.is_match_mode:
            return self._compare_with_reference(snapshot)
        if self._baseline is None:
            return None, 0.0
        pct = self._baseline.diff_percentage(snapshot)
        event = None
        if pct >= self.threshold.percentage:
            event = ChangeDetected(
                region_id=self.id,
                region_name=self.name,
                changed_percentage=round(pct, 2),
                timestamp=snapshot.captured_at,
            )
        return event, round(pct, 2)

    def _compare_with_reference(self, snapshot: Snapshot) -> tuple[Optional[ChangeDetected], float]:
        ref = self._reference_snapshot
        ref_resized = self._resize_reference(ref, snapshot)
        match_pct = 100.0 - ref_resized.diff_percentage(snapshot)
        event = None
        if match_pct >= self.threshold.percentage:
            event = ChangeDetected(
                region_id=self.id,
                region_name=self.name,
                changed_percentage=round(match_pct, 2),
                timestamp=snapshot.captured_at,
                is_match_mode=True,
            )
        return event, round(match_pct, 2)

    def _load_reference_image(self, path: str):
        img = cv2.imread(path)
        if img is None:
            raise ValueError(f"Cannot load reference image: {path}")
        # Keep BGR order to match mss screen capture output
        self._reference_snapshot = Snapshot(
            pixels=img, captured_at=datetime.now(),
        )

    @staticmethod
    def _resize_reference(ref: Snapshot, target: Snapshot) -> Snapshot:
        if ref.pixels.shape[:2] == target.pixels.shape[:2]:
            return ref
        h, w = target.pixels.shape[:2]
        resized = cv2.resize(ref.pixels, (w, h), interpolation=cv2.INTER_AREA)
        return Snapshot(pixels=resized, captured_at=ref.captured_at)
