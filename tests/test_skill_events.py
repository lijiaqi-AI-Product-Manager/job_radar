"""Event questions must keep the requested channel and count the right unit."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect


@pytest.fixture
def events(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(cli, "now_ts", lambda: T(9))
    monkeypatch.setattr(q, "now_ts", lambda: T(9))
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs:
        roles = [
            make_job(1, company="腾讯", category=None, subcategory=None),
            make_job(2, company="腾讯", category="", subcategory=None),
            make_job(3, company="京东", category="产品"),
            make_job(4, company="美团", recruit_type="social", category="技术"),
            make_job(5, company="京东", recruit_type="intern", category="运营"),
        ]
        ingest_run(jobs, "s1", roles, ts=T(1))
        for day in (2, 3, 4):
            ingest_run(jobs, "s1", [roles[-1]], ts=T(day))
        ingest_run(jobs, "s1", [roles[0], roles[-1]], ts=T(5))
        for day in (6, 7, 8):
            ingest_run(jobs, "s1", [roles[-1]], ts=T(day))
        jobs.commit()
        yield jobs


def test_close_uses_full_channel_scope_before_company_limit(events):
    rows, meta = q.change_report(events, days=7, types=["close"], by="company", recruit_type="campus",
                                 limit=1, now=T(9))
    assert meta["count_unit"] == "companies" and meta["total"] == 2
    assert meta["returned"] == 1 and meta["truncated"] is True
    assert meta["matching_events"] == 4 and meta["distinct_jobs"] == 3
    assert meta["recruit_type"] == "campus"
    assert rows == [{"company": "腾讯", "n": 3, "distinct_jobs": 2, "latest_event_at": T(8),
                     "by_type": {"close": 3}}]


def test_open_and_reopen_are_not_silently_combined(events):
    rows, meta = q.change_report(events, days=9, by="company", recruit_type="campus", company="腾讯", now=T(9))
    assert meta["company_match"]["matched"] == ["腾讯"] and meta["total"] == 1
    assert rows[0]["by_type"] == {"open": 2, "close": 3, "reopen": 1}
    assert rows[0]["distinct_jobs"] == 2 and rows[0]["n"] == meta["matching_events"] == 6


@pytest.mark.parametrize("kind,n", [("campus", 3), ("social", 1), ("intern", 1)])
def test_events_categories_and_companies_see_the_same_open_population(events, kind, n):
    for by, unit in [(None, "events"), ("category", "categories"), ("company", "companies")]:
        rows, meta = q.change_report(events, types=["open"], by=by, recruit_type=kind, days=10, now=T(9))
        assert meta["count_unit"] == unit and meta["matching_events"] == n
        assert sum(r.get("n", 1) for r in rows) == n
        assert meta["classification_basis"] == "current_record"
        if by is None:
            assert all(row["recruit_type"] == kind and row["url"] for row in rows)


def test_null_and_empty_categories_have_one_unclassified_bucket(events):
    rows, meta = q.change_report(events, by="category", days=10, now=T(9))
    assert [r for r in rows if r["category"] == "未分类"] == [{"category": "未分类", "n": 2}]
    assert meta["total"] == len({r["category"] for r in rows}) == 4


def test_unknown_employer_stays_distinct_from_zero_events(events):
    for name, mode in [("腾讯", "exact"), ("全库无此公司", "none")]:
        rows, meta = q.change_report(events, by="company", types=["close"], days=1, now=T(9, 1),
                                     company=name, recruit_type="campus")
        assert rows == [] and meta["company_match"]["match"] == mode
        assert meta["total"] == meta["matching_events"] == meta["distinct_jobs"] == 0


@pytest.mark.parametrize("by", ["company", "category", None])
@pytest.mark.parametrize("recruit_type", ["", "future", 23, False, ["social"]])
def test_no_unintended_channel_fallback(events, by, recruit_type):
    with pytest.raises(ValueError, match="recruit_type"):
        q.change_report(events, by=by, recruit_type=recruit_type)


@pytest.mark.parametrize("by", ["company", None, "category"])
def test_cli_and_mcp_both_respect_channel_and_grouping(events, capsys, monkeypatch, by):
    server = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(server, "now_ts", lambda: T(9))
    cli.main(["diff", "--type", "campus", "--days", "10", "--types", "open",
              *(["--by", by] if by else []), "--limit", "1"])
    local = json.loads(capsys.readouterr().out)
    opts = dict(recruit_type="campus", days=10, limit=1)
    remote = (server.new_jobs_by_category(**opts) if by == "category" else
              server.recent_changes(**opts, types=["open"], by=by))
    for key in ["count_unit", "results", "total", "recruit_type", "matching_events", "truncated", "window"]:
        assert local[key] == remote[key]
    assert local["matching_events"] == 3 and local["returned"] == 1
