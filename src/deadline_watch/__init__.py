"""deadline-watch: track bills and deadlines, report what's due, export .ics."""

from .core import Deadline, load_deadlines, next_due, render_ics, render_report

__version__ = "0.1.0"
__all__ = ["Deadline", "load_deadlines", "next_due", "render_ics", "render_report", "__version__"]
