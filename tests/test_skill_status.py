"""Help answer which companies are associated with a failing source, without guessing."""

import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect


@pytest.fixture
def status(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(cli, "now_ts", lambda: T(9))
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs:
        rows = [make_job(i, source_id="shared", company=f"示例{i}", apply_end="2026-10-08" if i == 7 else None)
                for i in range(8)]
        rows.extend([make_job(10 + i, source_id="shared", company="腾讯") for i in range(2)])
        ingest_run(jobs, "shared", rows, ts=T(8))
        ingest_run(jobs, "shared", [], ts=T(9), ok=False, error="fetch https://jobs.example.invalid?t=private-marker")
        ingest_run(jobs, "missing", [], ts=T(9), ok=False, error="ReadTimeout")
        ingest_run(jobs, "recovered", [], ts=T(7), ok=False, error="ReadTimeout")
        ingest_run(jobs, "recovered", [make_job(1, source_id="recovered", company="腾讯")], ts=T(9))
        ingest_run(jobs, "old", [make_job(1, source_id="old", company="甲")], ts=T(2))
        jobs.commit()
        yield jobs


def test_history_supports_a_bounded_company_sample_for_each_failed_source(status):
    rows, info = q.status_report(status, now=T(9), last_status="failed", include_companies=True)
    assert info["counts"]["sources"] == info["counts"]["failed"] == 2
    assert info["scope"]["last_status"] == "failed" and info["counts"]["stale"] == 1
    assert info["counts"]["open_jobs"] == 9
    assert info["scope"]["association"] == "recorded_jobs"
    assert info["omitted_sources"] == 0
    by_id = {row["source_id"]: row for row in rows}
    shared = by_id["shared"]
    assert shared["last_ok"] == T(8) and shared["last_run"] == T(9)
    assert len(shared["companies"]) == 5 and shared["omitted_companies"] == 4
    assert shared["companies"][0] == {"company": "腾讯", "records": 2, "visible": 2}
    assert by_id["missing"]["companies"] == [] and by_id["missing"]["omitted_companies"] == 0
    assert "private-marker" not in json.dumps([rows, info])


def test_company_filter_counts_only_its_records_in_a_shared_source(status):
    rows, meta = q.status_report(status, now=T(9), company="腾讯")
    assert meta["company_match"]["match"] == "exact"
    assert {row["source_id"]: row["open_jobs"] for row in rows} == {"shared": 2, "recovered": 1}
    assert meta["counts"]["open_jobs"] == 3 and meta["counts"]["failed"] == 1
    assert meta["scope"]["company"] == "腾讯"
    assert "示例0" not in json.dumps([rows, meta], ensure_ascii=False)


def test_expired_history_is_counted_separately_without_implying_availability(status):
    rows, info = q.status_report(status, now=T(9), company="示例7", include_companies=True)
    assert info["counts"]["open_jobs"] == 0
    assert rows[0]["companies"] == [{"company": "示例7", "records": 1, "visible": 0}]


def test_never_infer_a_company_from_a_failed_source_name(status):
    rows, meta = q.status_report(status, now=T(9), company="missing")
    assert not rows and meta["company_match"]["match"] == "none"
    assert meta["counts"]["sources"] == 0


def test_source_id_is_exact_and_problem_selection_keeps_old_successes(status):
    rows, info = q.status_report(status, now=T(9), source_id="share")
    assert rows == [] and info["counts"]["sources"] == 0
    rows, info = q.status_report(status, now=T(9), problems_only=True)
    assert {row["source_id"] for row in rows} == {"old", "missing", "shared"}
    assert info["counts"]["stale"] == 2 and info["counts"]["failed"] == 2


def test_recovered_source_does_not_count_as_a_current_failure(status):
    rows, info = q.status_report(status, now=T(9), source_id="recovered", last_status="failed")
    assert rows == [] and info["counts"]["sources"] == 0


@pytest.mark.parametrize("params", [
    {"source_id": "  "}, {"last_status": "stale"}, {"last_status": []}, {"last_status": ""},
    {"include_companies": "maybe"}, {"company": ""}, {"source_id": 3}, {"problems_only": 1},
])
def test_invalid_scope_must_not_return_unfiltered_records(status, params):
    with pytest.raises(ValueError):
        q.status_report(status, now=T(9), **params)


def test_verbose_does_not_change_filtered_counts_or_silently_drop_a_company(status):
    for n in range(18):
        ingest_run(status, f"problem-{n}", [], ts=T(9), ok=False)
    limited, short = q.status_report(status, now=T(9), last_status="failed")
    full, complete = q.status_report(status, now=T(9), last_status="failed", verbose=True)
    assert len(limited) == 10 and short["omitted_sources"] == 10
    assert len(full) == 20 and complete["omitted_sources"] == 0
    assert short["counts"] == complete["counts"] and limited[0]["source_id"] == "shared"


def test_compact_and_expanded_channels_agree_for_filtered_sources(status, capsys, monkeypatch):
    server = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(server, "now_ts", lambda: T(9))
    cli.main(["sources", "--last-status", "failed", "--include-companies", "--summary"])
    local = json.loads(capsys.readouterr().out)
    remote = server.data_status(last_status="failed", include_companies=True)
    assert remote == local and remote["results"][0]["companies"][0]["company"] == "腾讯"
    assert "private-marker" not in json.dumps(server.data_status(verbose=True))


def test_large_source_sets_have_a_bounded_number_of_queries(status):
    trace = []
    status.set_trace_callback(trace.append)
    q.status_report(status, now=T(9), last_status="failed", include_companies=True, verbose=True)
    assert len(trace) <= 7


def test_catalog_scope_uses_current_catalog_and_does_not_assume_missing_ones_enabled(status, monkeypatch):
    from jobradar import source_catalog

    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "shared": {"enabled": True}, "old": {"enabled": False}, "missing": {"enabled": True},
    })
    _, all_sources = q.status_report(status, now=T(9))
    assert all_sources["by_source_state"] == {"enabled": 2, "disabled": 1, "unknown": 1}
    rows, report = q.status_report(status, now=T(9), source_state="enabled", company="腾讯")
    assert report["counts"]["open_jobs"] == 2 and report["scope"]["source_state"] == "enabled"
    assert report["by_source_state"] == {"enabled": 1, "disabled": 0, "unknown": 0}
    assert rows[0]["source_id"] == "shared" and rows[0]["source_state"] == "enabled"
    rows, _ = q.status_report(status, now=T(9), source_state="unknown")
    assert [r["source_id"] for r in rows] == ["recovered"]


