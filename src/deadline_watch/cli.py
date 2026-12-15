"""Command-line interface for deadline-watch."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .core import load_deadlines, render_ics, render_report


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="deadline-watch",
        description="Report overdue / upcoming bills and deadlines from a CSV or JSON file.",
    )
    parser.add_argument("input", type=Path, help="deadlines file (.csv or .json)")
    parser.add_argument(
        "--within", type=int, default=7, metavar="DAYS",
        help="flag deadlines due within this many days (default: 7)",
    )
    parser.add_argument("--ics", type=Path, help="also write an .ics calendar file here")
    parser.add_argument(
        "--today", help="treat this ISO date as today (default: system date); useful for testing"
    )
    parser.add_argument(
        "--fail-on-overdue", action="store_true",
        help="exit 1 if anything is overdue (handy in scripts/cron)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if not args.input.is_file():
        print(f"error: input not found: {args.input}", file=sys.stderr)
        return 2
    if args.within < 0:
        print("error: --within must be >= 0", file=sys.stderr)
        return 2
    try:
        today = date.fromisoformat(args.today) if args.today else date.today()
    except ValueError:
        print(f"error: --today must be an ISO date, got {args.today!r}", file=sys.stderr)
        return 2
    try:
        deadlines = load_deadlines(args.input)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    sys.stdout.write(render_report(deadlines, today, args.within))
    if args.ics:
        args.ics.write_text(render_ics(deadlines, today), encoding="utf-8", newline="")
        print(f"wrote {args.ics}")
    if args.fail_on_overdue and any(
        not d.recurrence and d.due < today for d in deadlines
    ):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
