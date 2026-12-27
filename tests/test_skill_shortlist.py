"""A search is one reproducible scope even for cross-company candidate lists."""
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
def pool(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    monkeypatch.setattr(q, "now_ts", lambda: T(10))
    monkeypatch.setattr(source_catalog, "catalog", lambda: {
        "s1": {"enabled": True, "source_kind": "official", "record_kind": "position"},
        "s2": {"enabled": True, "source_kind": "aggregator", "record_kind": "position"},
    })
    rows = [make_job(i, company="腾讯" if i < 4 else "京东", title=title,
                     cities=["上海"] if i == 4 else ["深圳"],
                     requirements="熟悉 Python。" if i % 2 else "中文。")
            for i, title in enumerate(["开发", "AI研发", "研发开发", "A_100%", "产品研发", "开发"], 1)]
    with closing(connect(tmp_path / "jobs.db", "jobs")) as j, closing(connect(tmp_path / "jd_text.db", "text")) as x:
        ingest_run(j, "s1", rows, ts=T(9))
        upsert_texts(x, rows, ts=T(9))
        j.commit()
        x.commit()
        yield j, x


def parity(cmd, kwargs, capsys, *, compare=False):
    mcp = pytest.importorskip("jobradar.mcp_server")
    cli.main([*(["compare", "腾讯", "京东"] if compare else ["search"]), *cmd])
    local = json.loads(capsys.readouterr().out)
    if compare:
        kwargs["companies"] = ["腾讯", "京东"]
    packet = asyncio.run(mcp.server.call_tool("compare_roles" if compare else "search_jobs", kwargs))
    assert not packet.is_error, packet
    remote = json.loads(packet.content[0].text)
    assert remote["results"] == local["results"]
    return local


def ids(rows):
    return [r["id"] for r in rows]


@pytest.mark.parametrize("compare", [True, False])
def test_title_union_with_shared_results_and_hard_filters(pool, capsys, compare):
    out = parity(["--title-any", "研发", "--title-any", "开发", "--city", "深圳"],
                 dict(title_any=["研发", "开发"], city="深圳"), capsys, compare=compare)
    assert out["query"]["title_any"] == ["研发", "开发"]
    if compare:
        assert ids(out["results"]["腾讯"]) == ["s1:1", "s1:2", "s1:3"]
        assert ids(out["results"]["京东"]) == ["s1:5", "s1:6"]
    else:
        assert out["total"] == 5


def test_title_union_literal_and_intersection(pool):
    j, x = pool
    assert ids(q.search_jobs(j, title_any=["%", "_"])) == ["s1:4"]
    assert ids(q.search_jobs(j, title_any=["ai", "开发"], keyword="研发")) == ["s1:2", "s1:3"]
    assert ids(q.search_jobs(j, title_any=["研发", "开发"], text="Python", text_conn=x,
                             exclude_keywords=["产品"])) == ["s1:1", "s1:3"]


def test_title_union_bound_to_page(pool):
    j, _ = pool
    meta = {}
    q.search_jobs(j, title_any=[" 开发 ", "开发"], limit=1, meta=meta)
    assert meta["query"]["title_any"] == ["开发"]
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(j, title_any=["研发"], after=meta["next_page"])


@pytest.mark.parametrize("terms", [[], "研发", [" "], [None], ["x" * 257], [str(i) for i in range(17)]])
def test_title_union_invalid_input_never_widens(pool, terms):
    with pytest.raises(ValueError, match="title_any"):
        q.search_jobs(pool[0], title_any=terms)


def test_within_ids_matches_only_the_supplied_records_and_reports_absence(pool, capsys):
    rows = ["s1:4", "s1:1", "gone:0", "s1:1"]
    command = [item for job in rows for item in ["--within-id", job]]
    out = parity([*command, "--city", "深圳"], dict(within_ids=rows, city="深圳"), capsys)
    assert ids(out["results"]) == ["s1:1"]
    assert out["query"]["within_ids"] == rows[:3]
    assert out["shortlist"] == {"unique": 3, "missing_ids": ["gone:0"]}
    assert out["filter_coverage"]["cities"]["total"] == 2


def test_within_ids_applies_before_text_and_can_include_closed_records(pool):
    j, x = pool
    j.execute("UPDATE job SET closed_at=? WHERE id='s1:3'", (T(10),))
    args = dict(within_ids=["s1:3", "s1:6"], text_conn=x, text="Python")
    meta = {}
    assert q.search_jobs(j, **args, meta=meta) == [] and meta["shortlist"]["missing_ids"] == []
    assert ids(q.search_jobs(j, **args, include_closed=True)) == ["s1:3"]
    q.search_jobs(j, meta=meta)
    assert "shortlist" not in meta and "within_ids" not in meta["query"]


@pytest.mark.parametrize("identity", ["s1:1", [], ["   "], ["a" * 4097], [1], ["a"] * 101])
def test_within_ids_requires_an_explicit_nonempty_set(pool, identity):
    with pytest.raises(ValueError, match="within_ids"):
        q.search_jobs(pool[0], within_ids=identity)


@pytest.mark.parametrize("compare", [True, False])
def test_exclude_ids_no_other_record_is_lost(pool, capsys, compare):
    out = parity(["--exclude-id", "s1:1", "--exclude-id", "none", "--keyword", "开发"],
                 dict(exclude_ids=["s1:1", "none"], keyword="开发"), capsys, compare=compare)
    rows = out["results"]
    assert ids(rows["腾讯"] + rows["京东"] if compare else rows) == ["s1:3", "s1:6"]
    assert out["query"]["exclude_ids"] == ["s1:1", "none"]


def test_exclude_ids_is_exact_and_scoped_before_pagination(pool):
    j, _ = pool
    meta = {}
    options = dict(within_ids=["s1:1", "s1:2", "s1:3"], exclude_ids=["s1:1", "1' OR 1=1"], limit=1)
    assert ids(q.search_jobs(j, meta=meta, **options)) == ["s1:2"]
    assert meta["total"] == 2
    assert ids(q.search_jobs(j, after=meta["next_page"], **options)) == ["s1:3"]
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(j, after=meta["next_page"], within_ids=options["within_ids"])


def test_exclude_ids_never_treats_a_string_as_a_list(pool):
    with pytest.raises(ValueError, match="exclude_ids"):
        q.search_jobs(pool[0], exclude_ids="s1:1")


@pytest.mark.parametrize("compare", [True, False])
def test_latest_ok_rejects_latest_failure_even_when_last_observation_was_fresh(pool, capsys, compare):
    j, _ = pool
    ingest_run(j, "s1", [], ts=T(10), ok=False, error="ReadTimeout")
    ingest_run(j, "s2", [make_job(7, title="开发", company="京东", source_id="s2")], ts=T(8))
    j.commit()
    assert len(q.search_jobs(j, observed_only=True)) == 7
    out = parity(["--latest-ok-only", "--keyword", "开发"],
                 dict(latest_ok_only=True, keyword="开发"), capsys, compare=compare)
    assert out["query"]["observed_only"] and out["query"]["latest_ok_only"]
    rows = out["results"]
    assert ids(rows["腾讯"] + rows["京东"] if compare else rows) == ["s2:7"]


def test_latest_ok_requires_last_attempt_order_by_id_within_same_second(pool):
    j, _ = pool
    assert ingest_run(j, "s1", [], ts=T(9)).status == "rejected"
    before = j.total_changes
    assert not q.search_jobs(j, latest_ok_only=True)
    assert j.total_changes == before and len(q.search_jobs(j)) == 6
    ingest_run(j, "s1", [make_job(i) for i in range(1, 7)], ts=T(9))
    assert len(q.search_jobs(j, latest_ok_only=True)) == 6


@pytest.mark.parametrize("stamp", [T(7, 23), T(10, 1)])
def test_latest_ok_rejects_old_and_future_evidence(pool, stamp):
    j, _ = pool
    j.execute("UPDATE job SET last_seen=?", (stamp,))
    j.execute("UPDATE source_run SET ts=?", (stamp,))
    assert not q.search_jobs(j, latest_ok_only=True)


@pytest.mark.parametrize("flags", [{"include_closed": True}, {"source_state": "disabled"}, {"latest_ok_only": 1}])
def test_latest_ok_rejects_conflicts(pool, flags):
    with pytest.raises(ValueError):
        q.search_jobs(pool[0], **{"latest_ok_only": True, **flags})


@pytest.mark.parametrize("compare", [True, False])
def test_first_seen_period_uses_beijing_midnight_not_source_dates(pool, capsys, compare):
    j, _ = pool
    j.execute("UPDATE job SET first_seen=? WHERE id='s1:1'", (T(9, 16),))
    j.execute("UPDATE job SET first_seen=? WHERE id='s1:6'", (T(10, 1),))
    j.commit()
    out = parity(["--first-seen-period", "today", "--keyword", "开发"],
                 dict(first_seen_period="today", keyword="开发"), capsys, compare=compare)
    rows = out["results"]
    assert ids(rows["腾讯"] + rows["京东"] if compare else rows) == ["s1:1"]
    assert out["query"]["first_seen_period"] == "today"
    assert not q.search_jobs(j, first_seen_period="today", source_date_after="2026-01-01")


def test_first_seen_period_window_folds_pages_after_date_filter(pool):
    j, _ = pool
    meta = {}
    options = dict(first_seen_period="yesterday", dedupe=True)
    first = q.search_jobs(j, limit=2, meta=meta, **options)
    assert meta["total"] == 6
    assert meta["first_seen_window"] == q.event_window(period="yesterday", now=T(10))
    assert first + q.search_jobs(j, after=meta["next_page"], **options) == q.search_jobs(j, dedupe=True)
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(j, after=meta["next_page"], first_seen_period="this_month")
    q.search_jobs(j, meta=meta)
    assert "first_seen_window" not in meta


@pytest.mark.parametrize("period", ["", 0, "past_week", "rolling"])
def test_first_seen_period_invalid_input_never_widens(pool, period):
    with pytest.raises(ValueError, match="period"):
        q.search_jobs(pool[0], first_seen_period=period)


def test_deadline_distance_keeps_missing_and_closed_distinct(pool):
    j, x = pool
    for index, end in enumerate(["09", "10", "11"], 1):
        j.execute("UPDATE job SET apply_end=? WHERE id=?", ("2026-10-" + end, f"s1:{index}"))
    j.execute("UPDATE job SET closed_at=? WHERE id='s1:3'", (T(9),))
    rows = q.search_jobs(j, include_closed=True)
    assert [r["days_to_deadline"] for r in rows[:4]] == [-1, 0, 1, None]
    assert [r["deadline_state"] for r in rows[:4]] == ["past", "today", "upcoming", "unknown"]
    assert rows[2]["availability"] == "closed" and any("下架" in h for h in rows[2]["source_warnings"])
    assert q.get_job(j, x, "s1:2")["deadline_state"] == "today"
    assert q.compare_roles(j, x, ["腾讯"], keyword="研发")["腾讯"][0]["days_to_deadline"] == 0


def test_deadline_distance_rolls_over_at_beijing_midnight(pool, monkeypatch):
    j, x = pool
    j.execute("UPDATE job SET apply_end='2026-10-10'")
    monkeypatch.setattr(q, "now_ts", lambda: T(10, 15))
    assert q.get_job(j, x, "s1:1")["days_to_deadline"] == 0
    monkeypatch.setattr(q, "now_ts", lambda: T(10, 16))
    assert not q.search_jobs(j)
    assert q.get_job(j, x, "s1:1")["days_to_deadline"] == -1


def test_variant_of_uses_the_same_key_as_folding_and_keeps_pagination(pool, capsys):
    j, _ = pool
    j.execute("UPDATE job SET title='同岗', department=NULL, batch=NULL")
    j.execute("UPDATE job SET cities=? WHERE company_id=(SELECT company_id FROM job WHERE id='s1:1')",
              (json.dumps(["深圳", "上海"]),))
    j.execute("UPDATE job SET cities=? WHERE id='s1:2'", (json.dumps(["上海", "深圳", "上海"]),))
    j.execute("UPDATE job SET batch='提前批' WHERE id='s1:3'")
    j.commit()
    row = q.search_jobs(j, dedupe=True)[0]
    assert row["variants"] == 2
    meta = {}
    args = dict(variant_of=row["id"], dedupe=False)
    head = q.search_jobs(j, limit=1, meta=meta, **args)
    tail = q.search_jobs(j, after=meta["next_page"], **args)
    assert ids(head + tail) == ["s1:1", "s1:2"]
    out = parity(["--variant-of", row["id"], "--no-dedupe"], args, capsys)
    assert ids(out["results"]) == ids(head + tail) and out["variant_reference_found"]
    assert out["query"]["variant_of"] == row["id"] and out["count_unit"] == "records"
    assert not q.search_jobs(j, city="北京", **args)


def test_variant_of_unknown_id_never_selects_a_different_group(pool):
    j, _ = pool
    meta = {}
    assert q.search_jobs(j, variant_of="missing:1", meta=meta) == []
    assert meta["variant_reference_found"] is False
    q.search_jobs(j, meta=meta)
    assert "variant_reference_found" not in meta


@pytest.mark.parametrize("options", [{"variant_of": ""}, {"variant_of": []},
                                      {"variant_of": "s1:1", "dedupe": True}])
def test_variant_of_requires_id_and_unfolded_results(pool, options):
    with pytest.raises(ValueError, match="variant_of"):
        q.search_jobs(pool[0], **options)


@pytest.mark.parametrize("compare", [False, True])
def test_exact_source_drilldown_preserves_company_filter_and_counts(pool, compare, capsys):
    j, _ = pool
    ingest_run(j, "s2", [make_job(7, title="开发", source_id="s2")], ts=T(10))
    j.commit()
    _, summary = q.status_report(j, now=T(10), source_id="s1")
    assert len(q.search_jobs(j, source_id="s1")) == summary["counts"]["open_jobs"] == 6
    out = parity(["--keyword", "开发", "--source-id", "s1"], dict(keyword="开发", source_id="s1"), capsys,
                 compare=compare)
    rows = out["results"]
    assert ids(rows["腾讯"] + rows["京东"] if compare else rows) == ["s1:1", "s1:3", "s1:6"]
    assert out["query"]["source_id"] == "s1"


@pytest.mark.parametrize("param", ["s", "S1", "s%", "s1, s2", "none"])
def test_exact_source_does_not_guess_or_expand_prefixes(pool, param):
    assert not q.search_jobs(pool[0], source_id=param, source_kind="official")


@pytest.mark.parametrize("param", ["", "  ", [], False, 1])
def test_exact_source_empty_identifier_cannot_expand_to_all(pool, param):
    with pytest.raises(ValueError, match="source_id"):
        q.search_jobs(pool[0], source_id=param)


def test_company_identity_literal_is_preferred_over_equivalent_spellings(pool):
    j, _ = pool
    ingest_run(j, "s2", [make_job(7, source_id="s2", company="AB Test"),
                         make_job(8, source_id="s2", company="ABTest")], ts=T(9))
    assert ids(q.search_jobs(j, company="AB Test")) == ["s2:7"]
    assert ids(q.search_jobs(j, company="ABTest")) == ["s2:8"]
    meta = {}
    assert not q.search_jobs(j, company="ａｂtest", meta=meta)
    assert meta["company_match"]["match"] == "ambiguous"
    assert set(meta["company_match"]["candidates"]) == {"AB Test", "ABTest"}
    with pytest.raises(ValueError, match="不唯一"):
        q.search_jobs(j, exclude_companies=["ａｂtest"])


def test_company_identity_marks_aliases_without_collapsing_the_legacy_mapping(pool):
    j, x = pool
    ingest_run(j, "s2", [make_job(7, source_id="s2", company="宝洁")], ts=T(9))
    names = ["宝洁", "腾讯", "P&G", "未收录", "p&g"]
    meta = {}
    result = q.compare_roles(j, x, names, keyword="开发", meta=meta)
    assert list(result) == names
    assert meta["shared_employers"] == [{"company": "宝洁", "inputs": ["宝洁", "P&G", "p&g"]}]
    assert result["宝洁"] == result["P&G"]
    q.compare_roles(j, x, ["宝洁", "腾讯"], keyword="开发", meta=meta)
    assert not meta["shared_employers"]


def test_guided_decisions_replay_from_the_packaged_skill(pool, tmp_path, capsys):
    import importlib.util
    import re
    import shlex
    import zipfile
    from pathlib import Path

    script = Path(__file__).resolve().parents[1] / "scripts/package_skill.py"
    spec = importlib.util.spec_from_file_location("jobradar_packer", script)
    packer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(packer)
    path = tmp_path / "skill.zip"
    packer.package(path)
    capsys.readouterr()
    with zipfile.ZipFile(path) as archive:
        guide = archive.read("references/candidate-workflow.md").decode()
    pairs = re.findall(r"```json\n([^\n]+)\n```\n\n```bash\n(jobradar [^\n]+)\n```", guide)
    assert len(pairs) == 6
    mcp = pytest.importorskip("jobradar.mcp_server")
    previous = {}
    for index, (line, cmd) in enumerate(pairs):
        for key, value in previous.items():
            line = line.replace(json.dumps(key), json.dumps(value))
        tool = json.loads(line)
        packet = asyncio.run(mcp.server.call_tool(tool["tool"], tool["arguments"]))
        assert not packet.is_error
        remote = json.loads(packet.content[0].text)
        cli.main([previous.get(word, word) for word in shlex.split(cmd)[1:]])
        local = json.loads(capsys.readouterr().out)
        assert local["results"] == remote["results"]
        for name in ("query", "data_as_of", "total", "review_only", "company_counts"):
            assert local.get(name) == remote.get(name)
        if not index:
            first = local["results"]
            previous = {"<ID1>": first[0]["id"], "<ID2>": first[1]["id"]}
        elif index == 1:
            assert not local["results"] and local["review_only"]
        elif index == 2:
            assert set(ids(local["results"])) == set(previous.values())
        elif index == 3:
            assert ids(local["results"]) == [previous["<ID2>"], previous["<ID1>"]]
        elif index == 4:
            assert not set(ids(local["results"])).intersection(previous.values())
        else:
            assert all(local["results"].values())


def test_search_focus_remains_pageable_without_inventing_eligibility(pool, capsys):
    j, x = pool
    data = parity(["--focus", "language", "--focus", "experience", "--keyword", "开发", "--limit", "2"],
                  dict(focus=["language", "experience"], keyword="开发", limit=2), capsys)
    criteria = dict(text_conn=x, focus=["language", "experience"], keyword="开发", dedupe=True)
    assert data["query"]["focus"] == criteria["focus"] and data["total"] == 3
    rows = data["results"] + q.search_jobs(j, **criteria, after=data["next_page"])
    assert ids(rows) == ids(q.search_jobs(j, keyword="开发", dedupe=True))
    assert all(r["has_text"] and "requirements" not in r and "description" not in r for r in rows)
    with pytest.raises(ValueError, match="重新"):
        q.search_jobs(j, after=data["next_page"], **{**criteria, "focus": ["major"]})


def test_search_focus_same_passages_as_detail_and_comparison(pool):
    j, x = pool
    x.execute("UPDATE job_text SET requirements='每周必须到岗四天，不支持远程。'")
    topics = ["attendance", "work_mode"]
    hits = q.search_jobs(j, text_conn=x, focus=topics, keyword="开发", company="腾讯")
    detail = q.get_jobs(j, x, ids(hits), focus=topics)
    compare = q.compare_roles(j, x, ["腾讯"], focus=topics, keyword="开发")["腾讯"]
    assert [h["passages"] for h in hits] == [d["passages"] for d in detail] == [r["passages"] for r in compare]
    assert all(hit["passages"] for hit in hits)
    rows = q.search_jobs(j, focus=topics)
    assert all(not r["has_text"] and r["text_state"] == "not_loaded" for r in rows)


def test_search_focus_does_not_fetch_body_per_row(pool):
    j, x = pool
    sql = []
    x.set_trace_callback(sql.append)
    assert len(q.search_jobs(j, text_conn=x, focus=["travel", "pay"])) == 6
    assert len([s for s in sql if s.startswith("SELECT")]) == 1
    with pytest.raises(ValueError, match="focus"):
        q.search_jobs(j, text_conn=x, focus=["unknown"])


def test_option_consistency_when_comparison_has_no_selector(pool):
    with pytest.raises(ValueError, match="title_any"):
        q.compare_roles(*pool, ["腾讯"])
    with pytest.raises(SystemExit, match="--title-any"):
        cli.main(["compare", "腾讯"])
    mcp = pytest.importorskip("jobradar.mcp_server")
    assert "title_any" in mcp.compare_roles(["腾讯"])["error"]


def test_option_consistency_across_core_cli_and_mcp():
    import inspect
    from typing import get_args

    mcp = pytest.importorskip("jobradar.mcp_server")
    assert set(get_args(mcp.Topic)) == set(q.PASSAGE_TOPICS)
    assert set(get_args(mcp.Period)) == set(q.PERIODS)
    assert set(get_args(mcp.ReviewField)) == set(q.REVIEW_FIELDS)
    assert set(get_args(mcp.DateKind)) == set(q.SOURCE_DATE_KINDS)
    mapping = {"type": "recruit_type", "exclude_city": "exclude_cities", "exclude_company": "exclude_companies",
               "exclude_keyword": "exclude_keywords", "exclude_category": "exclude_categories",
               "within_id": "within_ids", "exclude_id": "exclude_ids"}
    for tokens, function in [(["search"], "search_jobs"), (["compare", "腾讯"], "compare_roles")]:
        args = vars(cli.build_parser().parse_args(tokens))
        cli_flags = {mapping.get(k, k) for k in args if k not in {"lang", "cmd", "fn", "table", "format", "output"}}
        mcp_flags = set(inspect.signature(getattr(mcp, function)).parameters) - {"lang"}
        core_flags = set(inspect.signature(getattr(q, function)).parameters)
        core_flags -= {"conn", "jobs_conn", "text_conn", "meta", "_with_text", "_clock"}
        assert cli_flags == core_flags == mcp_flags


def test_installed_parity_flags_filter_or_passage_drift_but_not_elapsed_time(pool):
    import runpy
    from copy import deepcopy
    from pathlib import Path

    smoke = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/check_installed_cli.py"))
    mcp = pytest.importorskip("jobradar.mcp_server")
    result = mcp.search_jobs(title_any=["研发", "开发"], focus=["degree"], exclude_ids=["s1:3"])
    other = deepcopy(result)
    other["query"]["query_at"] = T(11)
    other["results"][0]["source_age_hours"] = 11
    same = smoke["same_shortlist"]
    assert same(result, other)
    other["results"][0]["passages"].append({"text": "unrelated"})
    assert not same(result, other)
    assert not same(result, {**result, "total": result["total"] + 1})
    assert not same(result, {**result, "query": {**result["query"], "city": "广州"}})
