"""来源目录、最新尝试、最近成功、岗位最后出现时间各自保留。"""

from argparse import Namespace

import pytest

from helpers import T, make_job
from jobradar import cli, local, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run


@pytest.fixture(autouse=True)
def fixed(monkeypatch):
    monkeypatch.setattr(q, "now_ts", lambda: T(5))
    monkeypatch.setattr(local, "now_ts", lambda: T(5))
    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "s1": {"enabled": True}, "paused": {"enabled": False},
    })


def test_never_substitute_missing_catalog_for_disabled(jobs_db):
    for sid in ["s1", "paused", "unknown"]:
        ingest_run(jobs_db, sid, [make_job(1, source_id=sid)], ts=T(4))
    rows = {r["source_id"]: r for r in q.search_jobs(jobs_db)}
    assert rows["s1"]["source_state"] == "enabled"
    assert rows["paused"]["source_state"] == "disabled"
    assert rows["unknown"]["source_state"] == "unknown"
    assert rows["unknown"]["source_enabled"] is None
    assert "来源目录" in "".join(rows["unknown"]["source_warnings"])
    assert not any("停用" in warning for warning in rows["unknown"]["source_warnings"])
    payload = local.envelope(jobs_db, list(rows.values()))
    assert payload["source_state_counts"] == {"enabled": 1, "disabled": 1, "unknown": 1}
    assert len(q.search_jobs(jobs_db, observed_only=True)) == 1


@pytest.mark.parametrize("mode", ["search", "detail", "compare"])
def test_latest_failure_keeps_earlier_observation_and_does_not_expose_error(jobs_db, mode):
    ingest_run(jobs_db, "s1", [make_job(1)], ts=T(4))
    ingest_run(jobs_db, "s1", [], ts=T(5), ok=False, error="fixture-internal")
    before = jobs_db.total_changes
    if mode == "search":
        row, = q.search_jobs(jobs_db)
    elif mode == "detail":
        row = q.get_job(jobs_db, None, "s1:1")
    else:
        row, = q.compare_roles(jobs_db, None, ["腾讯"], category="技术")["腾讯"]
    assert row["source_last_status"] == "failed"
    assert row["source_last_run"] == T(5) and row["source_last_ok"] == T(4)
    assert row["availability"] == "observed_recently"
    assert "最近一次" in "".join(row["source_warnings"]) and "fixture-internal" not in str(row)
    assert jobs_db.total_changes == before


def test_tied_run_clock_uses_the_latest_id(jobs_db):
    ingest_run(jobs_db, "s1", [make_job(1)], ts=T(5))
    assert ingest_run(jobs_db, "s1", [], ts=T(5)).status == "rejected"
    row = q.get_job(jobs_db, None, "s1:1")
    assert row["source_last_status"] == "rejected"
    assert any("拒收" in text for text in row["source_warnings"])
    assert row["source_last_ok"] == T(5)
    ingest_run(jobs_db, "s1", [make_job(1)], ts=T(5))
    assert q.get_job(jobs_db, None, "s1:1")["source_last_status"] == "ok"


def test_later_timestamp_is_not_a_zero_age_observation(jobs_db):
    ingest_run(jobs_db, "s1", [make_job(1)], ts=T(6))
    row = q.get_job(jobs_db, None, "s1:1")
    assert row["availability"] == "unconfirmed_clock"
    assert row["source_age_hours"] is None and row["job_age_hours"] is None
    assert row["source_stale"] and row["job_stale"]
    assert any("时间" in text for text in row["source_warnings"])
    assert q.search_jobs(jobs_db, observed_only=True) == []
    health, = q.data_status(jobs_db, now=T(5))
    assert health["age_hours"] is None and health["stale"] and health["clock_skew"]
    payload = local.envelope(jobs_db, [row])
    assert payload["snapshot_stale"] and payload["snapshot_clock_skew"] and payload["stale"]


def test_future_job_cannot_hide_behind_an_older_source_stamp(jobs_db):
    ingest_run(jobs_db, "s1", [make_job(1)], ts=T(4))
    jobs_db.execute("UPDATE job SET last_seen=?", (T(6),))
    row, = q.search_jobs(jobs_db)
    assert row["availability"] == "unconfirmed_clock"
    assert row["job_stale"] and not row["source_stale"]
    assert row["source_age_hours"] == 24 and row["job_age_hours"] is None


def test_missing_run_is_distinct_from_a_failed_attempt(jobs_db):
    ingest_run(jobs_db, "s1", [make_job(1)], ts=T(4))
    jobs_db.execute("DELETE FROM source_run")
    row, = q.search_jobs(jobs_db)
    assert row["source_last_status"] is None and row["source_last_run"] is None
    assert row["source_last_ok"] is None and row["source_stale"]


def test_coverage_counts_only_returned_rows_even_for_a_grouped_payload(jobs_db):
    groups = {"one": [{"source_state": "enabled"}], "two": [{"source_state": "unknown"}], "other": []}
    assert local.envelope(jobs_db, groups)["source_state_counts"] == {"enabled": 1, "unknown": 1}
    assert "source_state_counts" not in local.envelope(jobs_db, [{"other": "value"}])


def test_table_explains_unknown_and_latest_attempt_without_claiming_closure(capsys):
    cli._emit(Namespace(table=True), {"results": [{
        "title": "开发", "company": "甲", "source_state": "unknown", "source_last_status": "failed",
    }]})
    output = capsys.readouterr().out
    assert "来源目录" in output and "最近一次" in output
    assert "已停用" not in output


def test_future_snapshot_table_suggests_checking_time_before_downloading(capsys):
    cli._emit(Namespace(table=True), {"stale": True, "snapshot_stale": True,
                                     "snapshot_clock_skew": True, "results": []})
    output = capsys.readouterr().out
    assert "系统时间" in output and "jobradar update" not in output
