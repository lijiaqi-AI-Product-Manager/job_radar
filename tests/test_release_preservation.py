"""Check two independent archive generations. Never compare live user databases."""

import importlib.util
import json
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from helpers import T, make_job
from jobradar.pipeline.calendar import ManualEntry, build
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def audit():
    path = ROOT / "scripts/check_preservation.py"
    assert path.exists()
    module = importlib.util.spec_from_file_location("check_preservation", path)
    checker = importlib.util.module_from_spec(module)
    module.loader.exec_module(checker)
    return checker


def make_archive(folder, current):
    folder.mkdir()
    one = make_job(1, requirements="sample-a", apply_end="2026-10-02")
    two = make_job(2, requirements="sample-b", source_id="s2")
    with closing(connect(folder / "jobs.db", "jobs")) as jobs, \
            closing(connect(folder / "jd_text.db", "text")) as texts, \
            closing(connect(folder / "calendar.db", "calendar")) as calendar:
        for row in [one, two]:
            ingest_run(jobs, row.source_id, [row], ts=T(1))
        upsert_texts(texts, [one, two], ts=T(1))
        if current:
            ingest_run(jobs, "s1", [], ts=T(3), ok=False, error="sample-raw-error")
            now = [make_job(2, source_id="s2", requirements="updated"), make_job(3, source_id="s2")]
            ingest_run(jobs, "s2", now, ts=T(3))
            upsert_texts(texts, now, ts=T(3))
        manual = [ManualEntry(id="t", group="腾讯", project_type="秋招", as_of="2026-10-01",
                              source={"name": "test", "type": "official_site"})]
        build(calendar, jobs, manual=manual, sources=[], targets={"sectors": {}}, ts=T(3 if current else 1))
        jobs.commit()
        texts.commit()
        calendar.commit()


@pytest.fixture
def pair(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    make_archive(old, False)
    make_archive(new, True)
    return old, new


def run(audit, pair):
    return audit.compare(*pair, count_as_of="2026-10-03")


def update(pair, database, statement):
    with closing(sqlite3.connect(pair[1] / database)) as conn:
        conn.execute(statement)
        conn.commit()


def test_report_is_deterministic_and_read_only(audit, pair):
    before = {path: path.read_bytes() for p in pair for path in p.iterdir()}
    result = run(audit, pair)
    assert result["all_preserved"] and result["data_as_of"] == T(3)
    assert result["previous_data_as_of"] == T(1)
    assert result == run(audit, pair)
    assert before == {path: path.read_bytes() for p in pair for path in p.iterdir()}
    raw = json.dumps(result, ensure_ascii=False)
    assert "sample-" not in raw and str(pair[0]) not in raw


def test_archive_statistics_follow_the_pinned_date_not_wall_clock(audit, pair):
    info = run(audit, pair)["statistics"]
    assert info["total_jobs"] == 3 and info["visible_jobs"] == 2
    assert info["calendar_manual"] == 1 and info["calendar_entries"] >= 1
    assert info["jd_links"] == 2 and info["with_jd_text"] == 1
    assert info["events"] >= 3


def test_refresh_preserves_identity_and_protects_failed_rows(audit, pair):
    counts = run(audit, pair)["preservation"]
    assert counts["previous_jobs"] == 2 and counts["previous_jd_links"] == 2
    assert counts["previous_events"] == 2 and counts["unrefreshed_sources"] == 1
    assert counts["changed_unrefreshed_job_rows"] == 0 and counts["changed_unrefreshed_text_rows"] == 0
    assert counts["lost_or_changed_events"] == counts["missing_jd_links"] == 0


@pytest.mark.parametrize(("db", "sql", "counter"), [
    ("jobs.db", "UPDATE job SET first_seen='2026-10-02T00:00:00Z' WHERE id='s2:2'", "changed_first_seen"),
    ("jobs.db", "UPDATE job SET source_job_id='20' WHERE id='s2:2'", "changed_job_identity"),
    ("jobs.db", "UPDATE job SET title='other' WHERE id='s1:1'", "changed_unrefreshed_job_rows"),
    ("jobs.db", "UPDATE job SET department=NULL WHERE id='s1:1'", "changed_unrefreshed_job_rows"),
    ("jobs.db", "UPDATE job SET miss_count=1 WHERE id='s1:1'", "changed_unrefreshed_job_rows"),
    ("jobs.db", "UPDATE job_event SET diff='{}' WHERE id=1", "lost_or_changed_events"),
    ("jobs.db", "DELETE FROM job_event WHERE id=1", "lost_or_changed_events"),
    ("jd_text.db", "DELETE FROM job_text WHERE job_id='s2:2'", "missing_jd_links"),
    ("jd_text.db", "UPDATE job_text SET description='added' WHERE job_id='s1:1'", "changed_unrefreshed_text_rows"),
    ("jd_text.db", "UPDATE job_text SET fetched_at='2026-10-02T00:00:00Z' WHERE job_id='s1:1'",
     "changed_unrefreshed_text_rows"),
])
def test_each_preservation_regression_blocks_the_claim(audit, pair, db, sql, counter):
    update(pair, db, sql)
    report = run(audit, pair)
    assert report["all_preserved"] is False and report["preservation"][counter] > 0


def test_replaced_identity_detected_even_without_a_drop_in_total(audit, pair):
    update(pair, "jobs.db", "UPDATE job SET id='s2:other' WHERE id='s2:2'")
    update(pair, "jobs.db", "UPDATE job_event SET job_id='s2:other' WHERE job_id='s2:2'")
    result = run(audit, pair)
    assert not result["all_preserved"] and result["preservation"]["missing_ids"] == 1


def test_missing_database_is_not_created_or_treated_as_empty(audit, pair):
    path = pair[1] / "jd_text.db"
    path.unlink()
    with pytest.raises((sqlite3.DatabaseError, FileNotFoundError)):
        run(audit, pair)
    assert not path.exists()


def test_reversed_archive_order_is_not_a_success(audit, pair):
    with pytest.raises(ValueError):
        run(audit, pair[::-1])


def test_a_snapshot_cannot_be_its_own_baseline(audit, pair):
    with pytest.raises(ValueError):
        run(audit, [pair[1], pair[1]])


def test_counts_before_the_snapshot_are_invalid(audit, pair):
    with pytest.raises(ValueError):
        audit.compare(*pair, count_as_of="2026-10-02")
