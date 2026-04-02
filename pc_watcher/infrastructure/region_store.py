"""Persist a single region configuration to a JSON file."""

from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Optional

from pc_watcher.application.dtos import RegionConfig

_DEFAULT_PATH = Path(__file__).resolve().parent.parent.parent / "regions.json"


class RegionStore:
    def __init__(self, path: Path = _DEFAULT_PATH):
        self._path = path

    def save_one(self, config: RegionConfig) -> None:
        data = asdict(config)
        self._path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

    def load_one(self) -> Optional[RegionConfig]:
        if not self._path.exists():
            return None
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                if not data:
                    return None
                data = data[0]
            return RegionConfig(**data)
        except (json.JSONDecodeError, TypeError, KeyError):
            return None

    # Keep list-based interface for SlackBot compatibility
    def save(self, configs: list[RegionConfig]) -> None:
        if configs:
            self.save_one(configs[0])

    def load(self) -> list[RegionConfig]:
        config = self.load_one()
        return [config] if config else []
