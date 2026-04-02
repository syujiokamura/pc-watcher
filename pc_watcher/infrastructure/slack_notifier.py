"""Slack webhook notifications with image upload."""

from __future__ import annotations

import logging
import os
import urllib.parse
import urllib.request
import json

import cv2
import numpy as np

from pc_watcher.domain.events import ChangeDetected

logger = logging.getLogger(__name__)

class SlackNotifier:
    def __init__(
        self,
        webhook_url: str | None = None,
        bot_token: str | None = None,
        channel_id: str | None = None,
    ):
        webhook_url = webhook_url or os.environ.get("SLACK_WEBHOOK_URL", "")
        bot_token = bot_token or os.environ.get("SLACK_BOT_TOKEN", "")
        channel_id = channel_id or os.environ.get("SLACK_CHANNEL_ID", "")
        self._webhook_url = webhook_url
        self._bot_token = bot_token
        self._channel_id = channel_id
        self._screenshot_storage = None

    def set_screenshot_storage(self, storage):
        self._screenshot_storage = storage

    def on_change_detected(self, event: ChangeDetected):
        logger.info(
            "Slack notification triggered for region '%s' (%.1f%%)",
            event.region_name, event.changed_percentage,
        )
        snapshot = None
        if self._screenshot_storage:
            snapshot = self._screenshot_storage.get_latest_snapshot(event.region_id)

        if event.is_match_mode:
            message = (
                f":white_check_mark: *PC-Watcher: Match Detected*\n"
                f"Region: `{event.region_name}`\n"
                f"Matched: {event.changed_percentage:.1f}%\n"
                f"Time: {event.timestamp:%Y-%m-%d %H:%M:%S}"
            )
        else:
            message = (
                f":warning: *PC-Watcher: Change Detected*\n"
                f"Region: `{event.region_name}`\n"
                f"Changed: {event.changed_percentage:.1f}%\n"
                f"Time: {event.timestamp:%Y-%m-%d %H:%M:%S}"
            )

        if snapshot is not None and self._bot_token and self._channel_id:
            self._upload_with_image(message, snapshot.pixels, event)
        else:
            self._send_webhook(message)

    def _send_webhook(self, message: str):
        if not self._webhook_url:
            logger.warning("Slack webhook URL is not configured — skipping notification")
            return
        try:
            payload = {"text": message}
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                self._webhook_url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                if resp.status != 200:
                    logger.warning("Slack webhook returned status %d", resp.status)
                else:
                    logger.info("Slack webhook sent successfully")
        except Exception:
            logger.warning("Slack webhook failed", exc_info=True)

    def _upload_with_image(
        self, message: str, pixels: np.ndarray, event: ChangeDetected
    ):
        try:
            bgr = cv2.cvtColor(pixels, cv2.COLOR_RGB2BGR)
            _, png_bytes = cv2.imencode(".png", bgr)
            png_data = png_bytes.tobytes()

            filename = (
                f"{event.timestamp:%Y%m%d_%H%M%S}"
                f"_{event.region_name}"
                f"_{event.changed_percentage:.1f}pct.png"
            )

            # Step 1: Get upload URL
            params = urllib.parse.urlencode(
                {"filename": filename, "length": len(png_data)}
            )
            req = urllib.request.Request(
                f"https://slack.com/api/files.getUploadURLExternal?{params}",
                headers={"Authorization": f"Bearer {self._bot_token}"},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
            if not result.get("ok"):
                raise RuntimeError(
                    f"getUploadURLExternal failed: {result.get('error')}"
                )
            upload_url = result["upload_url"]
            file_id = result["file_id"]

            # Step 2: Upload file data to the URL
            req = urllib.request.Request(
                upload_url,
                data=png_data,
                headers={"Content-Type": "application/octet-stream"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30):
                pass

            # Step 3: Complete upload and share to channel
            complete_payload = json.dumps(
                {
                    "files": [{"id": file_id, "title": filename}],
                    "channel_id": self._channel_id,
                    "initial_comment": message,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                "https://slack.com/api/files.completeUploadExternal",
                data=complete_payload,
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "Authorization": f"Bearer {self._bot_token}",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode("utf-8"))
                if not result.get("ok"):
                    logger.warning(
                        "Slack completeUpload failed: %s",
                        result.get("error", "unknown"),
                    )
                else:
                    logger.info("Slack image upload sent successfully")
        except Exception:
            logger.warning(
                "Slack image upload failed, falling back to webhook", exc_info=True
            )
            self._send_webhook(message)
