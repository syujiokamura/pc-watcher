"""Transparent overlay window for drag-selecting a screen region."""

from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass
from typing import Callable, Optional


@dataclass
class SelectedRegion:
    x: int
    y: int
    width: int
    height: int


class RegionSelector:
    """Full-screen transparent overlay for rubber-band region selection."""

    def __init__(self, master: tk.Tk, on_selected: Callable[[SelectedRegion], None]):
        self._master = master
        self._on_selected = on_selected
        self._start_x = 0
        self._start_y = 0
        self._rect_id: Optional[int] = None

    def show(self):
        self._win = tk.Toplevel(self._master)
        self._win.attributes("-fullscreen", True)
        self._win.attributes("-alpha", 0.3)
        self._win.attributes("-topmost", True)
        self._win.configure(bg="black")
        self._win.title("Select Region - Drag to select, Esc to cancel")

        self._canvas = tk.Canvas(self._win, cursor="cross", bg="black", highlightthickness=0)
        self._canvas.pack(fill=tk.BOTH, expand=True)

        self._canvas.bind("<ButtonPress-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)
        self._win.bind("<Escape>", lambda e: self._win.destroy())

        label = tk.Label(
            self._win,
            text="Drag to select a region. Press Esc to cancel.",
            fg="white",
            bg="black",
            font=("Arial", 16),
        )
        label.place(relx=0.5, rely=0.05, anchor=tk.CENTER)

        self._win.grab_set()
        self._master.wait_window(self._win)

    def _on_press(self, event):
        self._start_x = event.x
        self._start_y = event.y
        if self._rect_id:
            self._canvas.delete(self._rect_id)
        self._rect_id = self._canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline="red", width=2,
        )

    def _on_drag(self, event):
        if self._rect_id:
            self._canvas.coords(self._rect_id, self._start_x, self._start_y, event.x, event.y)

    def _on_release(self, event):
        x1 = min(self._start_x, event.x)
        y1 = min(self._start_y, event.y)
        x2 = max(self._start_x, event.x)
        y2 = max(self._start_y, event.y)
        w = x2 - x1
        h = y2 - y1

        self._win.destroy()

        if w > 5 and h > 5:
            self._on_selected(SelectedRegion(x=x1, y=y1, width=w, height=h))
