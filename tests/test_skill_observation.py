"""A flat series or empty event list can mean that no recent data was received."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect


@pytest.fixture
def gap(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(cli, "now_ts", lambda: T(10))
    with closing(connect(tmp_path / "jobs.db", "jobs")) as db:
        first = make_job(1, source_id="a", company="示例甲", recruit_type="campus")
        second = make_job(2, source_id="b", company="示例甲", recruit_type="intern")
        other = make_job(3, source_id="c", company="示例乙", recruit_type="campus")
        for sid, job in [("a", first), ("b", second), ("c", other)]:
            ingest_run(db, sid, [job], ts=T(1))
        ingest_run(db, "a", [], ts=T(6), ok=False)
        ingest_run(db, "a", [], ts=T(8), ok=False)
        db.execute("UPDATE source_run SET status='rejected' WHERE source_id='a' AND ts=?", (T(8),))
        for day in [5, 6, 8]:
            ingest_run(db, "b", [second], ts=T(day))
        ingest_run(db, "b", [second], ts=T(6, 14))
        ingest_run(db, "c", [other], ts=T(10))
        ingest_run(db, "a", [first], ts=T(12))
        db.commit()
        yield db


def report(gap, **kwargs):
    return q.change_report(gap, company="示例甲", types=["open"], start_date="2026-10-05",
                           end_date="2026-10-09", now=T(10), **kwargs)


@pytest.mark.parametrize("by", [None, "company", "category"])
def test_empty_event_window_still_exposes_failed_and_rejected_snapshots(gap, by):
    rows, meta = report(gap, by=by, recruit_type="campus")
    assert not rows and meta["matching_events"] == 0
    span = meta["observation_coverage"]
    assert span["sources"] == 1 and span["sources_with_success"] == 0
    assert span["days"] == 5 and span["days_with_success"] == 0
    assert span["last_success"] is None and span["last_success_before"] == T(1)
    assert span["status"] == "no_success" and span["attempts"] == 2
    assert span["basis"] == "source_runs"


def test_multiple_passes_on_a_day_are_one_observed_day(gap):
    _, meta = report(gap, recruit_type="intern")
    span = meta["observation_coverage"]
    assert span["days_with_success"] == 3 and span["attempts"] == 4
    assert span["sources"] == span["sources_with_success"] == 1
    assert span["status"] == "partial" and span["last_success"] == T(8)


def test_channel_selection_does_not_include_another_employers_success(gap):
    _, meta = report(gap)
    span = meta["observation_coverage"]
    assert span["sources"] == 2 and span["sources_with_success"] == 1
    assert span["attempts"] == 6 and span["days_with_success"] == 3
    assert span["last_success"] == T(8)


def test_flat_trend_keeps_measured_counts_but_identifies_a_gap(gap):
    meta = {}
    rows = q.company_trend(gap, "示例甲", step_days=1, recruit_type="campus", until=T(10),
                           start_date="2026-10-05", end_date="2026-10-09", meta=meta)
    assert [r["open"] for r in rows] == [1] * 5
    assert meta["observation_coverage"] == report(gap, recruit_type="campus")[1]["observation_coverage"]


def test_unmatched_or_unseen_scope_cannot_inherit_a_previous_result(gap):
    meta = {}
    for name in ("示例甲", "无此主体", "示例"):
        q.company_trend(gap, name, step_days=3, until=T(10), meta=meta)
        if name != "示例甲":
            assert meta["observation_coverage"]["status"] == "unknown"
            assert meta["observation_coverage"]["sources"] == 0
    _, meta = report(gap, recruit_type="social")
    assert meta["observation_coverage"]["status"] == "unknown"


def test_history_outside_the_sample_does_not_count_future_sources(gap):
    meta = {}
    rows = q.company_trend(gap, "示例甲", step_days=1, until=T(10), start_date="2025-10-01",
                           end_date="2025-10-05", meta=meta)
    assert rows == [] and meta["trend_scope"]["history_short"]
    assert meta["observation_coverage"]["status"] == "unknown"
    assert meta["observation_coverage"]["sources"] == 0


def test_utc_boundary_is_counted_by_beijing_day(gap):
    gap.execute("UPDATE source_run SET ts=? WHERE source_id='b' AND ts=?", (T(6, 16), T(6, 14)))
    _, meta = q.change_report(gap, company="示例甲", now=T(10), start_date="2026-10-05",
                              end_date="2026-10-08", recruit_type="intern")
    span = meta["observation_coverage"]
    assert span["days_with_success"] == span["days"] == 4
    assert span["status"] == "daily_activity"


def test_global_summary_has_no_implied_single_employer_coverage(gap):
    assert "observation_coverage" not in q.change_report(gap, days=7, now=T(10))[1]


def test_observation_query_count_is_independent_of_sample_count(gap):
    trace = []
    gap.set_trace_callback(trace.append)
    meta = {}
    q.company_trend(gap, "示例甲", step_days=1, until=T(10), meta=meta)
    assert len(trace) <= 5 and meta["observation_coverage"]["sources"] == 2


def test_overlapping_rolling_dates_are_named_as_dates_not_periods(gap):
    _, meta = q.change_report(gap, company="示例甲", days=3, now=T(10))
    assert meta["observation_coverage"]["days"] == 4
    assert meta["window"]["days"] == 3


def test_cli_and_mcp_preserve_the_same_source_limitations(gap, capsys, monkeypatch):
    server = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(server, "now_ts", lambda: T(10))
    cli.main(["diff", "--company", "示例甲", "--days", "3", "--type", "campus"])
    local = json.loads(capsys.readouterr().out)
    remote = server.recent_changes(company="示例甲", days=3, recruit_type="campus")
    assert remote["observation_coverage"] == local["observation_coverage"]
    assert local["observation_coverage"]["status"] == "no_success"
