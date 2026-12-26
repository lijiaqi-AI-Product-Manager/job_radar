"""比较两家公司时，同一轮查询的时钟、筛选条件和计数单位必须一致。"""

import json
from contextlib import closing
from itertools import chain, repeat

import pytest

from helpers import T, make_job
from jobradar import cli, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect


@pytest.fixture
def employers(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(4))
    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "a": {"enabled": True, "source_kind": "official", "record_kind": "position"},
        "b": {"enabled": True, "source_kind": "official", "record_kind": "position"},
        "c": {"enabled": True, "source_kind": "aggregator", "record_kind": "recruitment_notice"},
    })
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as text:
        for sid, company in [("a", "甲集团"), ("b", "乙集团"), ("c", "甲集团")]:
            items = [make_job(i, source_id=sid, company=company, title="开发岗" if i < 3 else "系统开发",
                              requirements="Python", degree_min="硕士" if i == 4 else "本科",
                              cities=["苏州"] if i == 4 else ["上海"], grad_year=None if i == 3 else 2027,
                              apply_end="2026-10-05" if i < 3 else "2026-10-04")
                     for i in range(1, 5)]
            ingest_run(jobs, sid, items, ts=T(1) if sid == "b" else T(4))
            upsert_texts(text, items, ts=T(1))
        jobs.commit()
        text.commit()
        yield jobs, text


@pytest.mark.parametrize("options", [
    {"source_kind": "official", "record_kind": "position", "observed_only": True},
    {"source_state": "enabled", "source_kind": "aggregator"},
    {"record_kind": "recruitment_notice", "dedupe": True},
    {"cities": ["上海", "杭州"], "exclude_cities": ["苏州"]},
    {"degree": "本科", "deadline_before": "2026-10-04"},
    {"deadline_after": "2026-10-05", "sort_by": "recent"},
    {"sort_by": "deadline", "dedupe": True, "degree": "硕士"},
    {"grad_year": 2027, "include_unknown_grad_year": True},
    {"exclude_keywords": ["系统"], "sort_by": "deadline"},
])
def test_compare_uses_search_scope_and_explains_counts(employers, options):
    jobs, text = employers
    meta = {}
    result = q.compare_roles(jobs, text, ["甲集团", "乙集团"], keyword="开发", meta=meta,
                             per_company=2, **options)
    for company, rows in result.items():
        reference = {}
        found = q.search_jobs(jobs, text_conn=text, company=company, keyword="开发", limit=2,
                              meta=reference, **options)
        assert [r["id"] for r in rows] == [r["id"] for r in found]
        assert all(r["requirements"] == "Python" for r in rows)
        assert meta["company_counts"][company] == {
            k: reference[k] for k in ("total", "returned", "truncated", "count_unit")}
        for k in ("source_filters", "degree_filter", "filter_coverage", "empty_reason", "frontline_filter"):
            assert meta["company_filters"][company].get(k) == reference.get(k)


def test_compare_uses_one_clock_across_china_midnight(employers, monkeypatch):
    jobs, text = employers
    clock = chain([T(4, 15)], repeat(T(4, 16)))
    monkeypatch.setattr(q, "now_ts", lambda: next(clock))
    result = q.compare_roles(jobs, text, ["甲集团", "乙集团"], category="技术", per_company=10)
    assert [len(items) for items in result.values()] == [8, 4]


def test_repeat_company_arguments_do_not_repeat_expensive_queries(employers, monkeypatch):
    jobs, text = employers
    calls = []
    original = q.search_jobs

    def traced(*args, **kwargs):
        calls.append(kwargs["company"])
        return original(*args, **kwargs)

    monkeypatch.setattr(q, "search_jobs", traced)
    q.compare_roles(jobs, text, ["甲集团", "乙集团", "甲集团"], keyword="开发")
    assert calls == ["甲集团", "乙集团"]


def test_cli_mcp_compare_same_filters_and_missing_candidates(employers, capsys):
    names = ["甲集团", "乙集团", "未收录"]
    cli.main(["compare", *names, "--keyword", "开发", "--observed-only", "--dedupe", "--source-kind",
              "official", "--record-kind", "position", "--degree", "本科", "--cities", "上海", "苏州",
              "--deadline-after", "2026-10-04", "--sort-by", "deadline"])
    local = json.loads(capsys.readouterr().out)
    mcp = pytest.importorskip("jobradar.mcp_server")
    remote = mcp.compare_roles(names, keyword="开发", observed_only=True, dedupe=True,
                               source_kind="official", record_kind="position", degree="本科",
                               cities=["上海", "苏州"], deadline_after="2026-10-04", sort_by="deadline")
    for answer in (local, remote):
        assert answer["missing_companies"] == ["未收录"]
        assert answer["no_matching_jobs"] == ["乙集团"]
        assert answer["company_counts"]["甲集团"]["total"] == 2
        assert answer["results"]["甲集团"][0]["apply_end"] == "2026-10-04"
    assert local["results"] == remote["results"]


@pytest.mark.parametrize("options", [
    {"source_kind": "invalid"}, {"degree": "invalid"}, {"sort_by": "invalid"},
    {"city": "深圳", "cities": ["深圳"]}, {"dedupe": "false"}, {"dedupe": 0},
    {"deadline_after": "2026-10-15", "deadline_before": "2026-10-12"},
])
def test_invalid_comparison_scope_is_not_silently_ignored(employers, options):
    with pytest.raises(ValueError):
        q.compare_roles(*employers, ["甲集团", "乙集团"], keyword="开发", **options)
