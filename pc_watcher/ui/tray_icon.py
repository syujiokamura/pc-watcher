"""System tray icon using pystray."""

from __future__ import annotations

import logging
import threading
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw

logger = logging.getLogger(__name__)

if TYPE_CHECKING:
    from pc_watcher.ui.app import Application


def _create_default_icon() -> Image.Image:
    img = Image.new("RGB", (64, 64), color=(30, 30, 30))
    draw = ImageDraw.Draw(img)
    draw.ellipse((8, 8, 56, 56), fill=(0, 180, 80))
    draw.text((22, 18), "W", fill="white")
    return img


class TrayIcon:
    def __init__(self, app: Application):
        self._app = app
        self._icon = None

    def start(self):
        try:
            import pystray

            icon_image = _create_default_icon()
            menu = pystray.Menu(
                pystray.MenuItem("Show", self._on_show),
                pystray.MenuItem("Quit", self._on_quit),
            )
            self._icon = pystray.Icon("pc-watcher", icon_image, "PC-Watcher", menu)
            thread = threading.Thread(target=self._icon.run, daemon=True)
            thread.start()
        except Exception:
            logger.warning("System tray icon failed to start", exc_info=True)

    def stop(self):
        if self._icon:
            try:
                self._icon.stop()
            except Exception:
                pass

    def _on_show(self, icon, item):
        self._app.root.after(0, self._app.root.deiconify)

    def _on_quit(self, icon, item):
        self._app.root.after(0, self._app.shutdown)
