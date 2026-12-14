"""Data models used by the telemetry parser and rule engine."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class Telemetry:
    day: date
    endpoint: str
    response_time_ms: float
    error_rate: float
    p95_ms: float


@dataclass(frozen=True)
class Rule:
    id: int
    type: str
    threshold: float
    window_days: int
    endpoint: str = "*"
    consecutive_days: int = 2


@dataclass(frozen=True)
class DailyMetric:
    day: date
    endpoint: str
    response_time_ms: float
    error_rate: float
    p95_ms: float


@dataclass(frozen=True)
class Alert:
    day: date
    rule_id: int
    endpoint: str
    description: str

    def format(self) -> str:
        return (
            f"{self.day.isoformat()}  {self.rule_id}  "
            f"{self.endpoint}  {self.description}"
        )
