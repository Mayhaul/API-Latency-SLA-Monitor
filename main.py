"""Command-line entry point for API Latency SLA Monitor."""
from __future__ import annotations

import argparse
import sys

from parser import load_rules, load_telemetry
from rule_engine import evaluate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="API Latency SLA Monitor",
        description="Analyze historical API telemetry and report SLA alerts.",
    )
    parser.add_argument("--telemetry", required=True, help="Path to telemetry CSV")
    parser.add_argument("--rules", required=True, help="Path to rules JSON")
    parser.add_argument(
        "--output", help="Optional path for the alert report (defaults to stdout)"
    )
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        telemetry = load_telemetry(args.telemetry)
        rules = load_rules(args.rules)
        alerts = evaluate(telemetry, rules)
        report = "\\n".join(alert.format() for alert in alerts)
        if report:
            report += "\\n"
        if args.output:
            with open(args.output, "w", encoding="utf-8") as output_file:
                output_file.write(report)
        else:
            sys.stdout.write(report)
        return 0
    except (OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
