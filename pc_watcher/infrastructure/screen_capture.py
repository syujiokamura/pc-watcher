"""Screen capture using mss."""

from datetime import datetime

import mss
import numpy as np

from pc_watcher.domain.model import ScreenArea, Snapshot


class ScreenCapture:
    def capture(self, area: ScreenArea) -> Snapshot:
        with mss.mss() as sct:
            raw = sct.grab(area.as_dict())
            pixels = np.array(raw)[:, :, :3]  # drop alpha channel
        return Snapshot(pixels=pixels, captured_at=datetime.now())
