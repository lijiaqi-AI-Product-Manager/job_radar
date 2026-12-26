"""Resolve a pasted public URL against this snapshot, without following it."""

import asyncio
import json
from contextlib import closing

import pytest

from helpers import T, make_job
from jobradar import cli, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

DIRECT = "https://jobs.example.invalid/offer?id=42#/position"
SHARED = "https://jobs.example.invalid/campus"


@pytest.fixture
def links(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(9))
    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "s1": {"enabled": True, "record_kind": "position"},
        "pool": {"adapter": "netease", "record_kind": "position"},
    })
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as text:
        items = [make_job(1, url=DIRECT, requirements="每周实习三天。")]
        items += [make_job(i, url=SHARED, company="甲" if i < 8 else "乙") for i in range(2, 18)]
        items.append(make_job(18, url=DIRECT.replace("42", "43"), apply_end="2026-10-08"))
        ingest_run(jobs, "s1", items, ts=T(8))
        upsert_texts(text, items, ts=T(7))
        jobs.execute("UPDATE job SET closed_at=? WHERE id='s1:1'", (T(9),))
        ingest_run(jobs, "pool", [make_job(1, source_id="pool", url=SHARED + "/all")], ts=T(8))
        ingest_run(jobs, "jsonportal-cec", [
            make_job(1, source_id="jsonportal-cec", url="https://campus.cec.com.cn/position/123")
        ], ts=T(8))
        jobs.commit()
        text.commit()
        yield jobs, text


def test_exact_history_match_returns_the_same_closed_role_and_passages_as_id(links):
    meta = {}
    expected = q.get_jobs(*links, ["s1:1"], focus=["attendance"])
    result = q.lookup_job(*links, url=DIRECT, meta=meta, previous_as_of=T(7), focus=["attendance"])
    assert result == expected
    assert result[0]["availability"] == "closed" and result[0]["passages"]
    assert meta["url_match"]["match"] == "unique" and meta["url_match"]["total"] == 1
    assert meta["data_as_of_changed"] and meta["found"]


def test_expired_but_not_delisted_job_is_distinguished(links):
    meta = {}
    row, = q.lookup_job(*links, url=DIRECT.replace("42", "43"), meta=meta)
    assert row["availability"] == "expired" and row["closed_at"] is None


def test_shared_link_lists_bounded_choices_without_choosing_a_vacancy(links):
    meta = {}
    assert not q.lookup_job(*links, url=SHARED, meta=meta)
    match = meta["url_match"]
    assert match["match"] == "ambiguous" and not meta["found"] and match["total"] == 16
    assert len(match["candidates"]) == 10 and match["truncated"]
    assert len({row["id"] for row in match["candidates"]}) == 10
    for candidate in match["candidates"]:
        assert set(candidate) == {"id", "company", "title", "cities", "recruit_type"}


@pytest.mark.parametrize("url", [SHARED + "/all", "https://campus.cec.com.cn/position?positionType=0"])
def test_even_a_single_project_listing_needs_confirmation(links, url):
    meta = {}
    assert q.lookup_job(*links, url=url, meta=meta) == []
    assert meta["url_match"]["match"] == "listing"
    assert meta["url_match"]["total"] == 1 and meta["url_match"]["candidates"][0]["title"]


def test_an_exact_legacy_detail_url_keeps_the_audited_redirect(links):
    old = "https://campus.cec.com.cn/position/123"
    row, = q.lookup_job(*links, url=old)
    assert row["recorded_url"] == old and row["url_scope"] == "project_listing"


@pytest.mark.parametrize("other", [
    DIRECT.split("#")[0], DIRECT.replace("42", "420"), DIRECT.replace("offer", "Offer"),
    DIRECT + "?utm_source=test", DIRECT.replace("42", "%34%32"), DIRECT + "'OR'1'='1",
])
def test_no_substring_query_rewrite_or_tracking_guess(links, other):
    meta = {}
    assert not q.lookup_job(*links, url=other, meta=meta)
    assert meta["url_match"]["match"] == "none" and meta["url_match"]["total"] == 0
    assert other not in json.dumps(meta)


@pytest.mark.parametrize("url", [
    "file:///notes", "javascript:void(0)", "https://", "https://user:private@host.invalid/jobs",
    "https://example.invalid/?access_token=private", "https://example.invalid/?%74oken=private",
    "https://example.invalid/a b", "https://example.invalid/\nfoo", "https://[private", "https://host:bad/",
    "https://jobs.example.invalid/" + "a" * 4096, [], False, "",
])
def test_invalid_links_and_obvious_credentials_are_rejected_without_echoing_input(links, url):
    with pytest.raises(ValueError, match="URL") as error:
        q.lookup_job(*links, url=url)
    assert "private" not in str(error.value)


@pytest.mark.parametrize("options", [
    {}, {"url": DIRECT, "job_id": "s1:1"}, {"url": DIRECT, "also": ["s1:2"]}, {"also": ["s1:1"]},
    {"job_id": "s1:1", "also": "s1:2"}, {"url": SHARED, "focus": ["not-a-topic"]},
    {"url": SHARED, "previous_as_of": "invalid"},
])
def test_conflicting_or_incomplete_lookups_fail_explicitly(links, options):
    with pytest.raises(ValueError):
        q.lookup_job(*links, **options)


def test_reuse_does_not_leak_a_previous_lookup_or_time(links):
    meta = {}
    q.lookup_job(*links, url=DIRECT, previous_as_of=T(7), meta=meta)
    q.lookup_job(*links, url=SHARED, meta=meta)
    assert not meta["found"] and "request_slots" not in meta and "previous_as_of" not in meta
    q.lookup_job(*links, job_id="s1:1", meta=meta)
    assert meta["found"] and "url_match" not in meta


def test_mcp_and_cli_both_accept_exact_links_without_opening_a_browser(links, capsys):
    mcp = pytest.importorskip("jobradar.mcp_server")
    cli.main(["show", "--url", DIRECT, "--focus", "attendance"])
    local = json.loads(capsys.readouterr().out)
    packet = asyncio.run(mcp.server.call_tool("get_job", {"url": DIRECT, "focus": ["attendance"]}))
    assert not packet.is_error
    assert json.loads(packet.content[0].text) == local
    assert local["found"] and local["results"][0]["id"] == "s1:1"
    missing = asyncio.run(mcp.server.call_tool("get_job", {"url": SHARED + "/no"}))
    assert not missing.is_error and json.loads(missing.content[0].text)["url_match"]["match"] == "none"
