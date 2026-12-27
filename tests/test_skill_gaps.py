"""A separate gap query must never label a missing condition as a match."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.setattr(q, "now_ts", lambda: T(9))
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    rows = [make_job(i, title="开发岗位", grad_year=2027 if i % 2 else None,
                     degree_min=[None, "硕士", "不限", "本科及以上", "专科", "博士", "中专"][i],
                     apply_end="2026-10-12" if i < 4 else None, cities=["深圳"] if i != 5 else [],
                     requirements="项目经验优先" if i in (0, 3, 6) else None) for i in range(7)]
    rows += [make_job(7, title="开发岗位", company="京东", grad_year=None, cities=[],
                      degree_min=None, apply_end="2026-10-08")]
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as texts:
        ingest_run(jobs, "s1", rows, ts=T(8))
        upsert_texts(texts, rows, ts=T(8))
        jobs.commit()
        texts.commit()
        yield jobs, texts


@pytest.mark.parametrize("field,indices", [
    ("degree", [0, 2, 6]), ("city", [5]), ("deadline", [4, 5, 6]), ("grad_year", [0, 2, 4, 6]),
])
@pytest.mark.parametrize("dedupe", [False, True])
def test_gap_separates_missing_values_before_fold_and_limit(sample, field, indices, dedupe):
    jobs, texts = sample
    meta = {}
    options = dict(missing_field=field, dedupe=dedupe, text_conn=texts)
    first = q.search_jobs(jobs, limit=1, meta=meta, **options)
    assert meta["total"] == len(indices) and meta["query"]["missing_field"] == field
    assert meta["review_only"] is True and any("待核实" in s for s in meta["hints"])
    all_rows = first
    if meta["next_page"]:
        all_rows += q.search_jobs(jobs, after=meta["next_page"], **options)
    assert [item["id"] for item in all_rows] == [f"s1:{i}" for i in indices]
    assert all(item["review_field"] == field for item in all_rows)
    q.search_jobs(jobs, meta=meta)
    assert "review_only" not in meta and "missing_field" not in meta["query"]


@pytest.mark.parametrize("field,options", [
    ("degree", {"degree": "本科"}), ("grad_year", {"grad_year": 2027}),
    ("grad_year", {"grad_year": 2027, "include_unknown_grad_year": True}),
    ("city", {"city": "上海"}), ("city", {"cities": ["上海", "深圳"]}),
    ("deadline", {"deadline_before": "2026-10-12"}), ("deadline", {"deadline_after": "2026-10-12"}),
    ("salary", {}), ("", {}), ([], {}), (False, {}),
])
def test_gap_request_must_explicitly_release_only_its_own_filter(sample, field, options):
    with pytest.raises(ValueError, match="missing_field"):
        q.search_jobs(sample[0], missing_field=field, **options)


def test_strict_and_unknown_degree_scopes_are_disjoint_and_preserve_native_values(sample):
    jobs, _ = sample
    strict = {}
    matches = q.search_jobs(jobs, degree="本科", meta=strict)
    verify = q.search_jobs(jobs, missing_field="degree")
    assert len(verify) == strict["filter_coverage"]["degree_min"]["unknown"]
    assert [item["degree_min"] for item in verify] == [None, "不限", "中专"]
    assert not {m["id"] for m in matches} & {v["id"] for v in verify}
    assert all("degree_match" not in item for item in verify)


def test_other_conditions_and_fulltext_remain_in_force(sample):
    job, text = sample
    rows = q.search_jobs(job, text_conn=text, missing_field="grad_year", city="深圳", text="项目",
                         deadline_before="2026-10-12", company="腾讯")
    assert [item["id"] for item in rows] == ["s1:0"]
    assert "match" in rows[0] and rows[0]["grad_year"] is None


def test_gap_can_be_scoped_to_a_known_degree_without_making_the_year_known(sample):
    actual = q.search_jobs(sample[0], missing_field="grad_year", degree="本科")
    assert [r["id"] for r in actual] == ["s1:4"]
    assert actual[0]["degree_match"] == "structured"
    assert "grad_year_match" not in actual[0] and actual[0]["review_field"] == "grad_year"


def test_expired_rows_are_excluded_by_default_and_remain_marked_in_history(sample):
    jobs, _ = sample
    assert not q.search_jobs(jobs, company="京东", missing_field="degree")
    row, = q.search_jobs(jobs, company="京东", missing_field="degree", include_closed=True)
    assert row["availability"] == "expired"


@pytest.mark.parametrize("compare", [False, True])
def test_review_only_marker_survives_cli_mcp_and_company_counts(sample, compare, capsys):
    mcp = pytest.importorskip("jobradar.mcp_server")
    cli.main([*(["compare", "腾讯", "京东"] if compare else ["search"]), "--keyword", "开发",
              "--missing-field", "degree", "--city", "深圳"])
    local = json.loads(capsys.readouterr().out)
    options = dict(keyword="开发", missing_field="degree", city="深圳")
    remote = mcp.compare_roles(["腾讯", "京东"], **options) if compare else mcp.search_jobs(**options)
    for out in [remote, local]:
        assert out["review_only"] is True and out["query"]["missing_field"] == "degree"
        rows = out["results"]["腾讯"] if compare else out["results"]
        assert len(rows) == 3 and all(item["review_field"] == "degree" for item in rows)
        if compare:
            assert out["no_matching_jobs"] == ["京东"] and not out["missing_companies"]
            assert out["company_filters"]["腾讯"]["review_only"] is True


@pytest.mark.parametrize("compare", [True, False])
def test_review_unknowns_is_disjoint_from_strict_and_does_not_allow_known_mismatch(sample, capsys, compare):
    jobs, _ = sample
    jobs.execute("UPDATE job SET cities='[]' WHERE id IN ('s1:0','s1:1')")
    jobs.commit()
    mcp = pytest.importorskip("jobradar.mcp_server")
    opts = dict(keyword="开发", city="深圳", degree="本科", grad_year=2027, deadline_before="2026-10-15")
    assert [r["id"] for r in q.search_jobs(jobs, **opts)] == ["s1:3"]
    cli.main([*(["compare", "腾讯", "京东"] if compare else ["search"]), "--keyword", "开发",
              "--city", "深圳", "--degree", "本科", "--grad-year", "2027", "--deadline-before", "2026-10-15",
              "--review-unknowns"])
    local = json.loads(capsys.readouterr().out)
    remote = (mcp.compare_roles(["腾讯", "京东"], **opts, review_unknowns=True) if compare
              else mcp.search_jobs(**opts, review_unknowns=True))
    assert local["results"] == remote["results"]
    for out in (remote, local):
        assert out["review_only"] is True and out["query"]["review_unknowns"] is True
        rows = out["results"]["腾讯"] if compare else out["results"]
        assert {r["id"] for r in rows} == {"s1:0", "s1:2", "s1:4", "s1:6"}
        first = next(r for r in rows if r["id"] == "s1:0")
        assert set(first["review_fields"]) == {"city", "degree", "grad_year"}
        assert first["degree_match"] == first["grad_year_match"] == "unknown"
        assert all(r["review_fields"] for r in rows)
        if compare:
            assert not out["results"]["京东"] and out["company_filters"]["腾讯"]["review_only"]


def test_review_unknowns_respects_known_bounds_before_paging_and_fulltext(sample):
    jobs, text = sample
    opts = dict(text_conn=text, review_unknowns=True, degree="本科", grad_year=2027, text="项目")
    meta = {}
    first = q.search_jobs(jobs, **opts, meta=meta, limit=1)
    assert meta["total"] == 2 and "filter_coverage" not in meta
    assert len(first + q.search_jobs(jobs, **opts, after=meta["next_page"])) == 2
    assert [r["id"] for r in q.search_jobs(jobs, **opts, deadline_after="2026-10-13")] == ["s1:6"]
    q.search_jobs(jobs, meta=meta)
    assert "review_only" not in meta


@pytest.mark.parametrize("options", [{}, {"city": "深圳", "missing_field": "degree"},
                                    {"grad_year": 2027, "include_unknown_grad_year": True}])
def test_review_unknowns_rejects_unspecified_or_overlapping_scopes(sample, options):
    with pytest.raises(ValueError, match="review_unknowns"):
        q.search_jobs(sample[0], review_unknowns=True, **options)
