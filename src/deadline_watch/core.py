"""Deadline tracking logic: loading, recurrence, reporting, .ics export."""

from __future__ import annotations

import calendar
import csv
import json
import re
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

RECURRENCES = ("daily", "weekly", "monthly", "yearly")


@dataclass
class Deadline:
    name: str
    due: date
    amount: str = ""
    recurrence: str = ""  # one of RECURRENCES, or "" for one-off
    notes: str = ""

    def status(self, today: date, within_days: int) -> str:
        """One of: overdue, due-soon, upcoming."""
        delta = (self.due - today).days
        if delta < 0:
            return "overdue"
        if delta <= within_days:
            return "due-soon"
        return "upcoming"


def _add_months(day: date, months: int) -> date:
    month = day.month - 1 + months
    year = day.year + month // 12
    month = month % 12 + 1
    # Clamp to the last valid day of the target month (Jan 31 -> Feb 28).
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day.day, last_day))


def advance(day: date, recurrence: str) -> date:
    """Return the next occurrence after *day* for a recurrence rule."""
    if recurrence == "daily":
        return day + timedelta(days=1)
    if recurrence == "weekly":
        return day + timedelta(weeks=1)
    if recurrence == "monthly":
        return _add_months(day, 1)
    if recurrence == "yearly":
        return _add_months(day, 12)
    raise ValueError(f"unknown recurrence {recurrence!r}")


def next_due(deadline: Deadline, today: date) -> Deadline:
    """Roll a recurring deadline forward to its first occurrence >= today.

    One-off deadlines are returned unchanged (so overdue ones stay visible).
    """
    if not deadline.recurrence:
        return deadline
    due = deadline.due
    while due < today:
        due = advance(due, deadline.recurrence)
    return Deadline(deadline.name, due, deadline.amount, deadline.recurrence, deadline.notes)


def _parse_row(row: dict[str, Any], source: str) -> Deadline:
    name = str(row.get("name", "")).strip()
    raw_due = str(row.get("due", row.get("due_date", ""))).strip()
    if not name or not raw_due:
        raise ValueError(f"{source}: every entry needs 'name' and 'due' (got {row!r})")
    try:
        due = date.fromisoformat(raw_due)
    except ValueError as exc:
        raise ValueError(f"{source}: {name!r} has invalid due date {raw_due!r} "
                         "(expected YYYY-MM-DD)") from exc
    recurrence = str(row.get("recurrence", "") or "").strip().lower()
    if recurrence and recurrence not in RECURRENCES:
        raise ValueError(f"{source}: {name!r} recurrence must be one of "
                         f"{', '.join(RECURRENCES)} (got {recurrence!r})")
    return Deadline(
        name=name,
        due=due,
        amount=str(row.get("amount", "") or "").strip(),
        recurrence=recurrence,
        notes=str(row.get("notes", "") or "").strip(),
    )


def load_deadlines(path: Path) -> list[Deadline]:
    """Load deadlines from a .csv (header row) or .json (list of objects)."""
    suffix = path.suffix.lower()
    if suffix == ".csv":
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ValueError(f"{path}: CSV file has no header row")
            rows = [dict(row) for row in reader]
    elif suffix == ".json":
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}: invalid JSON ({exc})") from exc
        if not isinstance(raw, list):
            raise ValueError(f"{path}: expected a JSON list of deadlines")
        rows = raw
    else:
        raise ValueError(f"unsupported file type {suffix!r}; use .csv or .json")
    if not rows:
        raise ValueError(f"{path}: no deadlines found")
    return [_parse_row(row, str(path)) for row in rows]


def render_report(deadlines: list[Deadline], today: date, within_days: int) -> str:
    """Plain-text report grouped overdue / due soon / upcoming."""
    rolled = sorted((next_due(d, today) for d in deadlines), key=lambda d: d.due)
    groups = {"overdue": [], "due-soon": [], "upcoming": []}
    for item in rolled:
        groups[item.status(today, within_days)].append(item)

    def line(item: Deadline) -> str:
        delta = (item.due - today).days
        when = ("today" if delta == 0 else
                f"in {delta} day(s)" if delta > 0 else f"{-delta} day(s) ago")
        amount = f" — {item.amount}" if item.amount else ""
        recur = f" ({item.recurrence})" if item.recurrence else ""
        return f"  {item.due.isoformat()}  {item.name}{amount}{recur} [{when}]"

    out = [f"Deadlines as of {today.isoformat()} (window: {within_days} days)"]
    for key, title in (("overdue", "OVERDUE"),
                       ("due-soon", f"DUE WITHIN {within_days} DAYS"),
                       ("upcoming", "UPCOMING")):
        out.append(f"\n{title} ({len(groups[key])})")
        if groups[key]:
            out.extend(line(item) for item in groups[key])
        else:
            out.append("  (none)")
    return "\n".join(out) + "\n"


def _ics_escape(text: str) -> str:
    return (text.replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def render_ics(deadlines: list[Deadline], today: date) -> str:
    """Render an iCalendar (.ics) file with one all-day event per deadline.

    Recurring deadlines use RRULE so calendar apps roll them forward.
    """
    rrule = {"daily": "DAILY", "weekly": "WEEKLY", "monthly": "MONTHLY", "yearly": "YEARLY"}
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0",
             "PRODID:-//deadline-watch//deadline-watch 0.1//EN"]
    stamp = today.strftime("%Y%m%dT000000Z")
    for item in sorted(deadlines, key=lambda d: d.due):
        uid = re.sub(r"[^A-Za-z0-9]+", "-", item.name.lower()).strip("-")
        summary = item.name + (f" — {item.amount}" if item.amount else "")
        lines += [
            "BEGIN:VEVENT",
            f"UID:{uid}-{item.due.isoformat()}@deadline-watch",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{item.due.strftime('%Y%m%d')}",
            f"SUMMARY:{_ics_escape(summary)}",
        ]
        if item.recurrence:
            lines.append(f"RRULE:FREQ={rrule[item.recurrence]}")
        if item.notes:
            lines.append(f"DESCRIPTION:{_ics_escape(item.notes)}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"
