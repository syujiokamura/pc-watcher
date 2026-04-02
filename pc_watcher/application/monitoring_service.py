"""Application service: manages monitoring threads for watch regions."""

from __future__ import annotations

import logging
import threading
import time
from datetime import datetime
from typing import Optional
from uuid import UUID

from pc_watcher.application.dtos import RegionConfig, RegionStatus
from pc_watcher.domain.events import ComparisonLogged, MonitoringStarted, MonitoringStopped
from pc_watcher.domain.model import (
    PollingInterval,
    ScreenArea,
    Threshold,
    WatchRegion,
)
from pc_watcher.infrastructure.event_bus import EventBus
from pc_watcher.infrastructure.screen_capture import ScreenCapture
from pc_watcher.infrastructure.screenshot_storage import ScreenshotStorage

logger = logging.getLogger(__name__)


class MonitoringService:
    def __init__(
        self,
        event_bus: EventBus,
        screen_capture: ScreenCapture,
        screenshot_storage: ScreenshotStorage,
    ):
        self._event_bus = event_bus
        self._capture = screen_capture
        self._storage = screenshot_storage
        self._regions: dict[UUID, WatchRegion] = {}
        self._threads: dict[UUID, threading.Thread] = {}
        self._stop_events: dict[UUID, threading.Event] = {}

    def add_region(self, config: RegionConfig) -> RegionStatus:
        region = WatchRegion(
            name=config.name,
            area=ScreenArea(config.x, config.y, config.width, config.height),
            threshold=Threshold(config.threshold_pct),
            interval=PollingInterval(config.interval_sec),
            reference_image_path=config.reference_image_path or None,
        )
        self._regions[region.id] = region
        return self._to_status(region)

    def remove_region(self, region_id: UUID):
        self.stop_watching(region_id)
        self._regions.pop(region_id, None)

    def start_watching(self, region_id: UUID):
        region = self._regions.get(region_id)
        if region is None or region.is_active:
            return

        region.start()
        stop_event = threading.Event()
        self._stop_events[region_id] = stop_event

        thread = threading.Thread(
            target=self._monitor_loop,
            args=(region, stop_event),
            daemon=True,
        )
        self._threads[region_id] = thread
        thread.start()

        self._event_bus.publish(
            MonitoringStarted(region_id=region_id, timestamp=datetime.now())
        )

    def stop_watching(self, region_id: UUID):
        region = self._regions.get(region_id)
        if region is None or not region.is_active:
            return

        region.stop()
        stop_event = self._stop_events.pop(region_id, None)
        if stop_event:
            stop_event.set()

        thread = self._threads.pop(region_id, None)
        if thread:
            thread.join(timeout=5)

        self._event_bus.publish(
            MonitoringStopped(region_id=region_id, timestamp=datetime.now())
        )

    def update_interval(self, region_id: UUID, interval_sec: float):
        region = self._regions.get(region_id)
        if region is None:
            return
        was_active = region.is_active
        if was_active:
            self.stop_watching(region_id)
        region.interval = PollingInterval(interval_sec)
        if was_active:
            self.start_watching(region_id)

    def stop_all(self):
        for rid in list(self._regions.keys()):
            self.stop_watching(rid)

    def get_status(self, region_id: UUID) -> Optional[RegionStatus]:
        region = self._regions.get(region_id)
        if region is None:
            return None
        return self._to_status(region)

    def list_regions(self) -> list[RegionStatus]:
        return [self._to_status(r) for r in self._regions.values()]

    def _monitor_loop(self, region: WatchRegion, stop_event: threading.Event):
        if not region.is_match_mode:
            try:
                baseline_snap = self._capture.capture(region.area)
                region.update_baseline(baseline_snap)
            except Exception:
                logger.exception("Failed to capture baseline for %s", region.name)
                region.stop()
                return

        while not stop_event.is_set():
            stop_event.wait(timeout=region.interval.seconds)
            if stop_event.is_set():
                break
            try:
                snapshot = self._capture.capture(region.area)
                self._storage.store_snapshot(region.id, snapshot)

                change, value = region.compare_with(snapshot)
                triggered = change is not None
                self._event_bus.publish(ComparisonLogged(
                    region_id=region.id,
                    region_name=region.name,
                    value=value,
                    is_match_mode=region.is_match_mode,
                    threshold=region.threshold.percentage,
                    triggered=triggered,
                    timestamp=snapshot.captured_at,
                ))
                if triggered:
                    self._event_bus.publish(change)

                if not region.is_match_mode:
                    region.update_baseline(snapshot)
            except Exception:
                logger.exception("Error in monitor loop for %s", region.name)

    @staticmethod
    def _to_status(region: WatchRegion) -> RegionStatus:
        return RegionStatus(
            id=region.id,
            name=region.name,
            x=region.area.x,
            y=region.area.y,
            width=region.area.width,
            height=region.area.height,
            threshold_pct=region.threshold.percentage,
            interval_sec=region.interval.seconds,
            is_active=region.is_active,
        )
