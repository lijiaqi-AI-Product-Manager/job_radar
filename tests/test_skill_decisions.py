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
