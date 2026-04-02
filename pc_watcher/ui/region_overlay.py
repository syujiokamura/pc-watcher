"""Transparent overlay that draws a red border around the selected region."""

from __future__ import annotations

import tkinter as tk
from typing import Optional


class RegionOverlay:
    """Shows a red rectangle outline on screen at the given coordinates."""

    _BORDER = 3
    _COLOR = "red"
    # Background color used as the transparent key
    _TRANSPARENT = "magenta"

    def __init__(self, root: tk.Tk):
        self._root = root
        self._win: Optional[tk.Toplevel] = None

    def show(self, x: int, y: int, width: int, height: int) -> None:
        self.hide()

        border = self._BORDER
        win = tk.Toplevel(self._root)
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.attributes("-transparentcolor", self._TRANSPARENT)
        win.geometry(f"{width + border * 2}x{height + border * 2}+{x - border}+{y - border}")

        canvas = tk.Canvas(
            win,
            width=width + border * 2,
            height=height + border * 2,
            bg=self._TRANSPARENT,
            highlightthickness=0,
        )
        canvas.pack()

        # Draw red border rectangle
        canvas.create_rectangle(
            border // 2, border // 2,
            width + border + border // 2, height + border + border // 2,
            outline=self._COLOR, width=border,
        )

        # Make click-through on Windows
        try:
            import ctypes
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x80000
            WS_EX_TRANSPARENT = 0x20
            hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(
                hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT
            )
        except Exception:
            pass

        self._win = win

    def hide(self) -> None:
        if self._win is not None:
            self._win.destroy()
            self._win = None
