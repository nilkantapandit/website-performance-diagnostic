"""
Tiny SQLite store: ONE row per domain.

Each row holds
  - client details (autofilled next time),
  - `curr`  : the metrics used as "Current" in the latest report,
  - `prev`  : the metrics used as "Previous" in that same report,
  - `period`: the reporting period that report was for.

Saving a report for a NEW period overwrites the row (the old `curr` becomes the
next report's "previous"). Re-generating the SAME period just refreshes the row,
so re-runs never push this month's numbers into "previous".
"""
import json
import os
import re
import sqlite3
from datetime import datetime
from urllib.parse import urlparse

DB_PATH = os.getenv("DB_PATH", os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "reports.db"))

METRICS = ["load", "lcp", "cls", "fid", "pagespeed", "broken", "sessions", "db"]
DETAIL_FIELDS = ["client", "prepared_by", "allocated_hours", "backup_email", "cms_version"]


def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _conn() as c:
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS sites (
                host            TEXT PRIMARY KEY,
                website         TEXT,
                client          TEXT,
                prepared_by     TEXT,
                allocated_hours TEXT,
                backup_email    TEXT,
                cms_version     TEXT,
                period          TEXT,
                curr            TEXT NOT NULL DEFAULT '{}',
                prev            TEXT NOT NULL DEFAULT '{}',
                est             TEXT NOT NULL DEFAULT '{}',
                updated_at      TEXT
            )
            """
        )


def normalize_host(raw):
    """'https://www.Example.com/path' -> 'example.com'"""
    raw = (raw or "").strip().lower()
    if not raw:
        return ""
    if "://" not in raw:
        raw = "https://" + raw
    host = urlparse(raw).netloc.split("@")[-1].split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _norm_period(p):
    return re.sub(r"\s+", " ", (p or "").strip().lower())


def _row_to_dict(row):
    d = dict(row)
    for k in ("curr", "prev", "est"):
        d[k] = json.loads(d.get(k) or "{}")
    return d


def get_site(host):
    if not host:
        return None
    with _conn() as c:
        row = c.execute("SELECT * FROM sites WHERE host = ?", (host,)).fetchone()
    return _row_to_dict(row) if row else None


def list_hosts():
    with _conn() as c:
        rows = c.execute("SELECT host, client FROM sites ORDER BY host").fetchall()
    return [{"host": r["host"], "client": r["client"] or ""} for r in rows]


def list_sites_detail():
    """Saved domains with what the bulk page needs to show."""
    with _conn() as c:
        rows = c.execute(
            "SELECT host, website, client, period, curr, updated_at FROM sites ORDER BY client, host"
        ).fetchall()
    out = []
    for r in rows:
        curr = json.loads(r["curr"] or "{}")
        out.append({
            "host": r["host"],
            "website": r["website"] or r["host"],
            "client": r["client"] or "",
            "period": r["period"] or "",
            "sessions": curr.get("sessions", ""),
            "db": curr.get("db", ""),
            "updated_at": r["updated_at"] or "",
        })
    return out


def delete_site(host):
    with _conn() as c:
        c.execute("DELETE FROM sites WHERE host = ?", (host,))


def prefill(host, period=""):
    """What the form should autofill for this domain + period."""
    site = get_site(host)
    if not site:
        return {"found": False}

    same_period = bool(period) and _norm_period(period) == _norm_period(site["period"])
    # Same period -> the user is re-running that month, so "previous" stays as it was.
    # New period  -> last report's "current" becomes this report's "previous".
    prev = site["prev"] if same_period else site["curr"]

    return {
        "found": True,
        "host": host,
        "website": site["website"],
        "details": {k: site.get(k) or "" for k in DETAIL_FIELDS},
        "prev": {m: prev.get(m, "") for m in METRICS},
        "est": site["est"],
        "last_period": site["period"] or "",
        "same_period": same_period,
    }


def save_report(host, website, details, period, prev, curr, est):
    """Insert or overwrite this domain's row with the report that was just generated."""
    clean = lambda d: {k: ("" if d.get(k) is None else str(d.get(k))) for k in METRICS}
    with _conn() as c:
        c.execute(
            """
            INSERT INTO sites (host, website, client, prepared_by, allocated_hours,
                               backup_email, cms_version, period, curr, prev, est, updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(host) DO UPDATE SET
                website=excluded.website, client=excluded.client,
                prepared_by=excluded.prepared_by, allocated_hours=excluded.allocated_hours,
                backup_email=excluded.backup_email, cms_version=excluded.cms_version,
                period=excluded.period, curr=excluded.curr, prev=excluded.prev,
                est=excluded.est, updated_at=excluded.updated_at
            """,
            (
                host,
                website,
                details.get("client", ""),
                details.get("prepared_by", ""),
                details.get("allocated_hours", ""),
                details.get("backup_email", ""),
                details.get("cms_version", ""),
                period,
                json.dumps(clean(curr)),
                json.dumps(clean(prev)),
                json.dumps(est),
                datetime.now().isoformat(timespec="seconds"),
            ),
        )
