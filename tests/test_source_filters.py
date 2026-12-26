"""来源筛选与现有查询条件取交集，先于去重、计数、分页和全文候选缩小。"""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

CATALOG = {
    "corp": {"enabled": True, "source_kind": "official", "record_kind": "position"},
    "paused": {"enabled": False, "source_kind": "official", "record_kind": "position"},
    "campus": {"enabled": True, "source_kind": "aggregator", "record_kind": "recruitment_notice"},
    "external": {"enabled": True, "source_kind": "aggregator", "record_kind": "position"},
    "partial": {"enabled": True},
}


@pytest.fixture
def sources(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(4))
    monkeypatch.setattr(source_catalog, "catalog", lambda: CATALOG)
    with closing(connect(tmp_path / "jobs.db", "jobs")) as conn, closing(
            connect(tmp_path / "jd_text.db", "text")) as text:
        for sid in [*CATALOG, "unlisted"]:
            job = make_job(1, source_id=sid, company="样本", title="软件产品经理",
                           description="岗位职责：支持海外客户", grad_year=None if sid == "paused" else 2027)
            ingest_run(conn, sid, [job], ts=T(2) if sid == "corp" else T(3))
            upsert_texts(text, [job], ts=T(3))
        conn.commit()
        text.commit()
        yield conn, text


@pytest.mark.parametrize("filters,expected", [
    ({"source_kind": "aggregator"}, {"external", "campus"}),
    ({"source_kind": "official"}, {"corp", "paused"}),
    ({"source_kind": "unknown"}, {"unlisted", "partial"}),
    ({"source_state": "enabled"}, {"corp", "external", "campus", "partial"}),
    ({"source_state": "disabled"}, {"paused"}),
    ({"source_state": "unknown"}, {"unlisted"}),
    ({"record_kind": "position"}, {"corp", "paused", "external"}),
    ({"record_kind": "recruitment_notice"}, {"campus"}),
    ({"record_kind": "unknown"}, {"unlisted", "partial"}),
    ({"record_kind": "unknown", "source_state": "enabled"}, {"partial"}),
    ({"record_kind": "unknown", "source_kind": "unknown"}, {"partial", "unlisted"}),
    ({"source_kind": "official", "record_kind": "recruitment_notice"}, set()),
])
def test_each_filter_uses_only_catalog_evidence(sources, filters, expected):
    conn, _ = sources
    meta = {}
    rows = q.search_jobs(conn, meta=meta, **filters)
    assert {r["source_id"] for r in rows} == expected
    assert meta["source_filters"] == filters and meta["total"] == len(expected)
    q.search_jobs(conn, meta=meta)
    assert "source_filters" not in meta


def test_source_selection_precedes_group_and_limit(sources):
    conn, _ = sources
    meta = {}
    row, = q.search_jobs(conn, source_kind="official", observed_only=True, limit=1, dedupe=True, meta=meta)
    assert row["source_id"] == "corp" and row["variants"] == meta["total"] == 1
    row, = q.search_jobs(conn, source_kind="aggregator", dedupe=True, meta=meta)
    assert row["variants"] == 2 and meta["total"] == 1
    q.search_jobs(conn, source_kind="aggregator", limit=1, meta=meta)
    assert meta["total"] == 2 and meta["truncated"]


def test_source_selection_scopes_missing_field_statistics(sources):
    conn, _ = sources
    meta = {}
    q.search_jobs(conn, source_kind="official", grad_year=2027, meta=meta)
    assert meta["filter_coverage"]["grad_year"]["total"] == 2
    assert meta["filter_coverage"]["grad_year"]["unknown"] == 1
    q.search_jobs(conn, source_state="enabled", grad_year=2027, meta=meta)
    assert meta["filter_coverage"]["grad_year"]["unknown"] == 0


def test_combined_scope_applies_to_full_text_before_matching(sources, monkeypatch):
    conn, text = sources
    monkeypatch.setenv("JOBRADAR_BUILD_SEARCH_INDEX", "0")
    candidate_sets = []
    original = q._jd_ids

    def capture(db, term, candidates):
        candidate_sets.append(candidates)
        return original(db, term, candidates)

    monkeypatch.setattr(q, "_jd_ids", capture)
    row, = q.search_jobs(conn, text="海外", text_conn=text,
                         source_kind="aggregator", record_kind="position")
    assert row["source_id"] == "external"
    assert candidate_sets == [{"external:1"}]


@pytest.mark.parametrize("field", ["source_kind", "source_state", "record_kind"])
@pytest.mark.parametrize("value", ["", "bogus", False, 1, ["official"]])
def test_unsupported_source_values_do_not_widen_the_query(jobs_db, field, value):
    with pytest.raises(ValueError, match=field):
        q.search_jobs(jobs_db, **{field: value})


@pytest.mark.parametrize("state", ["disabled", "unknown"])
def test_conflicting_source_request_is_explicit(jobs_db, state):
    with pytest.raises(ValueError, match="observed_only"):
        q.search_jobs(jobs_db, observed_only=True, source_state=state)


def test_absent_catalog_keeps_unknowns_without_guessing(sources, monkeypatch):
    conn, _ = sources
    monkeypatch.setattr(source_catalog, "catalog", lambda: {})
    assert len(q.search_jobs(conn, source_state="unknown")) == 6
    assert not q.search_jobs(conn, source_kind="official")
    assert not q.search_jobs(conn, record_kind="position")


def test_cli_and_mcp_search_share_source_scope(sources, capsys):
    cli.main(["search", "--source-kind", "aggregator", "--source-state", "enabled",
              "--record-kind", "position", "--observed-only"])
    data = json.loads(capsys.readouterr().out)
    mcp = pytest.importorskip("jobradar.mcp_server")
    remote = mcp.search_jobs(source_kind="aggregator", source_state="enabled",
                             record_kind="position", observed_only=True)
    assert data["source_filters"] == remote["source_filters"]
    for result in [data, remote]:
        assert result["total"] == 1 and result["results"][0]["id"] == "external:1"


def test_empty_scope_keeps_employer_index_information(sources):
    conn, _ = sources
    meta = {}
    assert not q.search_jobs(conn, company="样本", source_kind="official",
                             record_kind="recruitment_notice", meta=meta)
    assert meta["empty_reason"] == "no_matching_jobs"
    assert meta["company_coverage"]["visible_jobs"] == 6
    assert any("来源" in hint for hint in meta["hints"])
