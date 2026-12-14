import csv
import json

import pytest

from parser import load_rules, load_telemetry


CSV_FIELDS = ["date", "endpoint", "response_time_ms", "error_rate", "p95_ms"]


def write_telemetry(tmp_path, rows, fields=CSV_FIELDS):
    path = tmp_path / "telemetry.csv"
    with path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def valid_row(**overrides):
    row = {
        "date": "2026-09-01",
        "endpoint": "/api",
        "response_time_ms": "200",
        "error_rate": "0.01",
        "p95_ms": "250",
    }
    row.update(overrides)
    return row


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("response_time_ms", "NaN"),
        ("response_time_ms", "Infinity"),
        ("error_rate", "NaN"),
        ("error_rate", "Infinity"),
        ("p95_ms", "NaN"),
        ("p95_ms", "Infinity"),
    ],
)
def test_non_finite_telemetry_metrics_are_rejected(tmp_path, column, value):
    path = write_telemetry(tmp_path, [valid_row(**{column: value})])

    with pytest.raises(ValueError, match="finite"):
        load_telemetry(path)


def test_negative_telemetry_metrics_are_rejected(tmp_path):
    path = write_telemetry(tmp_path, [valid_row(response_time_ms="-1")])

    with pytest.raises(ValueError, match="cannot be negative"):
        load_telemetry(path)


def test_error_rate_above_one_is_rejected(tmp_path):
    path = write_telemetry(tmp_path, [valid_row(error_rate="1.01")])

    with pytest.raises(ValueError, match="between 0 and 1"):
        load_telemetry(path)


def test_invalid_calendar_date_is_rejected(tmp_path):
    path = write_telemetry(tmp_path, [valid_row(date="2026-02-30")])

    with pytest.raises(ValueError, match="Invalid telemetry at CSV line 2"):
        load_telemetry(path)


def test_missing_csv_column_is_rejected(tmp_path):
    fields = [field for field in CSV_FIELDS if field != "p95_ms"]
    path = write_telemetry(tmp_path, [valid_row()], fields=fields)

    with pytest.raises(ValueError, match="missing required columns: p95_ms"):
        load_telemetry(path)


def test_empty_telemetry_file_is_rejected(tmp_path):
    path = write_telemetry(tmp_path, [])

    with pytest.raises(ValueError, match="contains no records"):
        load_telemetry(path)


@pytest.mark.parametrize("threshold", [float("nan"), float("inf")])
def test_non_finite_rule_threshold_is_rejected(tmp_path, threshold):
    path = tmp_path / "rules.json"
    path.write_text(
        json.dumps({
            "rules": [{
                "id": 1,
                "type": "sla_breach",
                "threshold": threshold,
                "consecutive_days": 2,
            }]
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="threshold must be finite"):
        load_rules(path)


def test_unknown_rule_type_is_rejected(tmp_path):
    path = tmp_path / "rules.json"
    path.write_text(
        json.dumps({
            "rules": [{"id": 1, "type": "unknown_rule", "threshold": 10}]
        }),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="unsupported type"):
        load_rules(path)
