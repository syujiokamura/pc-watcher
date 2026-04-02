"""Composition root: wires all layers together and starts the tkinter mainloop."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from pc_watcher.application.monitoring_service import MonitoringService
from pc_watcher.application.notification_handler import NotificationHandler
from pc_watcher.domain.events import ChangeDetected, ComparisonLogged, MonitoringStarted, MonitoringStopped
from pc_watcher.infrastructure.event_bus import EventBus
from pc_watcher.infrastructure.region_store import RegionStore
from pc_watcher.infrastructure.screen_capture import ScreenCapture
from pc_watcher.infrastructure.screenshot_storage import ScreenshotStorage
from pc_watcher.infrastructure.slack_bot import SlackBot
from pc_watcher.ui.log_panel import LogPanel
from pc_watcher.ui.main_panel import MainPanel
from pc_watcher.ui.tray_icon import TrayIcon


class Application:
    def __init__(self):
        # Infrastructure
        self.event_bus = EventBus()
        self._screen_capture = ScreenCapture()
        self._screenshot_storage = ScreenshotStorage()
        self.region_store = RegionStore()

        # Application services
        self.monitoring_service = MonitoringService(
            event_bus=self.event_bus,
            screen_capture=self._screen_capture,
            screenshot_storage=self._screenshot_storage,
        )
        self._notification_handler = NotificationHandler(self.event_bus)
        self._notification_handler.set_screenshot_storage(self._screenshot_storage)
        self._notification_handler.register()

        # UI
        self.root = tk.Tk()
        self.root.title("PC-Watcher")
        self.root.geometry("480x500")
        self.root.resizable(True, True)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        self._main_panel = MainPanel(self.root, self)
        self._main_panel.pack(fill=tk.X)

        ttk.Separator(self.root, orient=tk.HORIZONTAL).pack(fill=tk.X, padx=8)

        self._log_panel = LogPanel(self.root, self.root)
        self._log_panel.pack(fill=tk.BOTH, expand=True)

        # Wire log panel to events
        self.event_bus.subscribe(ComparisonLogged, self._log_panel.on_event)
        self.event_bus.subscribe(ChangeDetected, self._log_panel.on_event)
        self.event_bus.subscribe(MonitoringStarted, self._log_panel.on_event)
        self.event_bus.subscribe(MonitoringStopped, self._log_panel.on_event)

        # Wire main panel to remote start/stop events
        self.event_bus.subscribe(MonitoringStopped, self._main_panel.on_monitoring_stopped)
        self.event_bus.subscribe(MonitoringStarted, self._main_panel.on_monitoring_started)

        # Slack Bot (Socket Mode)
        self._slack_bot = SlackBot(
            monitoring_service=self.monitoring_service,
            event_bus=self.event_bus,
            region_store=self.region_store,
        )
        self._slack_bot.start()

        # System tray
        self._tray = TrayIcon(self)
        self._tray.start()

    def run(self):
        self.root.mainloop()

    def shutdown(self):
        self.monitoring_service.stop_all()
        self._slack_bot.stop()
        self._tray.stop()
        self.root.destroy()

    def _on_close(self):
        self.root.withdraw()  # minimize to tray instead of quitting
