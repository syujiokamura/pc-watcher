"""Tests for MonitoringService."""

import time
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from datetime import datetime

from pc_watcher.application.dtos import RegionConfig
from pc_watcher.application.monitoring_service import MonitoringService
from pc_watcher.domain.events import ChangeDetected, MonitoringStarted, MonitoringStopped
from pc_watcher.domain.model import Snapshot
from pc_watcher.infrastructure.event_bus import EventBus
from pc_watcher.infrastructure.screen_capture import ScreenCapture
from pc_watcher.infrastructure.screenshot_storage import ScreenshotStorage


def _make_config(**overrides):
    defaults = dict(
        name="test", x=0, y=0, width=100, height=100,
        threshold_pct=5.0, interval_sec=1.0,
    )
    defaults.update(overrides)
    return RegionConfig(**defaults)


class TestMonitoringService:
    def setup_method(self):
        self.event_bus = EventBus()
        self.capture = MagicMock(spec=ScreenCapture)
        self.storage = ScreenshotStorage.__new__(ScreenshotStorage)
        self.storage._latest_snapshot = {}
        self.service = MonitoringService(self.event_bus, self.capture, self.storage)

    def test_add_region(self):
        status = self.service.add_region(_make_config())
        assert status.name == "test"
        assert not status.is_active

    def test_start_stop(self):
        pixels = np.zeros((100, 100, 3), dtype=np.uint8)
        self.capture.capture.return_value = Snapshot(pixels=pixels, captured_at=datetime.now())

        events = []
        self.event_bus.subscribe(MonitoringStarted, events.append)
        self.event_bus.subscribe(MonitoringStopped, events.append)

        status = self.service.add_region(_make_config())
        self.service.start_watching(status.id)
        time.sleep(0.3)
        self.service.stop_watching(status.id)

        event_types = [type(e).__name__ for e in events]
        assert "MonitoringStarted" in event_types
        assert "MonitoringStopped" in event_types

    def test_list_regions(self):
        self.service.add_region(_make_config(name="a"))
        self.service.add_region(_make_config(name="b"))
        regions = self.service.list_regions()
        assert len(regions) == 2
        names = {r.name for r in regions}
        assert names == {"a", "b"}
