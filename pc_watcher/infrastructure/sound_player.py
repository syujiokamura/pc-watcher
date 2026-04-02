"""Sound alert on change detection."""

import logging
import winsound

from pc_watcher.domain.events import ChangeDetected

logger = logging.getLogger(__name__)


class SoundPlayer:
    def on_change_detected(self, event: ChangeDetected):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            logger.warning("Sound alert failed", exc_info=True)
