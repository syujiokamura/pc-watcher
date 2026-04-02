"""Event log display panel."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from pc_watcher.domain.events import ChangeDetected, ComparisonLogged, MonitoringStarted, MonitoringStopped


class LogPanel(ttk.Frame):
    def __init__(self, parent: tk.Widget, root: tk.Tk):
        super().__init__(parent)
        self._root = root
        self._build_ui()

    def _build_ui(self):
        ttk.Label(self, text="Event Log").pack(anchor=tk.W, padx=8, pady=(4, 0))

        self._text = tk.Text(self, height=12, state=tk.DISABLED, wrap=tk.WORD, font=("Consolas", 9))
        scrollbar = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self._text.yview)
        self._text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 8), pady=4)
        self._text.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

    def on_event(self, event):
        """Thread-safe event handler: schedules UI update via root.after()."""
        self._root.after(0, lambda: self._append_event(event))

    def _append_event(self, event):
        ts = event.timestamp.strftime("%H:%M:%S")

        if isinstance(event, ComparisonLogged):
            if event.is_match_mode:
                label = "match"
            else:
                label = "change"
            mark = " >>> TRIGGERED" if event.triggered else ""
            msg = f"[{ts}] CHECK: '{event.region_name}' {label}={event.value:.1f}% (threshold={event.threshold:.1f}%){mark}"
        elif isinstance(event, ChangeDetected):
            if event.is_match_mode:
                msg = f"[{ts}] MATCH: '{event.region_name}' matched {event.changed_percentage:.1f}%"
            else:
                msg = f"[{ts}] CHANGE: '{event.region_name}' changed {event.changed_percentage:.1f}%"
        elif isinstance(event, MonitoringStarted):
            msg = f"[{ts}] STARTED: monitoring region {event.region_id}"
        elif isinstance(event, MonitoringStopped):
            msg = f"[{ts}] STOPPED: monitoring region {event.region_id}"
        else:
            msg = f"[{ts}] {type(event).__name__}"

        self._text.configure(state=tk.NORMAL)
        self._text.insert(tk.END, msg + "\n")
        self._text.see(tk.END)
        self._text.configure(state=tk.DISABLED)
