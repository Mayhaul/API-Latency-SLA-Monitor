# API Latency SLA Monitor

**Wissen Technology | Campus Assessment**

A Python CLI tool that analyzes historical API telemetry against configurable monitoring rules and generates alerts. This is an offline analysis tool, not a live monitoring service.

## Features

- Reads historical telemetry from CSV and rule definitions from JSON.
- Evaluates records chronologically, regardless of CSV row order.
- Supports four monitoring rules: SLA breach, percentage spike, error-budget burn, and p95 volatility.
- Supports endpoint-specific rules and the wildcard endpoint `*`.
- Handles duplicate daily observations through daily aggregation.
- Produces deterministic, chronologically sorted alerts.
- Uses only the Python standard library at runtime.

## Requirements

- Python 3.10+
- `pytest` for running tests.

## Running the Project

From the repository root:

```bash
python main.py --telemetry data/telemetry.csv --rules data/rules.json
```

To save the alerts to a file:

```bash
python main.py --telemetry data/telemetry.csv --rules data/rules.json --output alerts.txt
```

Run the test suite:

```bash
python -m pip install -r requirements.txt
python -m pytest
```

## Input Formats

**Telemetry CSV**

The CSV must contain the following columns:

| Column | Description |
|---|---|
| `date` | Observation date (`YYYY-MM-DD`) |
| `endpoint` | API endpoint |
| `response_time_ms` | Average response time in milliseconds |
| `error_rate` | Error rate as a decimal between 0 and 1 |
| `p95_ms` | 95th-percentile response time in milliseconds |

Multiple observations for the same endpoint on the same date are averaged before evaluation.

**Rules JSON**

The JSON file contains a top-level `rules` array. Each rule defines an `id`, `type`, and `threshold`. Optional fields include `endpoint`, `window_days`, and `consecutive_days`.

Supported rule types:

| Rule | Behaviour |
|---|---|
| `sla_breach` | Triggers when response time exceeds the threshold for the configured number of consecutive calendar days. |
| `pct_spike` | Compares the current day's response time against the average of the preceding window. |
| `error_budget_burn` | Triggers when the average error rate over a trailing window exceeds the threshold. |
| `p95_volatility` | Triggers when the difference between the highest and lowest p95 values within a trailing window exceeds the threshold. |

Incomplete trailing windows are skipped. Missing dates are not treated as observations, and percentage spikes are skipped when the baseline is zero.

## Output

Alerts follow this format:

```text
YYYY-MM-DD  RULE_ID  ENDPOINT  RULE_DESCRIPTION
```

No output is produced when no rules are triggered. Invalid input results in an error message and a non-zero exit code.

## Design Decisions

- **Daily aggregation:** Groups observations by endpoint and date, averaging their metrics before evaluation.
- **Calendar-based evaluation:** Consecutive-day rules and trailing windows account for missing dates.
- **Separation of concerns:** Parsing, data models, and rule evaluation are kept in separate modules.
- **Deterministic results:** Input row order does not affect the final alert output.
- **Validation:** Rejects malformed dates, missing columns, invalid metrics, non-finite values, and unsupported rule configurations.

## AI Assistance and What I Changed

I used an AI assistant to help review the rule-engine design, explore edge cases, and generate test cases. Some of the prompts included:

- "Review this telemetry rule engine for edge cases in real-world data."
- "Include tests for duplicate daily observations, independent endpoint evaluation, incomplete trailing windows, and invalid input."
- "Why should changing the input row order not change the output?"
- "What exactly should p95 volatility measure within a window?"

**One issue the AI assistant initially missed was duplicate observations on the same date.**

Initially, our sample data contained observations from different dates, with only one observation per endpoint per day. While adding more test cases, I copied an existing test case and changed its metric values but accidentally kept the same date.

That made me realise we had not considered the possibility of multiple observations for the same endpoint on the same day.

Consider the SLA breach rule. It tracks the number of consecutive calendar days on which response time exceeds a configured threshold. If multiple observations from the same day are treated as separate days, the program could incorrectly count them as consecutive breaches even though only one calendar day had passed.

The AI assistant had not accounted for this scenario in its initial implementation. I identified it while expanding the test suite and added a test to reproduce the issue.

To address it, we introduced **daily aggregation**. Observations belonging to the same endpoint and calendar date are grouped together, and their metrics are averaged before rule evaluation.

This ensures that multiple observations on one day contribute to a single daily metric rather than being incorrectly counted as multiple days.

## Project Structure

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
