"""Desktop toast notifications via plyer."""

import logging

from pc_watcher.domain.events import ChangeDetected

logger = logging.getLogger(__name__)


class ToastNotifier:
    def on_change_detected(self, event: ChangeDetected):
        try:
            from plyer import notification

            if event.is_match_mode:
                title = "PC-Watcher: Match Detected"
                message = f"Region '{event.region_name}' matched {event.changed_percentage:.1f}%"
            else:
                title = "PC-Watcher: Change Detected"
                message = f"Region '{event.region_name}' changed by {event.changed_percentage:.1f}%"

            notification.notify(
                title=title,
                message=message,
                timeout=5,
            )
        except Exception:
            logger.warning("Toast notification failed", exc_info=True)
