"""Quantify missing work locations without turning them into matches."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect


@pytest.fixture
def places(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(8))
    records = [
        make_job(i, title="产品经理", cities=cities, recruit_type="intern", requirements="项目")
        for i, cities in enumerate([[], [], ["杭州"], ["杭州市", "上海"], ["北京"], ["北京", "上海"]])]
    records += [make_job(10, title="产品经理", cities=[], company="甲公司", recruit_type="intern"),
                make_job(11, title="产品经理", cities=[], recruit_type="campus"),
                make_job(12, title="产品经理", cities=[], recruit_type="intern", apply_end="2026-10-06"),
                make_job(13, title="门店店员", cities=[], recruit_type="intern"),
                make_job(14, title="产品经理", cities=[], recruit_type="intern", degree_min="博士")]
    with closing(connect(tmp_path / "jobs.db", "jobs")) as db, closing(
            connect(tmp_path / "jd_text.db", "text")) as texts:
        ingest_run(db, "s1", records, ts=T(8))
        upsert_texts(texts, records, ts=T(8))
        db.commit()
        texts.commit()
        yield db, texts


def search(places, **options):
    meta = {}
    rows = q.search_jobs(places[0], company="腾讯", recruit_type="intern", meta=meta, text_conn=places[1], **options)
    return rows, meta


@pytest.mark.parametrize(("options", "count"), [
    ({"city": "杭州"}, 2), ({"city": "杭州市"}, 2), ({"city": "杭州", "exclude_cities": ["上海"]}, 1),
    ({"cities": ["杭州", "北京"]}, 4), ({"cities": ["广州", "武汉"]}, 0),
])
def test_positive_city_is_removed_for_coverage_but_exclusions_stay(places, options, count):
    rows, info = search(places, **options)
    assert len(rows) == count
    known = 2 if options.get("exclude_cities") else 4
    assert info["filter_coverage"]["cities"] == {
        "total": known + 3, "known": known, "unknown": 3, "unit": "records", "scope": "other_filters"}
    assert any("工作城市" in h and "3条" in h for h in info["hints"])


def test_unknown_city_stays_a_separate_gap_even_when_results_are_folded(places):
    hits, meta = search(places, city="深圳", dedupe=True)
    assert hits == []
    missing, review = search(places, missing_field="city", dedupe=False)
    assert len(missing) == meta["filter_coverage"]["cities"]["unknown"]
    assert review["review_only"] and all(row["cities"] == [] for row in missing)
    assert "filter_coverage" not in review


def test_city_gap_preserves_frontline_and_historical_visibility(places):
    for flag in ["include_closed", "include_frontline"]:
        _, meta = search(places, city="深圳", **{flag: True})
        assert meta["filter_coverage"]["cities"]["unknown"] == 4


def test_fulltext_scope_counts_are_unknown_not_zero(places):
    _, meta = search(places, city="杭州", text="项目")
    coverage = meta["filter_coverage"]["cities"]
    assert coverage["scope"] == "not_counted_for_fulltext"
    assert coverage["total"] is coverage["known"] is coverage["unknown"] is None


def test_city_gap_keeps_the_other_hard_filter(places):
    _, meta = search(places, city="深圳", degree="本科")
    review, _ = search(places, missing_field="city", degree="本科")
    assert len(review) == meta["filter_coverage"]["cities"]["unknown"]
    assert all(row["degree_min"] != "博士" for row in review)


def test_company_comparison_has_a_separate_denominator_for_each_name(places):
    meta = {}
    q.compare_roles(*places, ["腾讯", "甲公司"], keyword="产品", city="杭州", recruit_type="intern", meta=meta)
    assert meta["company_filters"]["腾讯"]["filter_coverage"]["cities"]["unknown"] == 3
    assert meta["company_filters"]["甲公司"]["filter_coverage"]["cities"]["unknown"] == 1


def test_place_coverage_reaches_both_interfaces(places, capsys):
    mcp = pytest.importorskip("jobradar.mcp_server")
    cli.main(["search", "--company", "腾讯", "--type", "intern", "--city", "杭州", "--limit", "1"])
    cli_out = json.loads(capsys.readouterr().out)
    remote = mcp.search_jobs(company="腾讯", recruit_type="intern", city="杭州", limit=1)
    assert cli_out["filter_coverage"]["cities"] == remote["filter_coverage"]["cities"]
    assert remote["returned"] == 1 and remote["filter_coverage"]["cities"]["total"] == 7
