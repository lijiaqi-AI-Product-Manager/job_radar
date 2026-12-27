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
