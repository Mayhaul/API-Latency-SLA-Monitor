from datetime import date

from models import Rule, Telemetry
from rule_engine import evaluate


def row(day: int, endpoint: str = "/api", latency: float = 100,
        errors: float = 0.01, p95: float = 120) -> Telemetry:
    return Telemetry(date(2026, 9, day), endpoint, latency, errors, p95)


def test_sla_breach_requires_consecutive_calendar_days():
    records = [row(1, latency=350), row(3, latency=360), row(4, latency=370)]
    alerts = evaluate(records, [Rule(1, "sla_breach", 300, 2)])
    assert [(a.day.isoformat(), a.description) for a in alerts] == [
        ("2026-09-04", "sla_breach > 300ms (2d)")
    ]


def test_pct_spike_compares_against_previous_window():
    records = [row(1), row(2), row(3, latency=140)]
    alerts = evaluate(records, [Rule(2, "pct_spike", 30, 2)])
    assert len(alerts) == 1
    assert alerts[0].day == date(2026, 9, 3)


def test_error_budget_uses_trailing_window():
    records = [row(1, errors=.01), row(2, errors=.03), row(3, errors=.03)]
    alerts = evaluate(records, [Rule(3, "error_budget_burn", .02, 2)])
    assert len(alerts) == 1
    assert alerts[0].day == date(2026, 9, 3)


def test_p95_volatility_is_range_over_window():
    records = [row(1, p95=100), row(2, p95=150), row(3, p95=260)]
    alerts = evaluate(records, [Rule(4, "p95_volatility", 100, 3)])
    assert len(alerts) == 1
    assert alerts[0].day == date(2026, 9, 3)


def test_input_order_does_not_change_output():
    records = [row(3, latency=140), row(1), row(2)]
    rules = [Rule(2, "pct_spike", 30, 2)]
    assert evaluate(records, rules) == evaluate(list(reversed(records)), rules)
