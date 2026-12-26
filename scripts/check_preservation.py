"""Recompute the public release proof from two unmodified sets of SQLite files."""

import argparse
import json
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

from jobradar.core.queries import data_as_of, field_coverage
from jobradar.store.validate import validate_database
from jobradar.timeutil import parse_ts, shanghai_date

FILES = {"jobs": "jobs.db", "text": "jd_text.db", "calendar": "calendar.db"}
PROTECTED = """
    WITH protected AS (
        SELECT DISTINCT source_id FROM prior.job
        EXCEPT SELECT source_id FROM main.source_run WHERE status='ok' AND ts>?
    )
"""


def _uri(path):
    return path.resolve(strict=True).as_uri() + "?mode=ro"


def _verify(home):
    for kind, name in FILES.items():
        with closing(sqlite3.connect(_uri(home / name), uri=True)) as conn:
            validate_database(conn, kind)
            if kind == "text":
                conn.execute("SELECT job_id, requirements, description FROM job_text LIMIT 0")


def _counts(db, before):
    def count(sql):
        return db.execute(sql).fetchone()[0]

    def unchanged(query):
        return db.execute(PROTECTED + query, (before,)).fetchone()[0]

    counts = {
        "previous_jobs": count("SELECT COUNT(*) FROM prior.job"),
        "previous_events": count("SELECT COUNT(*) FROM prior.job_event"),
        "previous_jd_links": count("SELECT COUNT(*) FROM old_text.job_text"),
        "unrefreshed_sources": unchanged("SELECT COUNT(*) FROM protected"),
    }
    if not min(counts[k] for k in ("previous_jobs", "previous_events", "previous_jd_links")):
        raise ValueError("An empty baseline cannot prove history preservation")
    issues = {}
    missing, first_seen, identity = db.execute("""
        SELECT SUM(j.id IS NULL), SUM(j.id IS NOT NULL AND j.first_seen IS NOT p.first_seen),
               SUM(j.id IS NOT NULL AND (j.source_id IS NOT p.source_id OR j.source_job_id IS NOT p.source_job_id))
        FROM prior.job p LEFT JOIN main.job j ON j.id=p.id
    """).fetchone()
    issues.update(missing_ids=missing, changed_first_seen=first_seen, changed_job_identity=identity)
    issues["lost_or_changed_events"] = count("""
        SELECT COUNT(*) FROM prior.job_event p LEFT JOIN main.job_event e ON e.id=p.id
        WHERE e.id IS NULL OR e.job_id IS NOT p.job_id OR e.ts IS NOT p.ts OR e.type IS NOT p.type OR e.diff IS NOT p.diff
    """)
    issues["missing_jd_links"] = count("""
        SELECT COUNT(*) FROM old_text.job_text p LEFT JOIN new_text.job_text n ON n.job_id=p.job_id
        WHERE n.job_id IS NULL
    """)
    # Compare every column of every previously known row. A later failure or
    # rejection is never permission to edit the record or its text timestamp.
    issues["changed_unrefreshed_job_rows"] = unchanged("""
        SELECT COUNT(*) FROM (
            SELECT * FROM prior.job WHERE source_id IN protected
            EXCEPT SELECT * FROM main.job WHERE source_id IN protected
        )
    """)
    issues["added_unrefreshed_jobs"] = unchanged("""
        SELECT COUNT(*) FROM main.job j LEFT JOIN prior.job p ON p.id=j.id
        WHERE j.source_id IN protected AND p.id IS NULL
    """)
    issues["changed_unrefreshed_text_rows"] = unchanged("""
        SELECT COUNT(*) FROM prior.job j
        LEFT JOIN old_text.job_text p ON p.job_id=j.id
        LEFT JOIN new_text.job_text n ON n.job_id=j.id
        WHERE j.source_id IN protected AND (
            p.job_id IS NOT n.job_id OR p.description IS NOT n.description
            OR p.requirements IS NOT n.requirements OR p.fetched_at IS NOT n.fetched_at)
    """)
    return counts, issues


def _statistics(db, today):
    n, text = db.execute("""
        SELECT COUNT(*), SUM(COALESCE(t.description, '')!='' OR COALESCE(t.requirements, '')!='')
        FROM main.job j LEFT JOIN new_text.job_text t ON t.job_id=j.id
        WHERE j.closed_at IS NULL AND (j.apply_end IS NULL OR j.apply_end>=?)
    """, (today,)).fetchone()
    entries, manual = db.execute("SELECT COUNT(*), SUM(origin='manual') FROM cal.entry").fetchone()
    return {"total_jobs": db.execute("SELECT COUNT(*) FROM main.job").fetchone()[0],
            "events": db.execute("SELECT COUNT(*) FROM main.job_event").fetchone()[0],
            "visible_jobs": n, "with_jd_text": text or 0,
            "jd_links": db.execute("SELECT COUNT(*) FROM new_text.job_text").fetchone()[0],
            "calendar_entries": entries, "calendar_manual": manual or 0}


def compare(previous, current, *, count_as_of):
    """Return only counts and dates. Neither archive is opened with migration enabled."""
    if previous.resolve() == current.resolve():
        raise ValueError("Two distinct archives are required")
    _verify(previous)
    _verify(current)
    with closing(sqlite3.connect(_uri(current / "jobs.db"), uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("ATTACH ? AS prior", (_uri(previous / "jobs.db"),))
        db.execute("ATTACH ? AS old_text", (_uri(previous / "jd_text.db"),))
        db.execute("ATTACH ? AS new_text", (_uri(current / "jd_text.db"),))
        db.execute("ATTACH ? AS cal", (_uri(current / "calendar.db"),))
        before = db.execute("SELECT MAX(ts) FROM prior.source_run WHERE status='ok'").fetchone()[0]
        after = data_as_of(db)
        if not before or not after or parse_ts(before) >= parse_ts(after):
            raise ValueError("Expected a newer observation in the release snapshot")
        if date.fromisoformat(count_as_of).isoformat() != count_as_of or count_as_of < shanghai_date(after):
            raise ValueError("Invalid count date")
        counts, issues = _counts(db, before)
        return {"previous_data_as_of": before, "data_as_of": after, "count_as_of": count_as_of,
                "all_preserved": all(type(n) is int and n == 0 for n in issues.values()),
                "preservation": {**counts, **issues}, "statistics": _statistics(db, count_as_of),
                "fields": field_coverage(db, today=count_as_of)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous", required=True, type=Path)
    parser.add_argument("--current", required=True, type=Path)
    parser.add_argument("--count-as-of", required=True)
    args = parser.parse_args()
    report = compare(args.previous, args.current, count_as_of=args.count_as_of)
    print(json.dumps(report, sort_keys=True, indent=2))
    if not report["all_preserved"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
