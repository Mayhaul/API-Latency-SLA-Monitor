"""CSV and JSON input parsing with validation."""
from __future__ import annotations

import csv
import json
from datetime import date
from math import isfinite
from pathlib import Path

from models import Rule, Telemetry

TELEMETRY_FIELDS = {
    "date", "endpoint", "response_time_ms", "error_rate", "p95_ms"
}
RULE_TYPES = {
    "sla_breach", "pct_spike", "error_budget_burn", "p95_volatility"
}


def load_telemetry(path: str | Path) -> list[Telemetry]:
    records: list[Telemetry] = []
    with open(path, newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        fields = set(reader.fieldnames or [])
        missing = TELEMETRY_FIELDS - fields
        if missing:
            raise ValueError(
                "Telemetry CSV is missing required columns: "
                + ", ".join(sorted(missing))
            )
        for line_number, row in enumerate(reader, start=2):
            try:
                day = date.fromisoformat(row["date"].strip())
                endpoint = row["endpoint"].strip()
                if not endpoint:
                    raise ValueError("endpoint cannot be empty")
                response_time = float(row["response_time_ms"])
                error_rate = float(row["error_rate"])
                p95 = float(row["p95_ms"])
                if not all(isfinite(value) for value in (response_time, error_rate, p95)):
                    raise ValueError("metrics must be finite numbers")
                if min(response_time, error_rate, p95) < 0:
                    raise ValueError("metrics cannot be negative")
                if error_rate > 1:
                    raise ValueError("error_rate must be between 0 and 1")
                records.append(
                    Telemetry(day, endpoint, response_time, error_rate, p95)
                )
            except (ValueError, AttributeError) as exc:
                raise ValueError(f"Invalid telemetry at CSV line {line_number}: {exc}") from exc
    if not records:
        raise ValueError("Telemetry CSV contains no records")
    return records


def load_rules(path: str | Path) -> list[Rule]:
    with open(path, encoding="utf-8") as json_file:
        data = json.load(json_file)
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise ValueError('Rules JSON must contain a top-level "rules" array')

    rules: list[Rule] = []
    seen_ids: set[int] = set()
    for index, item in enumerate(data["rules"], start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Rule {index} must be a JSON object")
        try:
            rule_id = int(item["id"])
            rule_type = str(item["type"])
            threshold = float(item["threshold"])
            window_days = int(item.get("window_days", 1))
            endpoint = str(item.get("endpoint", "*"))
            consecutive_days = int(item.get("consecutive_days", 2))
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(f"Rule {index} has missing or invalid fields: {exc}") from exc

        if rule_id in seen_ids:
            raise ValueError(f"Duplicate rule id: {rule_id}")
        if rule_type not in RULE_TYPES:
            raise ValueError(f"Rule {rule_id}: unsupported type '{rule_type}'")
        if not isfinite(threshold):
            raise ValueError(f"Rule {rule_id}: threshold must be finite")
        if threshold < 0 or window_days < 1 or consecutive_days < 1:
            raise ValueError(f"Rule {rule_id}: thresholds and day counts must be non-negative/positive")
        if rule_type == "sla_breach" and consecutive_days < 1:
            raise ValueError(f"Rule {rule_id}: consecutive_days must be positive")
        if rule_type == "pct_spike" and threshold > 10000:
            raise ValueError(f"Rule {rule_id}: percentage threshold is implausibly large")
        if rule_type == "error_budget_burn" and threshold > 1:
            raise ValueError(f"Rule {rule_id}: error-rate threshold must be between 0 and 1")
        seen_ids.add(rule_id)
        rules.append(
            Rule(rule_id, rule_type, threshold, window_days, endpoint, consecutive_days)
        )
    return rules
