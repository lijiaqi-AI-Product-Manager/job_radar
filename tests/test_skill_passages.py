"""Qualification snippets point into original employer text. They never infer eligibility."""

import json

import pytest

from helpers import T, make_job
from jobradar import cli
from jobradar.core import queries as q
from jobradar.pipeline.ingest import ingest_run, upsert_texts
from jobradar.store.migrate import connect


def extract(jobs, text, topic, content, field="requirements"):
    item = make_job(1, grad_year=None, **{field: content})
    ingest_run(jobs, "s1", [item], ts=T(7))
    upsert_texts(text, [item], ts=T(1))
    return q.get_jobs(jobs, text, [item.id], focus=[topic])[0]


@pytest.mark.parametrize(("topic", "sentence"), [
    ("attendance", "每周至少实习4天，连续实习6个月以上，可尽快到岗者优先。"),
    ("attendance", "能每周实习4天以上者优先。"),
    ("attendance", "一周三天起，可延长至五天。"),
    ("attendance", "3天/周，能全勤者优先。"),
    ("attendance", "Must commit to four days per week."),
    ("duration", "可连续实习三个月及以上。"),
    ("duration", "实习周期不少于 12 周。"),
    ("duration", "Available for 3-6 months."),
    ("work_mode", "本岗位不支持远程办公。"),
    ("work_mode", "能够保证线下实习时长4个月及以上。"),
    ("work_mode", "We do not support remote work."),
    ("conversion", "暂不提供转正机会。"),
    ("conversion", "表现优异者有机会留用。"),
    ("arrival", "需在 8 月初到岗，可协商。"),
    ("language", "有 CET-6 成绩者优先。"),
    ("language", "英语口语流利，日语加分。"),
    ("pay", "实习补贴为 180 元/天。"),
    ("pay", "薪酬面议。"),
    ("experience", "工作经验不限，欢迎应届毕业生。"),
    ("experience", "At least 2 years of experience required."),
    ("major", "专业不限，有统计学背景优先。"),
    ("degree", "2027 届在读本科生或硕士生。"),
])
@pytest.mark.parametrize("field", ["description", "requirements"])
def test_original_offsets_and_qualifiers_are_preserved(jobs_db, text_db, topic, sentence, field):
    original = "其他介绍。 \n  " + sentence + "\n下一个段落。"
    row = extract(jobs_db, text_db, topic, original, field)
    item = row["passages"][0]
    assert item["field"] == field and item["text"] == sentence
    assert original[item["start"]:item["end"]] == sentence
    assert item["topics"] == [topic] and item["clipped"] is False
    assert row["text_observed_at"] == T(1) and row["last_seen"] == T(7)
    assert row["grad_year"] is None and "eligible" not in row
    assert row["text_mode"] == "passages" and "requirements" not in row and "description" not in row
    assert q.get_job(jobs_db, text_db, "s1:1")[field] == original


@pytest.mark.parametrize(("topic", "sentence"), [
    ("duration", "预计在 2027 年 6 月毕业。"),
    ("duration", "2027年8月前取得学位。"),
    ("work_mode", "负责组织线下活动，维护网站。"),
    ("work_mode", "维护远程调试工具。"),
    ("pay", "负责管理业务收入和项目成本。"),
    ("arrival", "毕业时间不限。"),
    ("attendance", "能连续实习三个月以上。"),
])
def test_missing_signal_is_not_a_negative_requirement(jobs_db, text_db, topic, sentence):
    row = extract(jobs_db, text_db, topic, sentence)
    assert not row["passages"] and row["unmatched_topics"] == [topic]
    assert row["has_text"] and row["more_for"] == []


def test_unavailable_text_is_not_confused_with_unmatched_text(jobs_db):
    ingest_run(jobs_db, "s1", [make_job()], ts=T(2))
    row, = q.get_jobs(jobs_db, None, ["s1:1"], focus=["pay"])
    assert not row["has_text"] and row["text_observed_at"] is None
    assert not row["passages"] and row["unmatched_topics"] == ["pay"]


def test_shared_evidence_is_returned_once_and_missing_topics_remain_visible(jobs_db, text_db):
    item = make_job(1, requirements="每周可出勤三天，实习至少 3 个月。", description="专业不限。")
    ingest_run(jobs_db, "s1", [item], ts=T(2))
    upsert_texts(text_db, [item], ts=T(1))
    row, = q.get_jobs(jobs_db, text_db, [item.id], focus=["attendance", "duration", "attendance", "pay", "major"])
    assert len(row["passages"]) == 2
    assert row["passages"][0]["topics"] == ["attendance", "duration"]
    assert row["unmatched_topics"] == ["pay"]


def test_length_limit_is_explicit_and_cannot_drop_the_match(jobs_db, text_db):
    body = "招聘" * 1000 + "不接受远程办公" + "续" * 1000
    row = extract(jobs_db, text_db, "work_mode", body)
    first = row["passages"][0]
    assert first["clipped"] and len(first["text"]) <= 360
    assert "不接受远程办公" in first["text"] and body[first["start"]:first["end"]] == first["text"]


def test_distinct_evidence_cap_is_per_topic_with_overflow_notice(jobs_db, text_db):
    row = extract(jobs_db, text_db, "attendance", "\n".join(f"第{n}组每周三天" for n in range(6)))
    assert len(row["passages"]) == 3 and row["more_for"] == ["attendance"]


@pytest.mark.parametrize("topics", [[], "pay", [None], [10], ["grade"], ["pay", "unknown"]])
def test_bad_topics_cannot_silently_request_the_whole_jd(jobs_db, text_db, topics):
    with pytest.raises(ValueError, match="focus"):
        q.get_jobs(jobs_db, text_db, ["s1:1"], focus=topics)


def test_followup_topic_output_matches_cli_and_mcp(tmp_path, monkeypatch, capsys):
    from contextlib import closing

    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    mcp = pytest.importorskip("jobradar.mcp_server")
    with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs, closing(
            connect(tmp_path / "jd_text.db", "text")) as text:
        extract(jobs, text, "major", "专业不限。实习满 3 个月。")
        jobs.commit()
        text.commit()
    cli.main(["show", "s1:1", "--focus", "major", "--focus", "duration"])
    local = json.loads(capsys.readouterr().out)
    remote = mcp.get_job("s1:1", focus=["major", "duration"])
    assert local["results"] == remote["results"] and len(local["results"][0]["passages"]) == 2
