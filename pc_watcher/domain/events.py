"""Domain events for the PC-Watcher application."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True)
class DomainEvent:
    timestamp: datetime


@dataclass(frozen=True)
class ChangeDetected(DomainEvent):
    region_id: UUID
    region_name: str
    changed_percentage: float
    is_match_mode: bool = False


@dataclass(frozen=True)
class ComparisonLogged(DomainEvent):
    region_id: UUID
    region_name: str
    value: float
    is_match_mode: bool
    threshold: float
    triggered: bool


@dataclass(frozen=True)
class MonitoringStarted(DomainEvent):
    region_id: UUID


@dataclass(frozen=True)
class MonitoringStopped(DomainEvent):
    region_id: UUID
