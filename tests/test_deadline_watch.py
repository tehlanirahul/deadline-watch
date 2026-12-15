import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from deadline_watch.cli import main
from deadline_watch.core import Deadline, advance, load_deadlines, next_due, render_ics, render_report

TODAY = date(2026, 1, 12)


class TestRecurrence(unittest.TestCase):
    def test_monthly_rolls_forward(self):
        item = Deadline("Rent", date(2025, 11, 1), recurrence="monthly")
        self.assertEqual(next_due(item, TODAY).due, date(2026, 2, 1))

    def test_month_end_clamps(self):
        self.assertEqual(advance(date(2026, 1, 31), "monthly"), date(2026, 2, 28))

    def test_weekly_and_yearly(self):
        self.assertEqual(advance(date(2026, 1, 5), "weekly"), date(2026, 1, 12))
        self.assertEqual(advance(date(2026, 3, 15), "yearly"), date(2027, 3, 15))

    def test_one_off_overdue_stays_put(self):
        item = Deadline("Tax filing", date(2026, 1, 1))
        self.assertEqual(next_due(item, TODAY).due, date(2026, 1, 1))
        self.assertEqual(item.status(TODAY, 7), "overdue")


class TestReportAndIcs(unittest.TestCase):
    def setUp(self):
        self.items = [
            Deadline("Old bill", date(2026, 1, 2), "$40"),
            Deadline("Soon bill", date(2026, 1, 16), "$25", "monthly"),
            Deadline("Far bill", date(2026, 6, 1), "$99"),
        ]

    def test_report_groups(self):
        report = render_report(self.items, TODAY, 7)
        self.assertIn("OVERDUE (1)", report)
        self.assertIn("DUE WITHIN 7 DAYS (1)", report)
        self.assertIn("UPCOMING (1)", report)
        self.assertIn("Old bill", report)

    def test_ics_has_events_and_rrule(self):
        ics = render_ics(self.items, TODAY)
        self.assertEqual(ics.count("BEGIN:VEVENT"), 3)
        self.assertIn("RRULE:FREQ=MONTHLY", ics)
        self.assertIn("DTSTART;VALUE=DATE:20260116", ics)


class TestLoadingAndCli(unittest.TestCase):
    def test_load_csv_and_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "d.csv"
            csv_path.write_text("name,amount,due,recurrence\nRent,$100,2026-01-01,monthly\n")
            self.assertEqual(load_deadlines(csv_path)[0].name, "Rent")
            json_path = Path(tmp) / "d.json"
            json_path.write_text('[{"name": "Rent", "due": "2026-01-01"}]')
            self.assertEqual(load_deadlines(json_path)[0].due, date(2026, 1, 1))

    def test_invalid_recurrence_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "d.json"
            path.write_text('[{"name": "X", "due": "2026-01-01", "recurrence": "fortnightly"}]')
            with self.assertRaises(ValueError):
                load_deadlines(path)

    def test_cli_with_ics_and_fail_on_overdue(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "d.csv"
            src.write_text("name,amount,due\nOld bill,$40,2026-01-02\n")
            ics = Path(tmp) / "out.ics"
            code = main([str(src), "--today", "2026-01-12", "--ics", str(ics),
                         "--fail-on-overdue"])
            self.assertEqual(code, 1)
            self.assertIn("BEGIN:VCALENDAR", ics.read_text())


if __name__ == "__main__":
    unittest.main()
