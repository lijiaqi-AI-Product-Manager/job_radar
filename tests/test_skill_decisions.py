"""Decision support returns auditable evidence, never fabricated eligibility."""
import asyncio
import json

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts


def role(jobs, text, content):
    item = make_job(1, grad_year=None, requirements=content)
    ingest_run(jobs, "s1", [item], ts=T(9))
    upsert_texts(text, [item], ts=T(5))
    return item.id


@pytest.mark.parametrize(("topic", "line", "expected"), [
    ("graduation", "面向2026年9月至2027年8月毕业的同学。", True),
    ("graduation", "毕业时间不限。", True),
    ("graduation", "预计2027届应届生。", True),
    ("graduation", "Expected graduation in September 2027.", True),
    ("graduation", "需要提供毕业设计作品。", False),
    ("enrollment", "需保持在校生身份。", True),
    ("enrollment", "仅面向全日制在读学生。", True),
    ("enrollment", "Must be enrolled in a degree program.", True),
    ("enrollment", "负责维护在校园区内的设备。", False),
])
def test_student_status_clues_are_not_cohort_fields(jobs_db, text_db, topic, line, expected):
    item = role(jobs_db, text_db, "前句。" + line)
    row, = q.get_jobs(jobs_db, text_db, [item], focus=[topic])
    assert [r["text"] for r in row["passages"]] == ([line] if expected else [])
    assert row["grad_year"] is None


def test_student_focus_cli_and_mcp(tmp_path, monkeypatch, capsys):
    from contextlib import closing

    from jobradar.store.migrate import connect

    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    mcp = pytest.importorskip("jobradar.mcp_server")
    with closing(connect(tmp_path / "jobs.db", "jobs")) as j, closing(connect(tmp_path / "jd_text.db", "text")) as x:
        item = role(j, x, "2027届在读学生。")
        j.commit()
        x.commit()
    cli.main(["show", item, "--focus", "graduation", "--focus", "enrollment"])
    local = json.loads(capsys.readouterr().out)
    packet = asyncio.run(mcp.server.call_tool("get_job", {
        "job_id": item, "focus": ["graduation", "enrollment"]}))
    assert not packet.is_error and json.loads(packet.content[0].text)["results"] == local["results"]
    assert local["results"][0]["passages"][0]["topics"] == ["graduation", "enrollment"]


@pytest.mark.parametrize(("topic", "line", "expected"), [
    ("travel", "需接受不定期出差，预计占30%。", True),
    ("travel", "不安排外派。", True),
    ("travel", "No travel required.", True),
    ("travel", "负责开发旅游产品。", False),
    ("shifts", "无夜班，周末轮休。", True),
    ("shifts", "Willing to work rotating shifts.", True),
    ("shifts", "管理夜间活动。", False),
    ("work_permit", "需已有本地工作许可。", True),
    ("work_permit", "We cannot offer visa sponsorship.", True),
    ("work_permit", "熟悉工作流程。", False),
])
def test_mobility_topics_preserve_limits(jobs_db, text_db, topic, line, expected):
    item = role(jobs_db, text_db, "外地岗位。" + line)
    row, = q.get_jobs(jobs_db, text_db, [item], focus=[topic])
    assert [r["text"] for r in row["passages"]] == ([line] if expected else [])
    assert row["unmatched_topics"] == ([] if expected else [topic])
    assert "eligible" not in row


@pytest.mark.parametrize(("topic", "phrase"), [
    ("materials", "请附上作品集链接。"),
    ("materials", "无需提交成绩单、推荐信。"),
    ("materials", "Attach portfolio and transcripts if available."),
    ("application_window", "投递截止时间为6月2日18:00。"),
    ("application_window", "网申时间待定。"),
    ("application_window", "Application deadline is Friday."),
])
def test_materials_and_application_dates_are_clues_only(jobs_db, text_db, topic, phrase):
    item = role(jobs_db, text_db, "业务截止日期。面试时间。" + phrase)
    row, = q.get_jobs(jobs_db, text_db, [item], focus=[topic])
    assert [p["text"] for p in row["passages"]] == [phrase]
    assert row["apply_end"] is None


def test_materials_across_fields_do_not_replace_each_other(jobs_db, text_db):
    job = make_job(requirements="需提交成绩单。", description="无需提交作品集。")
    ingest_run(jobs_db, "s1", [job], ts=T(8))
    upsert_texts(text_db, [job], ts=T(8))
    row, = q.get_jobs(jobs_db, text_db, [job.id], focus=["materials"])
    assert [r["field"] for r in row["passages"]] == ["requirements", "description"]


