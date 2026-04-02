"""Wires ChangeDetected events to notification infrastructure."""

import logging

from pc_watcher.domain.events import ChangeDetected, ComparisonLogged, MonitoringStarted, MonitoringStopped
from pc_watcher.infrastructure.event_bus import EventBus
from pc_watcher.infrastructure.event_log import EventLog
from pc_watcher.infrastructure.screenshot_storage import ScreenshotStorage
from pc_watcher.infrastructure.sound_player import SoundPlayer
from pc_watcher.infrastructure.toast_notifier import ToastNotifier
from pc_watcher.infrastructure.slack_notifier import SlackNotifier

logger = logging.getLogger(__name__)


class NotificationHandler:
    def __init__(self, event_bus: EventBus):
        self._event_bus = event_bus
        self._toast = ToastNotifier()
        self._sound = SoundPlayer()
        self._event_log = EventLog()
        self._slack = SlackNotifier()
        self._screenshot_storage: ScreenshotStorage | None = None

    def set_screenshot_storage(self, storage: ScreenshotStorage):
        self._screenshot_storage = storage
        self._slack.set_screenshot_storage(storage)

    def register(self):
        self._event_bus.subscribe(ComparisonLogged, self._event_log.on_event)
        self._event_bus.subscribe(ChangeDetected, self._on_change)
        self._event_bus.subscribe(MonitoringStarted, self._event_log.on_event)
        self._event_bus.subscribe(MonitoringStopped, self._event_log.on_event)

    def _on_change(self, event: ChangeDetected):
        for name, action in [
            ("toast", lambda: self._toast.on_change_detected(event)),
            ("sound", lambda: self._sound.on_change_detected(event)),
            ("event_log", lambda: self._event_log.on_event(event)),
            ("screenshot", lambda: self._screenshot_storage.on_change_detected(event) if self._screenshot_storage else None),
            ("slack", lambda: self._slack.on_change_detected(event)),
        ]:
            try:
                action()
            except Exception:
                logger.exception("Notification handler '%s' failed", name)
