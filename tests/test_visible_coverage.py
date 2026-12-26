"""快照可见、源近期成功和岗位本身近期出现是不同口径。"""

import importlib.util
import json
from contextlib import closing
from pathlib import Path

import pytest

from helpers import T, make_job
from jobradar.core import queries as q
from jobradar.models import SourceConfig
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect

spec = importlib.util.spec_from_file_location(
    "coverage_report", Path(__file__).parent.parent / "scripts/coverage_report.py")
cov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cov)


def _source(sid, company, kind="official", enabled=True):
    return SourceConfig(id=sid, company=company, adapter="example", source_kind=kind,
                        enabled=enabled,
                        compliance={"checked_on": "2026-10-30", "robots": "allowed", "terms": "public"})


@pytest.fixture
def sample(tmp_path, monkeypatch, capsys):
    path = tmp_path / "历史 #1.sqlite"
    targets = {"sectors": {"总表": ["腾讯", "甲公司", "乙公司", "暂停公司", "受限公司", "丁公司"]},
               "blocked": {"受限公司": "需登录"}}
    sources = [_source("s1", "腾讯"), _source("agg", "腾讯", "aggregator"),
               _source("older", "甲公司"), _source("other", "乙公司", "aggregator"),
               _source("off", "暂停公司", enabled=False), _source("blocked", "受限公司"),
               _source("different", "丁公司")]
    with closing(connect(path, "jobs")) as conn:
        a = make_job(1, apply_end="2026-10-05")
        b = make_job(2, apply_end="2026-10-04")
        c = make_job(3)
        ingest_run(conn, "s1", [a, b, c], ts=T(2))
        ingest_run(conn, "s1", [a, b], ts=T(5))
        ingest_run(conn, "s1", [], ts=T(5, 1), ok=False, error="ReadTimeout")
        for sid, company, stamp in [
            ("agg", "腾讯", T(5)), ("older", "甲公司", T(3)), ("other", "乙公司", T(4)),
            ("off", "暂停公司", T(5)), ("blocked", "受限公司", T(5)), ("lost", "未知公司", T(5)),
            ("different", "老名字", T(5)),
        ]:
            ingest_run(conn, sid, [make_job(1, source_id=sid, company=company)], ts=stamp)
        conn.commit()
    monkeypatch.setattr(cov, "load_sources", lambda _: sources)
    monkeypatch.setattr(cov, "load_targets", lambda: targets)
    monkeypatch.setattr(cov, "load_careers", lambda _: {})
    monkeypatch.setattr(cov, "load_industries", lambda: {})

    current = T(5, 1)

    def report(*extra, clock=current, db=path):
        argv = ["coverage_report.py", *extra]
        if db is not None:
            argv += ["--db", str(db)]
        if clock is not None:
            argv += ["--as-of", clock]
        monkeypatch.setattr("sys.argv", argv)
        assert cov.main() == 0
        text = capsys.readouterr().out
        return json.loads(text) if "--json" in extra else text

    return path, report


def test_source_inventory_separates_latest_success_from_latest_attempt(sample):
    path, _ = sample
    with closing(connect(path, "jobs")) as conn:
        changes = conn.total_changes
        inventory = {r["source_id"]: r for r in q.source_inventory(conn, now=T(5, 1))}
        assert conn.total_changes == changes
    assert inventory["s1"]["visible"] == 2
    assert inventory["s1"]["observed"] == 1
    assert inventory["s1"]["fresh"] is True
    assert inventory["older"]["fresh"] is False


def test_timezones_preserve_until_end_of_shanghai_deadline(sample):
    _, run = sample
    before = run("--json", clock=T(5, 15))["snapshot"]
    after = run("--json", clock=T(5, 16))["snapshot"]
    assert before["date"] == "2026-10-05" and after["date"] == "2026-10-06"
    assert before["visible_records"] == 9 and after["visible_records"] == 8
    assert before["observed"]["official"] == 1 and after["observed"]["official"] == 0
    assert after["observed"]["aggregator_only"] == 2


def test_coverage_keeps_denominator_and_channel_precedence(sample):
    path, run = sample
    original = path.read_bytes()
    data = run("--json")
    assert path.read_bytes() == original
    assert data["targets"] == 6 and data["covered"] == 4
    result = data["snapshot"]
    assert result["visible"] == {"covered": 3, "official": 2, "aggregator_only": 1, "overlap": 1}
    assert result["fresh_sources"]["covered"] == 2
    assert result["observed"]["covered"] == 2
    assert result["unattributed"] == {"disabled": 1, "unknown": 1, "company_mismatch": 1}
    assert result["observed_records"] == 4  # 腾讯两条，乙公司和受限公司各一条
    assert result["as_of"] == T(5, 1)


def test_snapshot_report_does_not_turn_coverage_into_apply_status(sample):
    _, run = sample
    text = run()
    assert "腾讯（3）" in text and "丁公司（0）" in text
    assert "2026-10-05" in text and "可见记录" in text and "48 小时" in text
    assert "不代表当前可投" in text and "岗位在最近一次" in text


def test_coverage_without_db_does_not_claim_live_counts(sample):
    _, run = sample
    assert "snapshot" not in run("--json", clock=None, db=None)


def test_missing_db_does_not_create_an_empty_file(sample, tmp_path):
    _, run = sample
    missing = tmp_path / "not-here.sqlite"
    with pytest.raises(SystemExit) as err:
        run("--json", db=missing)
    assert err.value.code == 2 and not missing.exists()


@pytest.mark.parametrize("clock", ["2026-02-29T01:02:03Z", "not-a-time", "2026-10-01", "2026-1-1T1:1:1Z"])
def test_invalid_coverage_clock_is_rejected(sample, clock):
    _, run = sample
    with pytest.raises(SystemExit) as err:
        run("--json", clock=clock)
    assert err.value.code == 2


def test_no_clock_without_database(sample):
    _, run = sample
    with pytest.raises(SystemExit) as err:
        run("--json", db=None)
    assert err.value.code == 2


def test_future_success_and_job_with_no_run_never_count_as_recent(jobs_db):
    for n, sid in enumerate(["future", "orphan", "edge", "closed"], start=1):
        ingest_run(jobs_db, sid, [make_job(n, source_id=sid)], ts=T(6) if sid == "future" else T(3))
    jobs_db.execute("DELETE FROM source_run WHERE source_id = 'orphan'")
    jobs_db.execute("UPDATE job SET closed_at=? WHERE source_id='closed'", (T(4),))
    rows = {r["source_id"]: r for r in q.source_inventory(jobs_db, now=T(5))}
    assert set(rows) == {"edge", "future", "orphan"}
    assert [rows[key]["observed"] for key in ("edge", "future", "orphan")] == [1, 0, 0]
    assert not rows["future"]["fresh"] and not rows["orphan"]["fresh"]
