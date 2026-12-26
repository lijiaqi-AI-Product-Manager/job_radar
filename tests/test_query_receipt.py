"""Follow-up questions need the exact scope of the preceding tool call."""

import json

import pytest

from helpers import make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

NOW = "2026-11-01T16:00:00Z"


@pytest.fixture
def data(jobs_db, text_db, monkeypatch):
    monkeypatch.setattr(q, "now_ts", lambda: NOW)
    item = make_job(requirements="产品定位", title="资深产品经理", apply_end="2026-11-15")
    ingest_run(jobs_db, "s1", [item], ts=NOW)
    upsert_texts(text_db, [item], ts=NOW)
    return jobs_db, text_db


def test_receipt_is_complete_even_when_no_jobs_match(data):
    jobs, text = data
    options = dict(company="测试", contains=True, category="算法", keyword="产品经理", text="增长  策略",
                   grad_year=2027, include_unknown_grad_year=True, cities=["北京", " 杭州 ", "北京"],
                   exclude_cities=["成都"], exclude_companies=["另一家公司"], exclude_keywords=["兼岗"],
                   exclude_categories=["技术"], degree="本科", dedupe=True, sort_by="recent",
                   source_kind="official", record_kind="position", source_state="enabled", observed_only=True,
                   deadline_before="2026-11-10", deadline_after="2026-11-02", recruit_type="intern")
    meta = {}
    assert q.search_jobs(jobs, text_conn=text, **options, meta=meta, limit=19) == []
    receipt = meta["query"]
    assert receipt["query_at"] == NOW
    assert receipt["as_of_date"] == "2026-11-02" and receipt["limit"] == 19
    assert receipt["frontline_mode"] == "auto_campus_intern"
    for key, value in options.items():
        assert receipt[key] == (["北京", "杭州"] if key == "cities" else value)


@pytest.mark.parametrize(("options", "order"), [
    ({}, "first_seen"), ({"sort_by": "recent"}, "recent"),
    ({"sort_by": "deadline"}, "deadline"), ({"deadline_after": "2026-11-01"}, "deadline"),
    ({"sort_by": "recent", "deadline_before": "2026-11-08"}, "recent"),
])
def test_effective_sort_and_exact_timestamps(data, options, order):
    meta = {}
    q.search_jobs(data[0], **options, meta=meta)
    assert meta["query"]["sort_by"] == order
    assert meta["query"]["as_of_date"] == "2026-11-02"
    assert meta["query"]["query_at"] == NOW


def test_query_receipt_is_independent_of_mutable_input_and_reused_meta(data):
    cities = ["深圳"]
    meta = {}
    q.search_jobs(data[0], keyword="资深", cities=cities, dedupe=True, meta=meta, include_closed=True)
    first = meta["query"]
    cities.append("北京")
    assert first["cities"] == ["深圳"] and first["include_closed"] is True
    q.search_jobs(data[0], city=" 上海 ", meta=meta)
    assert meta["query"]["cities"] == ["上海"]
    assert "keyword" not in meta["query"] and meta["query"]["dedupe"] is False
    assert first["keyword"] == "资深" and first["dedupe"] is True


def test_companies_and_cap_are_not_misrepresented_as_a_global_limit(data):
    meta = {}
    rows = q.compare_roles(*data, ["腾讯", "名企", "腾讯"], keyword="产品", city="深圳", per_company=2, meta=meta)
    scope = meta["query"]
    assert scope["companies"] == ["腾讯", "名企"] and scope["per_company"] == 2
    assert "company" not in scope and "limit" not in scope
    assert scope["cities"] == ["深圳"] and scope["query_at"] == NOW
    assert rows["腾讯"][0]["title"] == "资深产品经理"
    assert scope["keyword"] == "产品"


def test_machine_readable_scope_excludes_engine_state(data):
    meta = {}
    q.search_jobs(data[0], text="产品定位", text_conn=data[1], meta=meta)
    scope = meta["query"]
    assert json.loads(json.dumps(scope))["text"] == "产品定位"
    assert not {"text_conn", "conn", "directory", "home", "_with_text", "_clock"} & set(scope)


def test_mcp_caps_are_visible_without_changing_the_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    connect(tmp_path / "jobs.db", "jobs").close()
    connect(tmp_path / "jd_text.db", "text").close()
    mcp = pytest.importorskip("jobradar.mcp_server")
    assert mcp.compare_roles(["甲"], keyword="测试", per_company=99)["query"]["per_company"] == 20
    assert mcp.search_jobs(keyword="测试", limit=999)["query"]["limit"] == 200
    cli.main(["search", "--keyword", "测试", "--limit", "999"])
    assert json.loads(capsys.readouterr().out)["query"]["limit"] == 999
