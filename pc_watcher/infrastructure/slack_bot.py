"""Slack Bot (Socket Mode) for remote control of monitoring."""

from __future__ import annotations

import logging
import os
import threading
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from pc_watcher.application.monitoring_service import MonitoringService
    from pc_watcher.infrastructure.event_bus import EventBus
    from pc_watcher.infrastructure.region_store import RegionStore

logger = logging.getLogger(__name__)


_INTERVAL_OPTIONS = [
    ("1 min", 60),
    ("3 min", 180),
    ("5 min", 300),
    ("10 min", 600),
    ("15 min", 900),
    ("30 min", 1800),
]

_MENU_BLOCKS = [
    {
        "type": "section",
        "text": {"type": "mrkdwn", "text": ":robot_face: *PC-Watcher*"},
    },
    {
        "type": "actions",
        "elements": [
            {
                "type": "button",
                "text": {"type": "plain_text", "text": "Start"},
                "style": "primary",
                "action_id": "pcw_start",
            },
            {
                "type": "button",
                "text": {"type": "plain_text", "text": "Stop"},
                "style": "danger",
                "action_id": "pcw_stop",
            },
            {
                "type": "button",
                "text": {"type": "plain_text", "text": "Status"},
                "action_id": "pcw_status",
            },
            {
                "type": "static_select",
                "placeholder": {"type": "plain_text", "text": "Interval"},
                "action_id": "pcw_interval",
                "options": [
                    {
                        "text": {"type": "plain_text", "text": label},
                        "value": str(seconds),
                    }
                    for label, seconds in _INTERVAL_OPTIONS
                ],
            },
        ],
    },
]


class SlackBot:
    """Receives commands from Slack via Socket Mode and controls MonitoringService."""

    def __init__(
        self,
        monitoring_service: MonitoringService,
        event_bus: EventBus,
        region_store: RegionStore,
        bot_token: str | None = None,
        app_token: str | None = None,
    ):
        self._monitoring_service = monitoring_service
        self._event_bus = event_bus
        self._region_store = region_store
        self._bot_token = bot_token or os.environ.get("SLACK_BOT_TOKEN", "")
        self._app_token = app_token or os.environ.get("SLACK_APP_TOKEN", "")
        allowed = os.environ.get("SLACK_ALLOWED_USERS", "")
        self._allowed_users = {
            u.strip() for u in allowed.split(",") if u.strip()
        }
        self._thread: Optional[threading.Thread] = None
        self._handler = None
        self._stop_event = threading.Event()

    @property
    def is_available(self) -> bool:
        return bool(self._bot_token and self._app_token)

    def start(self):
        if not self.is_available:
            logger.info("Slack Bot disabled: missing SLACK_BOT_TOKEN or SLACK_APP_TOKEN")
            return
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        if self._handler:
            try:
                self._handler.close()
            except Exception:
                logger.warning("Failed to close Slack Bot handler", exc_info=True)

    def _run(self):
        try:
            from slack_bolt import App
            from slack_bolt.adapter.socket_mode import SocketModeHandler

            app = App(token=self._bot_token)

            # --- Any message shows the button menu ---

            @app.event("message")
            def handle_message(event, say):
                if not self._check_permission(event):
                    say(":no_entry: Permission denied.")
                    return
                say(blocks=_MENU_BLOCKS, text="PC-Watcher menu")

            # --- Button actions ---

            @app.action("pcw_stop")
            def handle_stop(ack, body, say):
                ack()
                if not self._check_permission_body(body):
                    say(":no_entry: Permission denied.")
                    return
                self._monitoring_service.stop_all()
                say(":octagonal_sign: All monitoring stopped.")

            @app.action("pcw_start")
            def handle_start(ack, body, say):
                ack()
                if not self._check_permission_body(body):
                    say(":no_entry: Permission denied.")
                    return

                regions = self._monitoring_service.list_regions()
                inactive = [r for r in regions if not r.is_active]

                if inactive:
                    for r in inactive:
                        self._monitoring_service.start_watching(r.id)
                    names = [r.name for r in inactive]
                    say(f":arrow_forward: Started monitoring: {', '.join(names)}")
                    return

                if any(r.is_active for r in regions):
                    say(":information_source: All regions are already being monitored.")
                    return

                # No regions registered — try loading from saved configs
                configs = self._region_store.load()
                if not configs:
                    say(
                        ":warning: No regions configured. "
                        "Please configure regions from the PC app first."
                    )
                    return

                started = []
                for config in configs:
                    status = self._monitoring_service.add_region(config)
                    self._monitoring_service.start_watching(status.id)
                    started.append(config.name)
                say(f":arrow_forward: Started monitoring: {', '.join(started)}")

            @app.action("pcw_interval")
            def handle_interval(ack, body, say):
                ack()
                if not self._check_permission_body(body):
                    say(":no_entry: Permission denied.")
                    return
                selected = body.get("actions", [{}])[0].get("selected_option", {})
                interval_sec = int(selected.get("value", "180"))
                label = selected.get("text", {}).get("text", f"{interval_sec}s")
                regions = self._monitoring_service.list_regions()
                if not regions:
                    say(":warning: No regions registered.")
                    return
                for r in regions:
                    self._monitoring_service.update_interval(r.id, interval_sec)
                say(f":timer_clock: Interval changed to *{label}* for all regions.")

            @app.action("pcw_status")
            def handle_status(ack, body, say):
                ack()
                if not self._check_permission_body(body):
                    say(":no_entry: Permission denied.")
                    return
                regions = self._monitoring_service.list_regions()
                if not regions:
                    say(":information_source: No regions currently registered.")
                    return
                lines = [":bar_chart: *PC-Watcher Status*"]
                for r in regions:
                    icon = ":green_circle:" if r.is_active else ":red_circle:"
                    status_text = "Monitoring" if r.is_active else "Stopped"
                    interval_min = r.interval_sec / 60
                    interval_display = (
                        f"{int(interval_min)}min"
                        if interval_min == int(interval_min)
                        else f"{interval_min:.1f}min"
                    )
                    lines.append(
                        f"{icon} `{r.name}` - {status_text} "
                        f"({r.width}x{r.height}, threshold={r.threshold_pct}%, "
                        f"interval={interval_display})"
                    )
                say("\n".join(lines))

            self._handler = SocketModeHandler(app, self._app_token)
            logger.info("Slack Bot started (Socket Mode)")
            self._handler.connect()
            self._stop_event.wait()
        except Exception:
            logger.warning("Slack Bot failed to start", exc_info=True)

    def _check_permission(self, message: dict) -> bool:
        if not self._allowed_users:
            return True
        return message.get("user", "") in self._allowed_users

    def _check_permission_body(self, body: dict) -> bool:
        if not self._allowed_users:
            return True
        user_id = body.get("user", {}).get("id", "")
        return user_id in self._allowed_users
