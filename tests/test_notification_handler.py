"""Tests for NotificationHandler — ensures one handler failure does not block others."""

from datetime import datetime
from unittest.mock import MagicMock, patch
from uuid import uuid4

from pc_watcher.application.notification_handler import NotificationHandler
from pc_watcher.domain.events import ChangeDetected
from pc_watcher.infrastructure.event_bus import EventBus


def _make_event(**overrides):
    defaults = dict(
        region_id=uuid4(),
        region_name="test",
        changed_percentage=50.0,
        timestamp=datetime.now(),
    )
    defaults.update(overrides)
    return ChangeDetected(**defaults)


class TestNotificationHandlerIsolation:
    """Each notification handler runs independently — a failure in one must not skip the rest."""

    def setup_method(self):
        self.event_bus = EventBus()
        self.handler = NotificationHandler(self.event_bus)
        self.handler.register()

    def test_slack_called_even_when_screenshot_storage_raises(self):
        """Bug regression: screenshot_storage failure used to prevent slack notification."""
        event = _make_event()

        storage = MagicMock()
        storage.on_change_detected.side_effect = RuntimeError("disk full")
        storage.get_latest_snapshot.return_value = None
        self.handler.set_screenshot_storage(storage)

        with patch.object(self.handler._slack, "on_change_detected") as mock_slack, \
             patch.object(self.handler._toast, "on_change_detected"), \
             patch.object(self.handler._sound, "on_change_detected"), \
             patch.object(self.handler._event_log, "on_event"):
            self.event_bus.publish(event)
            mock_slack.assert_called_once_with(event)

    def test_slack_called_even_when_toast_raises(self):
        event = _make_event()

        with patch.object(self.handler._toast, "on_change_detected", side_effect=RuntimeError("toast broken")), \
             patch.object(self.handler._slack, "on_change_detected") as mock_slack, \
             patch.object(self.handler._sound, "on_change_detected"), \
             patch.object(self.handler._event_log, "on_event"):
            self.event_bus.publish(event)
            mock_slack.assert_called_once_with(event)

    def test_slack_called_even_when_sound_raises(self):
        event = _make_event()

        with patch.object(self.handler._sound, "on_change_detected", side_effect=RuntimeError("no audio")), \
             patch.object(self.handler._slack, "on_change_detected") as mock_slack, \
             patch.object(self.handler._toast, "on_change_detected"), \
             patch.object(self.handler._event_log, "on_event"):
            self.event_bus.publish(event)
            mock_slack.assert_called_once_with(event)

    def test_slack_called_even_when_event_log_raises(self):
        event = _make_event()

        with patch.object(self.handler._event_log, "on_event", side_effect=RuntimeError("log broken")), \
             patch.object(self.handler._slack, "on_change_detected") as mock_slack, \
             patch.object(self.handler._toast, "on_change_detected"), \
             patch.object(self.handler._sound, "on_change_detected"):
            self.event_bus.publish(event)
            mock_slack.assert_called_once_with(event)

    def test_all_handlers_called_on_success(self):
        event = _make_event()

        with patch.object(self.handler._toast, "on_change_detected") as mock_toast, \
             patch.object(self.handler._sound, "on_change_detected") as mock_sound, \
             patch.object(self.handler._event_log, "on_event") as mock_log, \
             patch.object(self.handler._slack, "on_change_detected") as mock_slack:
            self.event_bus.publish(event)
            mock_toast.assert_called_once_with(event)
            mock_sound.assert_called_once_with(event)
            mock_log.assert_called_once_with(event)
            mock_slack.assert_called_once_with(event)
