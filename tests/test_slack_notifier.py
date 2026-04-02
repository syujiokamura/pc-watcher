"""Tests for SlackNotifier."""

from datetime import datetime
from unittest.mock import MagicMock, patch, call
from uuid import uuid4

import numpy as np
import pytest

from pc_watcher.domain.events import ChangeDetected
from pc_watcher.domain.model import Snapshot
from pc_watcher.infrastructure.slack_notifier import SlackNotifier


def _make_event(**overrides):
    defaults = dict(
        region_id=uuid4(),
        region_name="test",
        changed_percentage=50.0,
        timestamp=datetime(2025, 1, 15, 12, 30, 0),
    )
    defaults.update(overrides)
    return ChangeDetected(**defaults)


class TestSendWebhook:
    def test_skips_when_webhook_url_empty(self):
        notifier = SlackNotifier(webhook_url="", bot_token="", channel_id="")
        # Should not raise — just logs and returns
        with patch("pc_watcher.infrastructure.slack_notifier.urllib.request.urlopen") as mock_open:
            notifier._send_webhook("test message")
            mock_open.assert_not_called()

    def test_sends_webhook_on_valid_url(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="", channel_id="",
        )
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = MagicMock(return_value=mock_resp)
        mock_resp.__exit__ = MagicMock(return_value=False)

        with patch("pc_watcher.infrastructure.slack_notifier.urllib.request.urlopen", return_value=mock_resp) as mock_open:
            notifier._send_webhook("hello")
            mock_open.assert_called_once()

    def test_webhook_failure_does_not_raise(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="", channel_id="",
        )
        with patch("pc_watcher.infrastructure.slack_notifier.urllib.request.urlopen", side_effect=Exception("network error")):
            # Must not propagate
            notifier._send_webhook("hello")


class TestOnChangeDetected:
    def test_uses_webhook_when_no_bot_token(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="", channel_id="",
        )
        event = _make_event()

        with patch.object(notifier, "_send_webhook") as mock_wh:
            notifier.on_change_detected(event)
            mock_wh.assert_called_once()
            msg = mock_wh.call_args[0][0]
            assert "test" in msg
            assert "50.0%" in msg

    def test_uses_image_upload_when_bot_token_and_snapshot_available(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="xoxb-test",
            channel_id="C123",
        )
        storage = MagicMock()
        pixels = np.zeros((100, 100, 3), dtype=np.uint8)
        storage.get_latest_snapshot.return_value = Snapshot(
            pixels=pixels, captured_at=datetime.now(),
        )
        notifier.set_screenshot_storage(storage)

        event = _make_event()
        with patch.object(notifier, "_upload_with_image") as mock_upload:
            notifier.on_change_detected(event)
            mock_upload.assert_called_once()

    def test_falls_back_to_webhook_when_snapshot_is_none(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="xoxb-test",
            channel_id="C123",
        )
        storage = MagicMock()
        storage.get_latest_snapshot.return_value = None
        notifier.set_screenshot_storage(storage)

        event = _make_event()
        with patch.object(notifier, "_send_webhook") as mock_wh:
            notifier.on_change_detected(event)
            mock_wh.assert_called_once()

    def test_match_mode_message_format(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="", channel_id="",
        )
        event = _make_event(is_match_mode=True, changed_percentage=95.0)

        with patch.object(notifier, "_send_webhook") as mock_wh:
            notifier.on_change_detected(event)
            msg = mock_wh.call_args[0][0]
            assert "Match Detected" in msg
            assert "95.0%" in msg

    def test_change_mode_message_format(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="", channel_id="",
        )
        event = _make_event(is_match_mode=False, changed_percentage=30.0)

        with patch.object(notifier, "_send_webhook") as mock_wh:
            notifier.on_change_detected(event)
            msg = mock_wh.call_args[0][0]
            assert "Change Detected" in msg
            assert "30.0%" in msg


class TestUploadWithImageFallback:
    def test_falls_back_to_webhook_on_upload_failure(self):
        notifier = SlackNotifier(
            webhook_url="https://hooks.slack.com/test",
            bot_token="xoxb-test",
            channel_id="C123",
        )
        event = _make_event()
        pixels = np.zeros((100, 100, 3), dtype=np.uint8)

        with patch("pc_watcher.infrastructure.slack_notifier.urllib.request.urlopen", side_effect=Exception("API error")), \
             patch.object(notifier, "_send_webhook") as mock_wh:
            notifier._upload_with_image("test msg", pixels, event)
            mock_wh.assert_called_once_with("test msg")
