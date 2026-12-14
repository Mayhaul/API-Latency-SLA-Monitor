from datetime import date

from models import Rule, Telemetry
from rule_engine import evaluate


def row(day: int, endpoint: str = "/api", latency: float = 100,
        errors: float = 0.01, p95: float = 120) -> Telemetry:
    return Telemetry(date(2026, 9, day), endpoint, latency, errors, p95)

# for it to be checking a window there must be dates consecutive to each other.
def test_sla_breach_requires_consecutive_calendar_days():
    records = [row(1, latency=350), row(3, latency=360), row(4, latency=370)]
    alerts = evaluate(records, [Rule(1, "sla_breach", 300, 2)])
    assert [(a.day.isoformat(), a.description) for a in alerts] == [
        ("2026-09-04", "sla_breach > 300ms (2d)")
    ]

# we wanna comp. the current p95 values with the correct baseline.
def test_pct_spike_compares_against_previous_window():
    records = [row(1), row(2), row(3, latency=140)]
    alerts = evaluate(records, [Rule(2, "pct_spike", 30, 2)])
    assert len(alerts) == 1
    assert alerts[0].day == date(2026, 9, 3)

# again we only want to calc the avg error rate within a window. if dates are missing then it wouldnt be accurate.
def test_error_budget_uses_trailing_window():
    records = [row(1, errors=.01), row(2, errors=.03), row(3, errors=.03)]
    alerts = evaluate(records, [Rule(3, "error_budget_burn", .02, 2)])
    assert len(alerts) == 1
    assert alerts[0].day == date(2026, 9, 3)

# diff btw the highest and the lowest p95 values in a window. we dont wanna compare it with the prev window.
def test_p95_volatility_is_range_over_window():
    records = [row(1, p95=100), row(2, p95=150), row(3, p95=260)]
    alerts = evaluate(records, [Rule(4, "p95_volatility", 100, 3)])
    assert len(alerts) == 1
    assert alerts[0].day == date(2026, 9, 3)

# because the o/p depends on the telemetry data which is fetched by the parser from the csv.
def test_input_order_does_not_change_output():
    records = [row(3, latency=140), row(1), row(2)]
    rules = [Rule(2, "pct_spike", 30, 2)]
    assert evaluate(records, rules) == evaluate(list(reversed(records)), rules)

# same day's obs should be averaged else it might cause confusions.
def test_duplicate_daily_observations_are_averaged_not_counted_as_days():
    # The two Sep 1 readings average to exactly 300 ms, so Sep 1 is not a breach.
    # Treating the raw rows as separate days would incorrectly create a 2-day streak.
    records = [
        row(1, latency=200),
        row(1, latency=400),
        row(2, latency=350),
    ]
    alerts = evaluate(records, [Rule(5, "sla_breach", 300, 2)])

    assert alerts == []

# could be same day but if endpoints are diff we gotta treat them diff.
def test_endpoint_rules_are_evaluated_independently():
    records = [
        row(1, endpoint="/payments", latency=350),
        row(2, endpoint="/payments", latency=360),
        row(1, endpoint="/orders", latency=100),
        row(2, endpoint="/orders", latency=400),
    ]
    alerts = evaluate(
        records,
        [Rule(6, "sla_breach", 300, 2, endpoint="/payments")],
    )

    assert len(alerts) == 1
    assert alerts[0].endpoint == "/payments"
    assert alerts[0].day == date(2026, 9, 2)


def test_incomplete_trailing_windows_are_skipped():
    # Sep 3 is missing. None of the 2-day or 3-day windows ending on Sep 4/5
    # is complete, so no rule should calculate using a partial window.
    records = [
        row(1, latency=100, errors=.01, p95=100),
        row(2, latency=100, errors=.01, p95=100),
        row(4, latency=500, errors=.50, p95=500),
        row(5, latency=600, errors=.60, p95=600),
    ]
    rules = [
        Rule(7, "pct_spike", 50, 2),
        Rule(8, "error_budget_burn", .10, 3),
        Rule(9, "p95_volatility", 100, 3),
    ]

    assert evaluate(records, rules) == []
