"""学历与排序在截断前生效，折叠、计数、全文证据保持一致。"""

import pytest

from helpers import T, make_job
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts

LEVELS = ("大专", "本科", "硕士", "博士")


@pytest.mark.parametrize("candidate", LEVELS)
@pytest.mark.parametrize("minimum", LEVELS)
def test_degree_uses_candidate_level(jobs_db, candidate, minimum):
    ingest_run(jobs_db, "s1", [make_job(degree_min=minimum)], ts=T(1))
    rows = q.search_jobs(jobs_db, degree=candidate)
    assert bool(rows) == (LEVELS.index(candidate) >= LEVELS.index(minimum))
    if rows:
        assert rows[0]["degree_match"] == "structured"
        assert rows[0]["degree_min"] == minimum


@pytest.mark.parametrize("minimum", ["本科及以上", "专科", "大专以上", "本科"])
def test_legacy_minimum_without_mutating_source(jobs_db, minimum):
    ingest_run(jobs_db, "s1", [make_job(degree_min=minimum)], ts=T(1))
    assert q.search_jobs(jobs_db, degree="本科")[0]["degree_min"] == minimum


@pytest.mark.parametrize("minimum", [None, "", "不限", "中专", "未知"])
def test_unclassified_minimum_is_unknown_and_relaxable(jobs_db, minimum):
    ingest_run(jobs_db, "s1", [make_job(degree_min=minimum)], ts=T(1))
    meta = {}
    assert q.search_jobs(jobs_db, degree="博士", meta=meta) == []
    assert meta["filter_coverage"]["degree_min"]["unknown"] == 1
    assert meta["degree_filter"]["candidate"] == "博士"
    assert any("学历" in hint for hint in meta["hints"])
    assert q.search_jobs(jobs_db, meta=meta)[0]["degree_min"] == minimum
    assert "degree_filter" not in meta and "filter_coverage" not in meta


@pytest.mark.parametrize("key, value", [
    ("degree", ""), ("degree", "不限"), ("degree", "本科以上"), ("degree", True),
    ("degree", []), ("sort_by", ""), ("sort_by", "first_seen DESC"), ("sort_by", {}),
])
def test_invalid_options_do_not_broaden_or_enter_sql(jobs_db, key, value):
    with pytest.raises(ValueError, match=key):
        q.search_jobs(jobs_db, **{key: value})


@pytest.mark.parametrize("dedupe", [True, False])
def test_degree_conflict_never_implies_eligibility(jobs_db, text_db, dedupe):
    jobs = [make_job(1, degree_min="本科", requirements="任职要求：硕士及以上学历。"),
            make_job(2, degree_min="硕士"), make_job(3, degree_min=None)]
    ingest_run(jobs_db, "s1", jobs, ts=T(4))
    upsert_texts(text_db, jobs, ts=T(1))
    meta = {}
    row, = q.search_jobs(jobs_db, degree="本科", text_conn=text_db, dedupe=dedupe, meta=meta)
    assert row["degree_match"] == "conflict"
    assert row["qualification_evidence"]["text_observed_at"] == T(1)
    assert row["qualification_evidence"]["degree"]["jd"] == "硕士"
    assert row["field_warnings"]
    assert meta["degree_filter"]["returned_conflicts"] == 1
    assert meta["filter_coverage"]["degree_min"] == dict(total=3, known=2, unknown=1,
                                                          scope="other_filters", unit="records")


@pytest.mark.parametrize("dedupe", [True, False])
@pytest.mark.parametrize("sort_by,expected", [
    ("deadline", [3, 2, 4, 1]), ("recent", [4, 1, 2, 3]), (None, [4, 2, 3, 1]),
])
def test_ordering_and_totals_before_limit(jobs_db, dedupe, sort_by, expected):
    jobs = [make_job(1), make_job(2, apply_end="2026-12-01"),
            make_job(3, apply_end="2026-11-01"), make_job(4)]
    ingest_run(jobs_db, "s1", jobs[:1], ts=T(1))
    ingest_run(jobs_db, "s1", jobs[:3], ts=T(2))
    ingest_run(jobs_db, "s1", [jobs[0], jobs[3]], ts=T(3))
    meta = {}
    for limit in (1, 4, 8):
        rows = q.search_jobs(jobs_db, sort_by=sort_by, dedupe=dedupe, limit=limit, meta=meta)
        assert [r["id"] for r in rows] == [f"s1:{i}" for i in expected[:limit]]
        assert meta["total"] == 4 and meta["truncated"] is (limit < 4)
        assert meta.get("sort_by") == sort_by
        assert all(not any(k.startswith("_") for k in r) for r in rows)


