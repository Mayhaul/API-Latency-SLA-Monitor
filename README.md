# API Latency SLA Monitor

Wissen Technology - Campus Assessment

A Python command-line tool that analyzes **historical API telemetry** against configurable monitoring rules and prints alerts. It is an offline analysis tool, not a live monitoring service.

## Features

- Reads telemetry from CSV and rule definitions from JSON.
- Sorts and evaluates records chronologically, even if the CSV is out of order.
- Supports SLA breach, percentage spike, error-budget burn, and p95 volatility rules.
- Supports endpoint-specific rules or the wildcard endpoint `*`.
- Produces deterministic, chronologically sorted alerts.
- Uses only the Python standard library at runtime.

## Requirements

- Python 3.10+
- pytest (for running tests)

## Run

From the repository root:

```bash
python main.py --telemetry data/telemetry.csv --rules data/rules.json
```

Write the report to a file:

```bash
python main.py --telemetry data/telemetry.csv --rules data/rules.json --output alerts.txt
```

Run tests:

```bash
python -m pip install -r requirements.txt
python -m pytest
```

## Input formats

### Telemetry CSV

The CSV must contain these columns:

| Column | Meaning |
|---|---|
| `date` | Observation date in `YYYY-MM-DD` format |
| `endpoint` | API endpoint, such as `/v1/payments` |
| `response_time_ms` | Average response time for the endpoint on that date, in milliseconds |
| `error_rate` | Error rate as a decimal from `0` to `1` |
| `p95_ms` | 95th-percentile response time for that endpoint and date, in milliseconds |

If multiple rows exist for the same endpoint and date, the monitor averages each metric before evaluating rules.

### Rules JSON

Use a top-level `rules` array. Each rule has:

| Field | Required | Meaning |
|---|---|---|
| `id` | Yes | Unique integer used in the alert output |
| `type` | Yes | One of the four supported rule types |
| `threshold` | Yes | Numeric threshold |
| `endpoint` | No | Endpoint to monitor; defaults to `*` (all endpoints) |
| `window_days` | No | Window length in calendar days; defaults to `1` |
| `consecutive_days` | No | Consecutive breach duration for SLA rules; defaults to `2` |

Example:

```json
{
  "rules": [
    {
      "id": 1,
      "type": "sla_breach",
      "endpoint": "/v1/payments",
      "threshold": 300,
      "consecutive_days": 2
    },
    {
      "id": 2,
      "type": "pct_spike",
      "endpoint": "/v1/orders",
      "threshold": 25,
      "window_days": 5
    },
    {
      "id": 3,
      "type": "error_budget_burn",
      "endpoint": "*",
      "threshold": 0.015,
      "window_days": 7
    },
    {
      "id": 4,
      "type": "p95_volatility",
      "endpoint": "*",
      "threshold": 120,
      "window_days": 4
    }
  ]
}
```

## Rule semantics

- **`sla_breach`**: fires on the day the configured number of consecutive calendar days above the response-time threshold is reached. A missing date breaks the streak.
- **`pct_spike`**: compares the current day's average response time with the arithmetic mean of the preceding `window_days` calendar days. The current day is excluded from the baseline. It fires when the increase is greater than or equal to the percentage threshold.
- **`error_budget_burn`**: fires when the arithmetic mean error rate over the trailing `window_days` calendar days is strictly greater than the threshold. All dates in the window must be present.
- **`p95_volatility`**: fires when the difference between the maximum and minimum daily p95 values in the trailing `window_days` calendar days is strictly greater than the threshold. All dates in the window must be present.

Incomplete windows are skipped rather than treating missing dates as zero. Percentage spikes are skipped when the baseline is zero.

## Output

Each alert is printed as:

```text
YYYY-MM-DD  RULE_ID  ENDPOINT  RULE_DESCRIPTION
```

For example:

```text
2026-09-03  1  /v1/payments  sla_breach > 300ms (2d)
2026-09-06  2  /v1/orders  pct_spike >= 25% (5d)
```

No line is emitted when no rule is triggered. Invalid input produces an error message on stderr and a non-zero exit code.

## Design decisions

- **Separate parsing from evaluation:** input validation stays out of the rule engine, making each part easier to test.
- **Daily aggregation:** duplicate endpoint/date rows are averaged into one daily observation, so rule evaluation has a consistent time grain.
- **Calendar-based windows:** missing dates are not silently treated as observations. Consecutive-day and trailing-window rules require actual calendar continuity.
- **Deterministic output:** alerts are sorted by date, rule ID, and endpoint.
- **No external runtime dependencies:** CSV, JSON, dates, and calculations are handled with the Python standard library.

## Project structure

```text
.
├── main.py
├── parser.py
├── models.py
├── rule_engine.py
├── data/
│   ├── telemetry.csv
│   └── rules.json
├── tests/
│   └── test_rule_engine.py
├── requirements.txt
└── README.md
```
