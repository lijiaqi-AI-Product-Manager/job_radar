"""A listing timestamp may refer to publication, an update or a school notice."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

RULES = [
    ("baidu", "published"), ("jd", "published"), ("hotjob", "published"),
    ("feishu_atsx", "published"), ("yunjiuye", "published"),
    ("tencent", "updated"), ("netease", "updated"),
    ("alibaba", "mixed"), ("beisen", "mixed"), ("meituan", "mixed"),
    ("workday", "unverified"), ("unlisted", "unverified"),
    ("jysd", "notice"), ("campus", "notice"),
]


@pytest.fixture
def rows(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(10))
    mapping = {}
    monkeypatch.setattr(source_catalog, "catalog", lambda: mapping)
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as texts:
        for index, (adapter, kind) in enumerate(RULES):
            sid = f"feed-{index}"
            if adapter != "unlisted":
                mapping[sid] = {"adapter": adapter, "enabled": True,
                                "record_kind": "recruitment_notice" if kind == "notice" else "position",
                                "source_kind": "aggregator" if kind == "notice" else "official"}
            group = [
                make_job(1, source_id=sid, title="同一岗位", publish_at=f"2026-10-0{1 + index % 3}",
                         apply_end="2026-10-20", description="有实习经验优先"),
                make_job(2, source_id=sid, title="缺少日期", publish_at=None),
            ]
            ingest_run(jobs, sid, group, ts=T(9))
            upsert_texts(texts, group, ts=T(9))
        jobs.commit()
        texts.commit()
        yield jobs, texts


@pytest.mark.parametrize("adapter,kind", RULES)
def test_date_basis_is_not_inferred_from_the_company_name(rows, adapter, kind):
    jobs, texts = rows
    prefix = "feed-" + str(RULES.index((adapter, kind)))
    result = q.get_job(jobs, texts, prefix + ":1")
    assert result["source_date_kind"] == kind
    assert result["first_seen"] == T(9) and result["publish_at"] != T(9)[:10]
    assert q.get_job(jobs, texts, prefix + ":2")["source_date_kind"] == "missing"


@pytest.mark.parametrize("kind", ["updated", "mixed", "published", "notice", "unverified", "missing"])
def test_filter_by_evidence_kind_including_unregistered_sources(rows, kind):
    meta = {}
    listing = q.search_jobs(rows[0], source_date_kind=kind, meta=meta)
    expected = len(RULES) if kind == "missing" else sum(k == kind for _, k in RULES)
    assert meta["total"] == len(listing) == expected
    assert {row["source_date_kind"] for row in listing} == {kind}
    assert meta["query"]["source_date_kind"] == kind


def test_keep_publication_separate_from_updated_dates_before_folding_or_limit(rows):
    jobs, texts = rows
    meta = {}
    result = q.search_jobs(jobs, text_conn=texts, text="实习", dedupe=True, source_date_kind="published",
                           source_date_after="2026-10-02", source_date_before="2026-10-03", meta=meta)
    assert len(result) == meta["total"] == 1 and result[0]["variants"] == 3
    assert result[0]["source_date_kind"] == "published"
    assert meta["filter_coverage"]["publish_at"]["unknown"] is None
    assert any("首次" in hint for hint in meta["hints"])


@pytest.mark.parametrize("dedupe", [False, True])
def test_source_date_order_puts_undated_records_last_and_respects_paging(rows, dedupe):
    options = {"sort_by": "source_date", "dedupe": dedupe}
    meta = {}
    expected = q.search_jobs(rows[0], **options)
    first = q.search_jobs(rows[0], **options, limit=1, meta=meta)
    tail = q.search_jobs(rows[0], **options, after=meta["next_page"], meta=meta)
    assert expected == first + tail
    assert expected[-1]["publish_at"] is None
    dates = [r["publish_at"] or "" for r in expected]
    assert dates == sorted(dates, reverse=True)
    assert meta["query"]["sort_by"] == "source_date"


def test_boundaries_reporting_and_deadline_are_independent(rows):
    meta = {}
    got = q.search_jobs(rows[0], source_date_after="2026-10-02", source_date_before="2026-10-02", meta=meta)
    assert len(got) == 5 and all(r["publish_at"] == "2026-10-02" for r in got)
    assert meta["filter_coverage"]["publish_at"]["unknown"] == 14
    assert meta["query"]["sort_by"] == "source_date"
    assert not q.search_jobs(rows[0], source_date_before="2026-10-02", deadline_before="2026-10-19")


@pytest.mark.parametrize("kwargs", [
    {"source_date_kind": "now"}, {"source_date_kind": True}, {"source_date_kind": []},
    {"source_date_before": "2026-02-29"}, {"source_date_after": "20261230"},
    {"source_date_after": "2026-10-03", "source_date_before": "2026-10-02"},
    {"source_date_kind": "missing", "source_date_before": "2026-10-01"},
])
def test_ill_formed_or_contradictory_scopes_cannot_silently_widen_results(rows, kwargs):
    with pytest.raises(ValueError):
        q.search_jobs(rows[0], **kwargs)


@pytest.mark.parametrize("compare", [False, True])
def test_source_date_survives_both_entrypoints_and_comparison(rows, capsys, compare):
    mcp = pytest.importorskip("jobradar.mcp_server")
    opts = dict(keyword="岗位", source_date_kind="published", source_date_after="2026-10-02",
                source_date_before="2026-10-03", sort_by="source_date", dedupe=False)
    cli.main([*(["compare", "腾讯"] if compare else ["search", "--no-dedupe"]), "--keyword", "岗位",
              "--source-date-kind", "published", "--source-date-after", "2026-10-02",
              "--source-date-before", "2026-10-03", "--sort-by", "source_date"])
    local = json.loads(capsys.readouterr().out)
    remote = mcp.compare_roles(companies=["腾讯"], **opts) if compare else mcp.search_jobs(**opts)
    for answer in (local, remote):
        for key, value in opts.items():
            assert answer["query"][key] == value
        items = answer["results"]["腾讯"] if compare else answer["results"]
        assert [r["publish_at"] for r in items] == ["2026-10-03", "2026-10-02", "2026-10-02"]
        assert all(r["source_date_kind"] == "published" for r in items)
