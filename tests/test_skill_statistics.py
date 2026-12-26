"""A coverage question must not require an unbounded SQL parameter or a writable store."""

import sqlite3

import pytest

from helpers import T, make_job
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts


@pytest.fixture
def sample(jobs_db, text_db, monkeypatch):
    monkeypatch.setattr(q, "now_ts", lambda: T(6))
    rows = [make_job(i, description=f"职责 {i}", company="甲" if i % 2 else "乙",
                     apply_end="2026-10-05" if i % 3 == 0 else None,
                     recruit_type="social" if i % 5 else "intern") for i in range(1, 1401)]
    ingest_run(jobs_db, "s1", rows, ts=T(5))
    upsert_texts(text_db, rows, ts=T(4))
    jobs_db.execute("UPDATE job SET closed_at=? WHERE id='s1:1'", (T(5),))
    text_db.execute("UPDATE job_text SET fetched_at=? WHERE job_id='s1:2'", (T(3),))
    text_db.execute("UPDATE job_text SET description='' WHERE job_id='s1:5'")
    text_db.execute("DELETE FROM job_text WHERE job_id='s1:7'")
    text_db.execute("INSERT INTO job_text VALUES ('import:orphan', '无对应岗位', NULL, ?)", (T(1),))
    for db in (jobs_db, text_db):
        db.commit()
        db.execute("PRAGMA query_only=ON")
    return jobs_db, text_db


def test_summary_never_binds_the_entire_visible_workforce_as_one_parameter(sample):
    jobs, text = sample
    original = text.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 4096)
    try:
        summary = q.data_summary(jobs, text)
    finally:
        text.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, original)
    assert summary["open_jobs"] == 933 and summary["with_jd_text"] == 931
    assert summary["recorded_open_jobs"] == 1399 and summary["expired_hidden"] == 466
    assert summary["jd_observation"] == {
        "fresh_48h": 930, "older_than_48h": 1, "oldest": T(3), "newest": T(4)}
    assert summary["companies"] == 2
    for key in ("by_record_kind", "by_source_kind", "by_recruit_type"):
        assert sum(summary[key].values()) == summary["open_jobs"]


def test_inventory_and_text_counts_have_bounded_query_counts(sample):
    jobs, text = sample
    events = []
    for db in sample:
        db.set_trace_callback(events.append)
    before = [db.total_changes for db in sample]
    summary = q.data_summary(jobs, text)
    assert summary["fields"]["cities"] == 1.0
    assert [db.total_changes for db in sample] == before
    assert len([s for s in events if "FROM job " in s]) <= 3
    assert not any("s1:1400" in s for s in events)


def test_no_text_store_and_no_matching_text_have_different_results(sample):
    jobs, _ = sample
    without = q.data_summary(jobs)
    assert without["jd_observation"] is None and without["with_jd_text"] is None
    jobs.execute("PRAGMA query_only=OFF")
    jobs.execute("UPDATE job SET closed_at=?", (T(5),))
    jobs.execute("PRAGMA query_only=ON")
    empty = q.data_summary(*sample)
    assert empty["with_jd_text"] == empty["open_jobs"] == empty["companies"] == 0
    assert empty["by_recruit_type"] == {}
    assert empty["jd_observation"] == {
        "fresh_48h": 0, "older_than_48h": 0, "oldest": None, "newest": None}
