"""Do not count a closed vacancy during gaps between recorded open periods."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect


@pytest.fixture
def history(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(cli, "now_ts", lambda: T(10))
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs:
        candidate = make_job(1, recruit_type="campus")
        active = make_job(2, recruit_type="intern")
        for n in range(1, 11):
            ingest_run(jobs, "s1", [candidate, active] if n in {1, 6, 10} else [active], ts=T(n))
        jobs.commit()
        yield jobs


def timeline(jobs, **options):
    return q.company_trend(jobs, "腾讯", step_days=1, until=T(10), **options)


def test_reopen_does_not_retroactively_fill_a_close_gap(history):
    rows = timeline(history)
    assert [r["open"] for r in rows] == [2, 2, 2, 1, 1, 2, 2, 2, 1, 2]
    assert rows[-1]["open"] == len(q.search_jobs(history))


@pytest.mark.parametrize("typ,counts", [
    ("campus", [1, 1, 1, 0, 0, 1, 1, 1, 0, 1]), ("intern", [1] * 10), ("social", []),
])
def test_trends_are_separated_by_the_current_recruiting_channel(history, typ, counts):
    meta = {}
    rows = timeline(history, meta=meta, recruit_type=typ)
    assert [p["open"] for p in rows] == counts
    assert meta["trend_scope"]["recruit_type"] == typ
    assert meta["trend_scope"]["count_unit"] == "records"
    assert meta["company_match"]["match"] == "exact"


def test_clipped_range_accounts_for_a_role_opened_before_the_start(history):
    meta = {}
    rows = timeline(history, start_date="2026-10-03", end_date="2026-10-07", meta=meta)
    assert [r["open"] for r in rows] == [2, 1, 1, 2, 2]
    assert meta["trend_scope"]["first_observation"] == "2026-10-01"
    assert meta["trend_scope"]["sample_start"] == "2026-10-03"
    assert meta["trend_scope"]["sample_end"] == "2026-10-07"


def test_unknown_history_is_not_backfilled_as_zero(history):
    meta = {}
    rows = timeline(history, start_date="2026-09-01", end_date="2026-10-04", meta=meta)
    assert len(rows) == 4 and meta["trend_scope"]["history_short"] is True
    assert not timeline(history, start_date="2026-08-01", end_date="2026-09-30", meta=meta)
    assert meta["trend_scope"]["sample_start"] is None and meta["trend_scope"]["history_short"]


def test_legacy_snapshots_without_event_rows_keep_their_original_bounds(history):
    history.execute("DELETE FROM job_event")
    history.execute("UPDATE job SET closed_at=? WHERE id='s1:1'", (T(8),))
    meta = {}
    assert [p["open"] for p in timeline(history, meta=meta)] == [2] * 7 + [1] * 3
    assert meta["trend_scope"]["records_without_state_events"] == 2


def test_an_expired_first_observation_is_not_an_open_event(jobs_db):
    expired = make_job(1, apply_end="2026-10-01")
    ingest_run(jobs_db, "s1", [expired], ts=T(2))
    ingest_run(jobs_db, "s1", [make_job(1, apply_end="2026-10-09")], ts=T(5))
    assert [p["open"] for p in timeline(jobs_db)] == [0, 0, 0, 1, 1, 1, 1, 1, 0]


def test_intraday_close_reopen_and_query_clock(jobs_db):
    jobs = [make_job(1), make_job(2)]
    ingest_run(jobs_db, "s1", jobs, ts=T(1, 15))
    for h in (16, 17, 18):
        ingest_run(jobs_db, "s1", jobs[1:], ts=T(1, h))
    ingest_run(jobs_db, "s1", jobs, ts=T(1, 20))
    for h, count in [(15, 2), (17, 2), (18, 1), (19, 1), (20, 2)]:
        sample = q.company_trend(jobs_db, "腾讯", until=T(1, h), step_days=1)
        assert sample[-1] == {"date": "2026-10-01" if h == 15 else "2026-10-02", "open": count}


def test_last_point_is_forced_even_if_step_does_not_divide_range(history):
    points = q.company_trend(history, "腾讯", until=T(10), step_days=4)
    assert [r["open"] for r in points] == [2, 1, 1, 2]
    assert points[-1]["date"] == "2026-10-10"


@pytest.mark.parametrize("options", [
    {"recruit_type": "fake"}, {"start_date": "2026-10-01"}, {"end_date": "2026-10-10"},
    {"start_date": "2026-10-01", "end_date": "2026-10-11"},
    {"start_date": "2026-10-08", "end_date": "2026-10-01"},
])
def test_invalid_range_or_channel_is_a_query_error(history, options):
    with pytest.raises(ValueError):
        timeline(history, **options)


def test_cli_and_mcp_use_the_same_sample_span_and_count(history, capsys, monkeypatch):
    server = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(server, "now_ts", lambda: T(10))
    cli.main(["trends", "腾讯", "--type", "campus", "--step-days", "2",
              "--start-date", "2026-10-02", "--end-date", "2026-10-09"])
    local = json.loads(capsys.readouterr().out)
    remote = server.company_trend("腾讯", recruit_type="campus", step_days=2,
                                  start_date="2026-10-02", end_date="2026-10-09")
    assert remote["trend_scope"] == local["trend_scope"]
    assert remote["results"] == local["results"]
    assert [r["open"] for r in remote["results"]] == [1, 0, 1, 1, 0]
