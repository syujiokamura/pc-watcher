"""Save screenshots on ChangeDetected events."""

from __future__ import annotations

import os
from pathlib import Path

import cv2

from pc_watcher.domain.events import ChangeDetected
from pc_watcher.domain.model import Snapshot


class ScreenshotStorage:
    def __init__(self, base_dir: str = "screenshots"):
        self._base_dir = Path(base_dir)
        self._base_dir.mkdir(parents=True, exist_ok=True)
        self._latest_snapshot: dict = {}

    def store_snapshot(self, region_id, snapshot: Snapshot):
        self._latest_snapshot[region_id] = snapshot

    def get_latest_snapshot(self, region_id) -> Snapshot | None:
        return self._latest_snapshot.get(region_id)

    def on_change_detected(self, event: ChangeDetected):
        snapshot = self._latest_snapshot.get(event.region_id)
        if snapshot is None:
            return
        ts = event.timestamp.strftime("%Y%m%d_%H%M%S")
        suffix = "match" if event.is_match_mode else "pct"
        filename = f"{ts}_{event.region_name}_{event.changed_percentage:.1f}{suffix}.png"
        filepath = self._base_dir / filename
        bgr = cv2.cvtColor(snapshot.pixels, cv2.COLOR_RGB2BGR)
        cv2.imwrite(str(filepath), bgr)
