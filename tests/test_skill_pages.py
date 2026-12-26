"""Follow '再来几条' without losing filters, folded representatives or a changed snapshot."""

import asyncio
import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect


@pytest.fixture
def search_data(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(6))
    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "s1": {"source_kind": "official", "record_kind": "position", "enabled": True}})
    rows = [make_job(i, title=f"研发 {i // 2}", requirements="有测试经验优先" if i % 3 else None,
                     apply_end=f"2026-10-{20 - i // 2:02}" if i < 8 else None)
            for i in range(12)]
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as text:
        ingest_run(jobs, "s1", rows, ts=T(5))
        upsert_texts(text, rows, ts=T(5))
        jobs.commit()
        text.commit()
        yield jobs, text


@pytest.mark.parametrize("dedupe", [True, False])
@pytest.mark.parametrize("sort", ["deadline", "recent", None])
@pytest.mark.parametrize("extra", [{}, {"text": "测试"}, {"degree": "本科", "source_kind": "official",
                                                "observed_only": True, "exclude_keywords": ["研发 0"]}])
def test_walk_in_different_page_sizes_is_ordered_contiguous_and_complete(search_data, dedupe, sort, extra):
    jobs, text = search_data
    options = dict(dedupe=dedupe, sort_by=sort, text_conn=text, **extra)
    expected = q.search_jobs(jobs, **options)
    response, meta = [], {}
    next_page = None
    for page_size in (2, 1, 4, 6):
        before = len(response)
        rows = q.search_jobs(jobs, **options, meta=meta, limit=page_size, after=next_page)
        assert rows and all("_total" not in row for row in rows)
        response.extend(rows)
        assert meta["total"] == len(expected) and meta["returned"] == len(rows)
        assert meta["page"] == {"first": before + 1, "last": len(response),
                                "remaining": len(expected) - len(response)}
        next_page = meta["next_page"]
        if next_page is None:
            break
        assert len(next_page) < 100 and "测试" not in next_page
    assert response == expected and next_page is None
    assert len({row["id"] for row in response}) == len(response)


def first(jobs, **options):
    meta = {}
    q.search_jobs(jobs, limit=2, meta=meta, **options)
    return meta["next_page"]


@pytest.mark.parametrize("changed", [
    {"city": "北京"}, {"grad_year": 2027}, {"include_closed": True}, {"keyword": "研发"},
    {"contains": True}, {"exclude_categories": ["财务"]}, {"sort_by": "recent"},
    {"dedupe": True}, {"observed_only": True}, {"source_kind": "official"}, {"record_kind": "position"},
    {"degree": "本科"}, {"include_frontline": True}, {"exclude_store": True},
])
def test_new_search_conditions_cannot_reuse_old_position(search_data, changed):
    jobs, _ = search_data
    cursor = first(jobs)
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(jobs, after=cursor, **changed)


@pytest.mark.parametrize("after", [True, 0, 1, -1, "", [], {}, "2", "1.a", "1." + "a" * 5000,
                                   "0." + "a" * 64, "-1." + "a" * 64])
def test_arbitrary_offsets_and_malformed_markers_are_refused(search_data, after):
    with pytest.raises(ValueError, match="after"):
        q.search_jobs(search_data[0], after=after)


def test_edited_cursor_does_not_return_an_unrelated_page(search_data):
    jobs, _ = search_data
    marker = first(jobs)
    for edited in [marker[:-1] + ("0" if marker[-1] != "0" else "1"), "99" + marker]:
        with pytest.raises(ValueError, match="after|重新"):
            q.search_jobs(jobs, after=edited, meta={})


def test_same_day_and_a_different_limit_can_continue_without_metadata(search_data, monkeypatch):
    jobs, _ = search_data
    after = first(jobs, city="深圳")
    monkeypatch.setattr(q, "now_ts", lambda: T(6, 1))
    assert q.search_jobs(jobs, cities=["深圳"], after=after, limit=3) == q.search_jobs(jobs)[2:5]


def test_beijing_day_rollover_requires_a_new_search(search_data, monkeypatch):
    jobs, _ = search_data
    after = first(jobs)
    monkeypatch.setattr(q, "now_ts", lambda: T(6, 16))
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(jobs, after=after)


@pytest.mark.parametrize("change", ["snapshot", "anchor", "count"])
def test_snapshot_record_or_boundary_changes_invalidate_the_position(search_data, change):
    jobs, _ = search_data
    marker = first(jobs)
    if change == "snapshot":
        jobs.execute("UPDATE source_run SET ts=?", (T(5, 1),))
    elif change == "anchor":
        anchor = q.search_jobs(jobs)[1]["id"]
        jobs.execute("UPDATE job SET first_seen=? WHERE id=?", (T(2), anchor))
    else:
        jobs.execute("UPDATE job SET closed_at=? WHERE id=?", (T(5), q.search_jobs(jobs)[-1]["id"]))
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(jobs, after=marker)


def test_empty_search_clears_a_reused_position_and_has_no_ordinal(search_data):
    meta = {}
    q.search_jobs(search_data[0], limit=1, meta=meta)
    assert meta["next_page"]
    q.search_jobs(search_data[0], limit=1, meta=meta, city="杭州")
    assert meta["next_page"] is None
    assert meta["page"] == {"first": None, "last": None, "remaining": 0}


def test_real_cli_and_mcp_can_exchange_positions_and_recover_from_condition_changes(search_data, capsys):
    server = pytest.importorskip("jobradar.mcp_server").server
    cli.main(["search", "--city", "深圳", "--limit", "2"])
    one = json.loads(capsys.readouterr().out)
    args = {"after": one["next_page"], "limit": 2}
    bad = asyncio.run(server.call_tool("search_jobs", args))
    assert bad.is_error and "重新" in bad.structured_content["error"]
    two = asyncio.run(server.call_tool("search_jobs", {**args, "city": "深圳"}))
    assert not two.is_error
    second = json.loads(two.content[0].text)
    cli.main(["search", "--city", "深圳", "--after", second["next_page"], "--limit", "5"])
    last = json.loads(capsys.readouterr().out)
    assert last["next_page"] is None and last["page"]["first"] == 5
    rows = one["results"] + second["results"] + last["results"]
    assert len(rows) == len({r["id"] for r in rows}) == 6
