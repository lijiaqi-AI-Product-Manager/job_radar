"""自然周、日历月和滚动天数使用不同窗口。所有事件时间都以 UTC 秒存储。"""

import json
from contextlib import closing

import pytest

from helpers import make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect

NOW = "2026-12-26T09:27:34Z"


@pytest.mark.parametrize(("period", "start", "end"), [
    ("today", "2026-12-25T16:00:00Z", NOW),
    ("yesterday", "2026-12-24T16:00:00Z", "2026-12-25T15:59:59Z"),
    ("this_week", "2026-12-20T16:00:00Z", NOW),
    ("last_week", "2026-12-13T16:00:00Z", "2026-12-20T15:59:59Z"),
    ("this_month", "2026-11-30T16:00:00Z", NOW),
    ("last_month", "2026-10-31T16:00:00Z", "2026-11-30T15:59:59Z"),
])
def test_named_window_has_inclusive_utc_boundaries(period, start, end):
    window = q.event_window(period=period, now=NOW)
    assert window["since"] == start and window["until"] == end
    assert window["period"] == period and window["timezone"] == "Asia/Shanghai"


def test_existing_default_is_seven_rolling_days():
    assert q.event_window(now=NOW) == q.event_window(days=7, now=NOW)
    assert q.event_window(now=NOW)["since"] == "2026-12-19T09:27:34Z"
    assert q.event_window(days=3, now=NOW)["until"] == NOW


@pytest.mark.parametrize(("clock", "period", "start", "end"), [
    ("2026-12-31T16:00:00Z", "last_month", "2026-11-30T16:00:00Z", "2026-12-31T15:59:59Z"),
    ("2024-03-01T00:00:00Z", "last_month", "2024-01-31T16:00:00Z", "2024-02-29T15:59:59Z"),
    ("2024-12-29T16:00:00Z", "this_week", "2024-12-29T16:00:00Z", "2024-12-29T16:00:00Z"),
    ("2026-01-01T16:00:00Z", "this_week", "2025-12-28T16:00:00Z", "2026-01-01T16:00:00Z"),
])
def test_calendar_rollovers(clock, period, start, end):
    window = q.event_window(period=period, now=clock)
    assert (window["since"], window["until"]) == (start, end)


def test_explicit_china_dates_include_the_last_day_but_exclude_the_future():
    window = q.event_window(start_date="2026-12-20", end_date="2026-12-23", now=NOW)
    assert window["since"] == "2026-12-19T16:00:00Z"
    assert window["until"] == "2026-12-23T15:59:59Z"
    assert q.event_window(start_date="2026-12-20", end_date="2026-12-26", now=NOW)["until"] == NOW


@pytest.mark.parametrize("options", [
    dict(days=True), dict(days=3661), dict(period="2026"), dict(period=""), dict(days=7, period="today"),
    dict(start_date="2026-01-01"), dict(end_date="2026-12-20"),
    dict(start_date="2026-12-26", end_date="2026-12-25"), dict(start_date="2026-02-29", end_date="2026-03-10"),
    dict(start_date="2026-12-01", end_date="2026-12-27"), dict(start_date="2001-01-01", end_date="2026-01-01"),
    dict(start_date="2026-11-01", end_date="2026-12-21", days=3),
    dict(start_date="2026-11-01", end_date="2026-12-21", period="today"),
])
def test_bad_periods_do_not_fall_back_to_seven_days(options):
    with pytest.raises(ValueError):
        q.event_window(now=NOW, **options)


@pytest.fixture
def history(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: NOW)
    monkeypatch.setattr(cli, "now_ts", lambda: NOW)
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs:
        for n, ts in enumerate(["2026-12-13T15:59:59Z", "2026-12-13T16:00:00Z",
                                "2026-12-20T15:59:59Z", "2026-12-20T16:00:00Z", NOW, "2026-12-26T09:27:35Z"]):
            sid = f"s{n}"
            ingest_run(jobs, sid, [make_job(n, source_id=sid, category="研发" if n % 2 else "产品")], ts=ts)
        jobs.commit()
        yield jobs


def test_end_boundary_is_applied_before_count_group_sort_and_limit(history):
    meta = {}
    options = dict(since="2026-12-13T16:00:00Z", until="2026-12-20T15:59:59Z", limit=1, meta=meta)
    event, = q.recent_changes(history, **options)
    assert event["ts"] == options["until"] and meta["truncated"] and meta["total"] == 2
    assert q.new_jobs_by_category(history, **options)[0]["n"] == 1
    assert meta["total"] == 2 and meta["truncated"]


@pytest.mark.parametrize("by", [False, True])
def test_cli_and_mcp_report_identical_period_and_honor_explicit_cap(history, monkeypatch, capsys, by):
    server = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(server, "now_ts", lambda: NOW)
    extra = ["--by", "category"] if by else ["--types", "open"]
    cli.main(["diff", "--company", "腾讯", "--period", "this-week", "--limit", "1", *extra])
    local = json.loads(capsys.readouterr().out)
    fn = server.new_jobs_by_category if by else server.recent_changes
    remote = fn(company="腾讯", period="this_week", limit=1)
    for value in [local, remote]:
        assert value["since"] == "2026-12-20T16:00:00Z" and value["until"] == NOW
        assert value["window"]["period"] == "this_week" and value["window"]["timezone"] == "Asia/Shanghai"
        assert value["total"] == 2 and value["returned"] == 1 and value["truncated"]
    assert local["results"] == remote["results"]


def test_explicit_range_in_both_channels(history, monkeypatch, capsys):
    server = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(server, "now_ts", lambda: NOW)
    cli.main(["diff", "--start-date", "2026-12-20", "--end-date", "2026-12-20"])
    local = json.loads(capsys.readouterr().out)
    remote = server.recent_changes(start_date="2026-12-20", end_date="2026-12-20")
    assert local["results"] == remote["results"]
    assert [item["ts"] for item in remote["results"]] == ["2026-12-20T15:59:59Z"]


def test_event_types_cannot_be_ignored_in_category_aggregation(history):
    with pytest.raises(SystemExit, match="open"):
        cli.main(["diff", "--by", "category", "--types", "close"])
