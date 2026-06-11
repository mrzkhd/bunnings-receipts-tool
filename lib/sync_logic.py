"""Pure helpers for the sync flow: window computation, guards, log redaction."""
import datetime as _dt
import re

MAX_PAGES = 200
DEFAULT_EARLIEST = "2019-01-01T00:00:00"


def _minus_days(iso_date, days):
    d = _dt.date.fromisoformat(iso_date[:10])
    return (d - _dt.timedelta(days=days)).isoformat() + "T00:00:00"


def _plus_one_day(iso_date):
    d = _dt.date.fromisoformat(iso_date[:10])
    return (d + _dt.timedelta(days=1)).isoformat() + "T00:00:00"


def compute_window(state, today, full):
    """Return (start_iso, end_iso) for the transactions search body.

    end = today + 1 day. start = earliest default on first run / --full,
    else latest_receipt - 3 days (overlap is fine; dedupe by ref).
    """
    end = _plus_one_day(today)
    if full or not state.get("latest_receipt"):
        return DEFAULT_EARLIEST, end
    return _minus_days(state["latest_receipt"], 3), end


_SECRET_RE = re.compile(
    r"(Bearer\s+)\S+|(clientid:\s*)\S+|(token=)\S+|(cookie:\s*)\S+",
    re.I)


def redact(s):
    def repl(m):
        prefix = next(g for g in m.groups() if g)
        return prefix + "***"
    return _SECRET_RE.sub(repl, s)
