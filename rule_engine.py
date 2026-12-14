"""Deterministic evaluation of historical telemetry against configured rules."""
from __future__ import annotations

from collections import defaultdict
from datetime import timedelta
from statistics import fmean

from models import Alert, DailyMetric, Rule, Telemetry


def _daily_metrics(records: list[Telemetry]) -> dict[str, dict]:
    grouped: dict[tuple, list[Telemetry]] = defaultdict(list)
    for record in records:
        grouped[(record.day, record.endpoint)].append(record)

    by_endpoint: dict[str, dict] = defaultdict(dict)
    for (day, endpoint), rows in grouped.items():
        by_endpoint[endpoint][day] = DailyMetric(
            day=day,
            endpoint=endpoint,
            response_time_ms=fmean(row.response_time_ms for row in rows),
            error_rate=fmean(row.error_rate for row in rows),
            p95_ms=fmean(row.p95_ms for row in rows),
        )
    return by_endpoint


def _matches(rule: Rule, endpoint: str) -> bool:
    return rule.endpoint in ("*", endpoint)


def evaluate(records: list[Telemetry], rules: list[Rule]) -> list[Alert]:
    """Return alerts in chronological order, then rule-id and endpoint order."""
    metrics = _daily_metrics(records)
    alerts: list[Alert] = []

    for rule in rules:
        endpoints = sorted(
            endpoint for endpoint in metrics if _matches(rule, endpoint)
        )
        for endpoint in endpoints:
            daily = metrics[endpoint]
            days = sorted(daily)

            if rule.type == "sla_breach":
                run: list = []
                for day in days:
                    if daily[day].response_time_ms > rule.threshold:
                        if run and day != run[-1] + timedelta(days=1):
                            run = []
                        run.append(day)
                        if len(run) == rule.consecutive_days:
                            alerts.append(Alert(
                                day, rule.id, endpoint,
                                f"sla_breach > {rule.threshold:g}ms ({rule.consecutive_days}d)",
                            ))
                    else:
                        run = []

            elif rule.type == "pct_spike":
                for index, day in enumerate(days):
                    prior_days = [
                        candidate for candidate in days[:index]
                        if candidate >= day - timedelta(days=rule.window_days)
                    ]
                    if len(prior_days) < rule.window_days:
                        continue
                    baseline = fmean(
                        daily[candidate].response_time_ms for candidate in prior_days
                    )
                    current = daily[day].response_time_ms
                    if baseline > 0 and ((current - baseline) / baseline) * 100 >= rule.threshold:
                        alerts.append(Alert(
                            day, rule.id, endpoint,
                            f"pct_spike >= {rule.threshold:g}% ({rule.window_days}d)",
                        ))

            elif rule.type == "error_budget_burn":
                for day in days:
                    window_start = day - timedelta(days=rule.window_days - 1)
                    window = [
                        daily[candidate].error_rate for candidate in days
                        if window_start <= candidate <= day
                    ]
                    if len(window) == rule.window_days and fmean(window) > rule.threshold:
                        alerts.append(Alert(
                            day, rule.id, endpoint,
                            f"error_budget_burn > {rule.threshold:g} ({rule.window_days}d)",
                        ))

            elif rule.type == "p95_volatility":
                for day in days:
                    window_start = day - timedelta(days=rule.window_days - 1)
                    window = [
                        daily[candidate].p95_ms for candidate in days
                        if window_start <= candidate <= day
                    ]
                    if len(window) == rule.window_days and max(window) - min(window) > rule.threshold:
                        alerts.append(Alert(
                            day, rule.id, endpoint,
                            f"p95_volatility > {rule.threshold:g}ms ({rule.window_days}d)",
                        ))

    return sorted(alerts, key=lambda alert: (alert.day, alert.rule_id, alert.endpoint))
