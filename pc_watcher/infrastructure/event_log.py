"""JSONL event logger."""

import json
from dataclasses import asdict
from pathlib import Path

from pc_watcher.domain.events import DomainEvent


class EventLog:
    def __init__(self, log_dir: str = "logs"):
        self._log_dir = Path(log_dir)
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._path = self._log_dir / "events.jsonl"

    def on_event(self, event: DomainEvent):
        data = asdict(event)
        data["event_type"] = type(event).__name__
        for k, v in data.items():
            if hasattr(v, "isoformat"):
                data[k] = v.isoformat()
            elif hasattr(v, "hex"):
                data[k] = str(v)
        with open(self._path, "a", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")