def test_catalog_scope_summary_matches_full_list_across_clients(status, capsys, monkeypatch):
    mcp = pytest.importorskip("jobradar.mcp_server")
    monkeypatch.setattr(mcp, "now_ts", lambda: T(9))
    cli.main(["sources", "--summary", "--source-state", "unknown"])
    local = json.loads(capsys.readouterr().out)
    assert local == mcp.data_status(source_state="unknown")
    assert local["counts"]["sources"] == local["by_source_state"]["unknown"] == 4
    with pytest.raises(ValueError, match="source_state"):
        q.status_report(status, now=T(9), source_state="none")


def test_problem_groups_explain_stale_without_counting_failed_rows_twice(status):
    _, report = q.status_report(status, now=T(9))
    groups = {(g["status"], g["reason"]): (g["sources"], g["visible_records"])
              for g in report["problem_groups"]}
    assert groups == {("failed", "source_error"): (1, 9), ("failed", "ReadTimeout"): (1, 0),
                      ("ok", "stale"): (1, 1)}
    assert "private-marker" not in json.dumps(report)
    _, scoped = q.status_report(status, now=T(9), company="腾讯")
    assert scoped["problem_groups"] == [
        {"status": "failed", "reason": "source_error", "sources": 1, "visible_records": 2}]


def test_problem_groups_include_unlisted_issues_without_raw_links(status):
    for i in range(15):
        ingest_run(status, f"compliance-{i}", [], ts=T(9), ok=False,
                   error="ComplianceError: https://example.invalid/private-marker robots.txt blocked")
    rows, report = q.status_report(status, now=T(9), last_status="failed")
    assert len(rows) == 10 and report["omitted_sources"] == 7
    assert sum(row["sources"] for row in report["problem_groups"]) == 17
    assert {"status": "failed", "reason": "ComplianceError", "sources": 15,
            "visible_records": 0} in report["problem_groups"]
    assert "private-marker" not in json.dumps([rows, report])


def test_problem_groups_future_success_and_latest_rejection(status):
    ingest_run(status, "clock", [make_job(source_id="clock")], ts=T(10))
    ingest_run(status, "recovered", [], ts=T(9, 1))
    _, report = q.status_report(status, now=T(9))
    keys = {(g["status"], g["reason"]) for g in report["problem_groups"]}
    assert ("ok", "clock_skew") in keys and ("rejected", "empty result") in keys
