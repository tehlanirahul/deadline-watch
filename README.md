# deadline-watch

Track bills and deadlines in a plain CSV or JSON file, see what is overdue
or due soon, and export everything to an `.ics` calendar file. No
dependencies, Python standard library only.

## Why

Due dates live in too many places: utility portals, bank statements, lease
documents, renewal emails. A full budgeting app is overkill when all you
need is "what needs paying, and by when?" deadline-watch keeps the list in a
file you own and can edit in any spreadsheet, understands recurrence
(monthly rent, yearly insurance), and can hand the whole list to your
calendar app as an `.ics` file.

## Install

```bash
git clone https://github.com/tehlanirahul/deadline-watch.git
cd deadline-watch
pip install .
```

Or run it without installing, from the repo root:

```bash
PYTHONPATH=src python -m deadline_watch --help
```

Requires Python 3.10 or newer.

## Usage

Keep your deadlines in a CSV (see
[examples/deadlines.csv](examples/deadlines.csv)):

```csv
name,amount,due,recurrence,notes
Rent,"$1,850",2026-01-01,monthly,Paid by e-transfer
Electricity bill,$86.40,2026-01-20,,Utility account
Car insurance,$412.00,2026-03-15,yearly,Renewal quote arrives a month early
```

JSON works too — a list of objects with the same field names. Only `name`
and `due` (ISO `YYYY-MM-DD`) are required. `recurrence` is one of `daily`,
`weekly`, `monthly`, `yearly`, or empty for one-offs.

```bash
deadline-watch examples/deadlines.csv --within 14 --today 2026-01-12
```

```text
Deadlines as of 2026-01-12 (window: 14 days)

OVERDUE (0)
  (none)

DUE WITHIN 14 DAYS (2)
  2026-01-16  Credit card minimum — $25.00 (monthly) [in 4 day(s)]
  2026-01-20  Electricity bill — $86.40 [in 8 day(s)]

UPCOMING (4)
  2026-02-01  Rent — $1,850 (monthly) [in 20 day(s)]
  2026-02-05  Gym membership — $39.00 (monthly) [in 24 day(s)]
  2026-03-15  Car insurance — $412.00 (yearly) [in 62 day(s)]
  2026-06-30  Passport renewal [in 169 day(s)]
```

Recurring deadlines roll forward to their next occurrence automatically
(month-end dates clamp sensibly: Jan 31 monthly becomes Feb 28). One-off
deadlines stay put, so overdue items remain visible until you deal with
them.

### Calendar export

```bash
deadline-watch examples/deadlines.csv --ics deadlines.ics
```

Writes one all-day event per deadline; recurring items use `RRULE`, so
Google Calendar, Apple Calendar, and Outlook roll them forward natively.

### Scripting

`--fail-on-overdue` exits with code 1 when a one-off deadline is overdue —
handy in cron jobs and shell prompts. `--today` overrides the system date
for reproducible output.

## Features

- CSV or JSON input; only `name` and `due` are required
- Daily/weekly/monthly/yearly recurrence with month-end clamping
- Overdue / due-soon / upcoming report with a configurable window
- `.ics` export with `RRULE` for recurring items
- Clear errors for malformed rows (bad dates, unknown recurrence)
- Zero dependencies; Python 3.10+

## Development

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see [LICENSE](LICENSE).
