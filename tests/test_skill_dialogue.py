"""Replay the shipped conversation examples through both read-only entry points."""

import asyncio
import importlib.util
import json
import re
import shlex
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

from helpers import make_job
from jobradar import cli, local, source_catalog
from jobradar.core import queries as q
from jobradar.pipeline import calendar
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect

mcp = pytest.importorskip("jobradar.mcp_server")
ROOT = Path(__file__).resolve().parents[1]
NOW = "2026-11-04T02:00:00Z"
TOOLS = {
    "data_status": "sources", "search_jobs": "search", "get_job": "show", "calendar": "calendar",
    "compare_roles": "compare", "recent_changes": "diff", "new_jobs_by_category": "diff",
    "company_trend": "trends", "stats": "stats",
}


@pytest.fixture
def example_text(tmp_path):
    spec = importlib.util.spec_from_file_location("package_skill", ROOT / "scripts/package_skill.py")
    packer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(packer)
    path = tmp_path / "jobradar-skill.zip"
    packer.package(path)
    with zipfile.ZipFile(path) as archive:
        return archive.read("references/examples.md").decode()


def pairs(text):
    matches = re.findall(r"```json\n([^\n]+)\n```\n\n```bash\n(jobradar [^\n]+)\n```", text)
    assert len(matches) == text.count("```json") == text.count("```bash")
    return [(json.loads(packet), shlex.split(cmd)[1:]) for packet, cmd in matches]


def test_shipped_recipes_cover_every_tool_with_valid_json_and_read_only_cli(example_text):
    recipes = pairs(example_text)
    assert {entry["tool"] for entry, _ in recipes} == set(TOOLS)
    for entry, tokens in recipes:
        assert set(entry) == {"tool", "arguments"} and isinstance(entry["arguments"], dict)
        assert tokens[0] == TOOLS[entry["tool"]]
        args = cli.build_parser().parse_args(tokens)
        assert not getattr(args, "output", None)
        assert getattr(args, "format", "json") == "json" and not getattr(args, "table", False)


@pytest.fixture
def example_data(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setenv("JOBRADAR_BUILD_SEARCH_INDEX", "0")
    for module in (cli, mcp, local, q):
        monkeypatch.setattr(module, "now_ts", lambda: NOW)
    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "s1": {"enabled": True, "source_kind": "official", "record_kind": "position"}})
    items = [
        make_job(i, title=f"产品经理实习生{i}", cities=[city], recruit_type="intern",
                 category="产品", subcategory="产品经理", requirements=phrase)
        for i, (city, phrase) in enumerate([
            ("上海", "每周至少四天。"), ("上海", "每周三天优先，至少三个月。"),
            ("深圳", "实习时长两个月以上。"), ("北京", "出差需要提前申请。"),
        ], 1)
    ]
    items += [
        make_job(5, company="京东", subcategory="算法", requirements="有相关经验优先"),
        make_job(6, company="腾讯", subcategory="算法", requirements="算法研究方向"),
    ]
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, \
            closing(connect(tmp_path / "jd_text.db", "text")) as texts, \
            closing(connect(tmp_path / "calendar.db", "calendar")) as cal:
        ingest_run(jobs, "s1", items, ts=NOW)
        upsert_texts(texts, items, ts=NOW)
        calendar.build(cal, jobs, manual=[], sources=[], targets={"sectors": {"x": ["腾讯", "京东"]}}, ts=NOW)
    return tmp_path


def test_packaged_dialogue_reuses_ids_and_returns_the_same_records_on_both_channels(
        example_text, example_data, capsys):
    capsys.readouterr()
    before = {p: p.read_bytes() for p in example_data.glob("*.db")}
    used = set()
    prior = {}
    for entry, tokens in pairs(example_text):
        tool = entry["tool"]
        assert tokens[0] == TOOLS[tool]
        tokens = [prior.get(token, token) for token in tokens]
        parsed = cli.build_parser().parse_args(tokens)
        assert not getattr(parsed, "output", None)
        cli.main(tokens)
        local_data = json.loads(capsys.readouterr().out)
        arguments = json.dumps(entry["arguments"], ensure_ascii=False)
        for key, value in prior.items():
            arguments = arguments.replace(json.dumps(key), json.dumps(value))
        message = asyncio.run(mcp.server.call_tool(tool, json.loads(arguments)))
        assert not message.is_error, message
        remote = json.loads(message.content[0].text)
        assert "error" not in remote
        for name in ("results", "total", "data_as_of", "snapshot_stale", "query", "counts", "window",
                     "request_slots", "jobs", "calendar_as_of", "count_unit", "window_counts", "returned"):
            assert remote.get(name) == local_data.get(name), (tool, name)
        if tool == "search_jobs" and not prior:
            prior = {"<ID1>": remote["results"][0]["id"], "<ID2>": remote["results"][1]["id"],
                     "<AS_OF>": remote["data_as_of"]}
            assert remote["total"] == 2
        if tool == "get_job":
            assert [x["id"] for x in remote["results"]] == [prior["<ID2>"], prior["<ID1>"]]
            assert remote["data_as_of_changed"] is False
            assert all(x["passages"] for x in remote["results"])
        elif tool == "compare_roles":
            assert all(remote["results"].values())
        elif tool == "stats":
            assert remote["jobs"]["open_jobs"] == 6
        elif tool != "data_status":
            assert remote["results"], entry
        used.add(tool)
    assert used == set(TOOLS)
    assert all(path.read_bytes() == original for path, original in before.items())