def test_comparison_focus_matches_details_without_dropping_missing_rows(jobs_db, text_db):
    item = role(jobs_db, text_db, "在读学生。实习三个月。其他内容。")
    ingest_run(jobs_db, "s2", [make_job(source_id="s2", company="美团")], ts=T(9))
    meta = {}
    options = dict(keyword="后端", meta=meta)
    names = ["腾讯", "美团", "未知"]
    scoped = q.compare_roles(jobs_db, text_db, names, focus=["duration", "pay"], **options)
    assert list(scoped) == names and not scoped["未知"]
    expected = q.get_jobs(jobs_db, text_db, [item], focus=["duration", "pay"])[0]
    assert scoped["腾讯"][0]["passages"] == expected["passages"]
    assert scoped["腾讯"][0]["unmatched_topics"] == ["pay"]
    assert not scoped["美团"][0]["has_text"]
    assert "requirements" not in scoped["腾讯"][0]
    assert meta["query"]["focus"] == ["duration", "pay"]
    full = q.compare_roles(jobs_db, text_db, names, **options)
    assert "focus" not in meta["query"] and "其他内容" in full["腾讯"][0]["requirements"]


@pytest.mark.parametrize("topics", [[], ["unrecognized"], "pay"])
def test_comparison_rejects_invalid_topics_even_for_no_matches(jobs_db, text_db, topics):
    with pytest.raises(ValueError, match="focus"):
        q.compare_roles(jobs_db, text_db, ["未知"], keyword="后端", focus=topics)


def test_comparison_channel_parity(tmp_path, monkeypatch, capsys):
    from contextlib import closing

    from jobradar.store.migrate import connect

    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    mcp = pytest.importorskip("jobradar.mcp_server")
    with closing(connect(tmp_path / "jobs.db", "jobs")) as j, closing(connect(tmp_path / "jd_text.db", "text")) as x:
        role(j, x, "仅面向在读学生。")
        j.commit()
        x.commit()
    cli.main(["compare", "腾讯", "--keyword", "后端", "--focus", "enrollment"])
    local = json.loads(capsys.readouterr().out)
    packet = asyncio.run(mcp.server.call_tool("compare_roles", {
        "companies": ["腾讯"], "keyword": "后端", "focus": ["enrollment"]}))
    assert not packet.is_error and json.loads(packet.content[0].text)["results"] == local["results"]
    assert local["results"]["腾讯"][0]["passages"][0]["topics"] == ["enrollment"]


@pytest.mark.parametrize(("stamp", "state", "older"), [
    (T(7), "fresh", True), (T(6, 23), "older_than_48h", True),
    (T(9), "fresh", False), (T(9, 1), "clock_skew", False),
])
def test_text_state_is_independent_from_job_age(jobs_db, text_db, stamp, state, older, monkeypatch):
    monkeypatch.setattr(q, "now_ts", lambda: T(9))
    item = role(jobs_db, text_db, "明确的任职要求。")
    text_db.execute("UPDATE job_text SET fetched_at=?", (stamp,))
    for row in [q.get_job(jobs_db, text_db, item), q.search_jobs(jobs_db, text_conn=text_db)[0],
                q.compare_roles(jobs_db, text_db, ["腾讯"], keyword="后端", focus=["pay"])["腾讯"][0]]:
        assert row["text_state"] == state and row["text_before_listing"] is older
        assert row["job_stale"] is False and row["qualification_evidence"]["text_observed_at"] == stamp


def test_text_state_separates_no_body_from_absent_library(jobs_db, text_db):
    ingest_run(jobs_db, "s1", [make_job()], ts=T(8))
    for text, state in [(None, "not_loaded"), (text_db, "missing")]:
        for row in [q.get_job(jobs_db, text, "s1:1"), q.search_jobs(jobs_db, text_conn=text)[0]]:
            assert row["text_state"] == state and row["text_before_listing"] is None


def test_term_evidence_uses_real_offsets_and_preserves_negation(jobs_db, text_db):
    item = make_job(title="Python工程师", description="İ" * 50 + "不支持远程办公。", requirements="实习需 100% 出勤。")
    ingest_run(jobs_db, "s1", [item], ts=T(9))
    upsert_texts(text_db, [item], ts=T(9))
    row, = q.search_jobs(jobs_db, text_conn=text_db, text="python 远程 100% 远程")
    evidence = {span["term"]: span for span in row["term_evidence"]}
    assert "100%" in row["match"] and "不支持远程" in evidence["远程"]["context"]
    assert evidence["python"]["field"] == "title" and evidence["100%"]["field"] == "requirements"
    assert evidence["远程"]["start"] == 53 and len(evidence) == 3
    for term, span in evidence.items():
        actual = getattr(item, span["field"])[span["start"]:span["end"]]
        assert actual.lower() == term and actual in span["context"]
    assert row["term_evidence"] == q.compare_roles(
        jobs_db, text_db, ["腾讯"], text="python 远程 100%", focus=["work_mode"])["腾讯"][0]["term_evidence"]


def test_term_evidence_distinguishes_title_only_and_empty_body(jobs_db, text_db):
    ingest_run(jobs_db, "s1", [make_job(title="CAD_设计师")], ts=T(9))
    row, = q.search_jobs(jobs_db, text_conn=text_db, text="cad_")
    assert row["match"] is None and row["term_evidence"][0]["field"] == "title"
    assert "term_evidence" not in q.search_jobs(jobs_db)[0]
