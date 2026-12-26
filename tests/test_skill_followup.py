"""A request about previous results follows their IDs, never a new search's order."""

import asyncio
import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

IDS = ["s1:3", "gone:1", "s1:1", "s1:3", "s1:2"]


@pytest.fixture
def data(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(8))
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as text:
        rows = [
            make_job(1, title="同名实习", requirements="每周可到岗三天", apply_end="2026-10-07"),
            make_job(2, title="同名实习", requirements="每周至少四天，硕士及以上学历"),
            make_job(3, title="第三项", description="岗位职责原文"),
        ]
        ingest_run(jobs, "s1", rows, ts=T(7))
        jobs.execute("UPDATE job SET closed_at=? WHERE id='s1:3'", (T(7),))
        upsert_texts(text, rows, ts=T(3))
        jobs.commit()
        text.commit()
        yield jobs, text


def test_prior_order_survives_missing_duplicates_and_closures(data):
    meta = {}
    rows = q.get_jobs(*data, IDS, meta=meta)
    assert [r["id"] for r in rows] == ["s1:3", "s1:1", "s1:2"]
    assert [r["availability"] for r in rows] == ["closed", "expired", "observed_recently"]
    assert [s["job_id"] for s in meta["request_slots"]] == IDS
    assert [s["result_position"] for s in meta["request_slots"]] == [1, None, 2, 1, 3]
    assert meta["missing_job_ids"] == ["gone:1"] and meta["found"] is False
    assert meta["returned"] == 3 and meta["requested"] == 5
    assert rows[0]["description"] == "岗位职责原文" and rows[0]["requirements"] is None
    assert rows[1]["requirements"].endswith("三天") and "四天" in rows[2]["requirements"]
    assert rows[2]["qualification_evidence"]["degree"]["conflict"] is True
    assert all(r["text_observed_at"] == T(3) and r["last_seen"] == T(7) for r in rows)


def test_each_result_matches_the_single_detail_including_source_evidence(data):
    rows = q.get_jobs(*data, IDS)
    assert [q.get_job(*data, row["id"]) for row in rows] == rows
    assert all("source" in row and "url" in row for row in rows)


def test_missing_text_library_keeps_listing_and_unknown_evidence(data):
    rows = q.get_jobs(data[0], None, IDS)
    assert len(rows) == 3
    assert all(row["text_observed_at"] is row["description"] is row["requirements"] is None for row in rows)


def test_batched_lookups_do_not_execute_one_query_per_role(data):
    jobs, text = data
    sql = []
    jobs.set_trace_callback(sql.append)
    text.set_trace_callback(sql.append)
    q.get_jobs(jobs, text, IDS)
    assert len([s for s in sql if s.lstrip().startswith("SELECT")]) <= 3
    assert not any(s.lower().lstrip().startswith(("insert ", "update ", "delete ")) for s in sql)


def test_one_clock_for_all_requested_ids(data, monkeypatch):
    calls = []
    monkeypatch.setattr(q, "now_ts", lambda: calls.append(True) or T(7))
    q.get_jobs(*data, IDS)
    assert len(calls) == 1


def test_no_replacement_for_an_unknown_id_or_sql_metacharacters(data):
    meta = {}
    assert q.get_jobs(*data, ["not-listed", "a' OR 1=1 --"], meta=meta) == []
    assert meta["found"] is False and meta["missing_job_ids"] == ["not-listed", "a' OR 1=1 --"]


@pytest.mark.parametrize("ids", [None, [], "", "s1:1", [" "], [1], ["id\none"], ["x" * 4097], ["s1:1"] * 21])
def test_unsupported_id_batches_are_not_silently_truncated(data, ids):
    with pytest.raises(ValueError):
        q.get_jobs(*data, ids)


@pytest.mark.parametrize("previous,expected", [(T(6), True), (T(7), False)])
def test_changed_data_time_is_marked_without_dropping_exact_ids(data, previous, expected):
    meta = {}
    rows = q.get_jobs(*data, IDS, meta=meta, previous_as_of=previous)
    assert meta["data_as_of_changed"] is expected and meta["previous_as_of"] == previous
    assert [row["id"] for row in rows] == ["s1:3", "s1:1", "s1:2"]


@pytest.mark.parametrize("previous", ["today", "2026-02-30T00:00:00Z", "2026-01-01", 1])
def test_invalid_previous_timestamp_is_rejected(data, previous):
    with pytest.raises(ValueError, match="previous_as_of"):
        q.get_jobs(*data, IDS, previous_as_of=previous)


def test_cli_and_mcp_follow_the_exact_same_order(data, capsys):
    mcp = pytest.importorskip("jobradar.mcp_server")
    extras = [part for item in IDS[1:] for part in ("--also", item)]
    cli.main(["show", IDS[0], *extras, "--previous-as-of", T(4)])
    local = json.loads(capsys.readouterr().out)
    result = asyncio.run(mcp.server.call_tool("get_job", {"job_id": IDS[0], "also": IDS[1:], "previous_as_of": T(4)}))
    assert not result.is_error
    remote = json.loads(result.content[0].text)
    assert local == remote
    assert local["data_as_of_changed"] and local["missing_job_ids"] == ["gone:1"]


def test_legacy_single_lookup_and_missing_job_contract(data, capsys):
    cli.main(["show", "s1:2"])
    value = json.loads(capsys.readouterr().out)
    assert value["found"] and value["results"][0]["id"] == "s1:2"
    cli.main(["show", "not-there"])
    missing = json.loads(capsys.readouterr().out)
    assert not missing["found"] and missing["results"] == []