@pytest.mark.parametrize("dedupe", [True, False])
def test_recent_overrides_default_deadline_window_order_and_resets(jobs_db, dedupe):
    jobs = [make_job(1, apply_end="2026-11-01"), make_job(2, apply_end="2026-12-01")]
    ingest_run(jobs_db, "s1", jobs, ts=T(1))
    ingest_run(jobs_db, "s1", jobs[1:], ts=T(2))
    meta = {}
    options = dict(dedupe=dedupe, deadline_before="2026-12-01", meta=meta)
    assert q.search_jobs(jobs_db, sort_by="recent", **options)[0]["id"] == jobs[1].id
    assert q.search_jobs(jobs_db, **options)[0]["id"] == jobs[0].id
    assert "sort_by" not in meta


@pytest.mark.parametrize("dedupe", [True, False])
def test_text_degree_location_and_exclusions_preserve_scope(jobs_db, text_db, dedupe):
    jobs = [make_job(1, description="Python", degree_min="硕士"),
            make_job(2, description="Python", cities=["深圳", "上海"]),
            make_job(3, description="Python", degree_min="大专"),
            make_job(4, description="Python", apply_end="2026-11-02"),
            make_job(5, description="Python", apply_end="2026-10-31"),
            make_job(6, description="Java")]
    ingest_run(jobs_db, "s1", jobs, ts=T(8))
    upsert_texts(text_db, jobs, ts=T(1))
    meta = {}
    row, = q.search_jobs(jobs_db, city="深圳", exclude_cities=["上海"], degree="本科",
                         text="Python 后端", text_conn=text_db, sort_by="deadline",
                         dedupe=dedupe, limit=1, meta=meta)
    assert row["id"] == jobs[3].id and row["match"] == "Python"
    assert row["text_observed_at"] == T(1)
    assert meta["total"] == 2 and meta["truncated"]
    assert meta["filter_coverage"]["degree_min"]["unknown"] is None


def test_folded_total_does_not_execute_grouping_twice(jobs_db):
    jobs = [make_job(i, title=f"算法开发{i % 3}") for i in range(30)]
    ingest_run(jobs_db, "s1", jobs, ts=T(1))
    trace = []
    jobs_db.set_trace_callback(trace.append)
    meta = {}
    row, = q.search_jobs(jobs_db, dedupe=True, limit=1, meta=meta)
    assert meta["total"] == 3 and row["variants"] == 10
    assert sum("PARTITION BY" in sql for sql in trace) == 1


def test_folded_city_set_reuses_repeating_labels_without_conflating_values(jobs_db, monkeypatch):
    jobs = [make_job(i, title="工程师", cities=["广州", "深圳"]) for i in range(100)]
    jobs += [make_job(101, title="工程师", cities=["深圳", "广州", "深圳"]),
             make_job(102, title="工程师", cities=["广州,深圳"])]
    ingest_run(jobs_db, "s1", jobs, ts=T(1))
    calls = []
    original = q.json.loads

    def count(value, **kwargs):
        calls.append(value)
        return original(value, **kwargs)

    monkeypatch.setattr(q.json, "loads", count)
    rows = q.search_jobs(jobs_db, dedupe=True, meta={})
    assert [(r["id"], r["variants"]) for r in rows] == [("s1:0", 101), ("s1:102", 1)]
    assert len([v for v in calls if isinstance(v, str) and v.startswith("[")]) <= 5


@pytest.mark.parametrize("sort_by", [None, "recent", "deadline"])
def test_folded_ties_use_first_appearance_then_id_across_years(jobs_db, sort_by):
    a, b, c = (make_job(i, title="网络工程师") for i in (3, 2, 1))
    ingest_run(jobs_db, "s1", [a, b], ts="2025-12-31T23:59:59Z")
    ingest_run(jobs_db, "s1", [a, b, c], ts="2026-01-01T00:00:00Z")
    chosen, = q.search_jobs(jobs_db, sort_by=sort_by, dedupe=True)
    assert chosen["id"] == b.id and chosen["variants"] == 3
    ingest_run(jobs_db, "s1", [c, a], ts="2026-01-01T00:00:01Z")
    chosen, = q.search_jobs(jobs_db, sort_by=sort_by, dedupe=True)
    assert chosen["id"] == a.id and chosen["variants"] == 3


@pytest.mark.parametrize("compare", [True, False])
def test_text_search_reuses_evidence_across_results(jobs_db, text_db, compare):
    jobs = [make_job(i, requirements="熟练使用Python") for i in range(25)]
    ingest_run(jobs_db, "s1", jobs, ts=T(8))
    upsert_texts(text_db, jobs, ts=T(1))
    trace = []
    text_db.set_trace_callback(trace.append)
    if compare:
        rows = q.compare_roles(jobs_db, text_db, ["腾讯"], text="Python", per_company=25)["腾讯"]
        assert all(r["requirements"] == "熟练使用Python" for r in rows)
    else:
        rows = q.search_jobs(jobs_db, text_conn=text_db, company="腾讯", text="Python")
        assert all("requirements" not in r for r in rows)
    assert len(rows) == 25 and all(r["match"] and r["text_observed_at"] == T(1) for r in rows)
    assert sum("FROM job_text " in sql for sql in trace) <= 2
