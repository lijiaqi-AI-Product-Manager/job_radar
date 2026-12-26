"""First-turn checks must not approve a readable but stale snapshot."""

import json
from contextlib import closing

import pytest

from helpers import make_job
from jobradar import cli, local
from jobradar.core import queries
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect

NOW = "2026-11-10T08:00:00Z"


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    for module in (queries, cli, local):
        monkeypatch.setattr(module, "now_ts", lambda: NOW)
    for name, kind in (("jd_text.db", "text"), ("calendar.db", "calendar")):
        connect(tmp_path / name, kind).close()

    def prepare(stamp):
        with closing(connect(tmp_path / "jobs.db", "jobs")) as jobs:
            if stamp:
                ingest_run(jobs, "s1", [make_job(1)], ts=NOW)
                jobs.execute("UPDATE source_run SET ts=?", (stamp,))
                jobs.commit()
    return prepare


def read(capsys, quick=True):
    cli.main(["doctor", "--quick"] if quick else ["doctor"])
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize(("stamp", "state"), [
    ("2026-11-02T08:00:00Z", "stale"), ("2026-11-08T07:59:59Z", "stale"),
    ("2026-11-08T08:00:00Z", "fresh"), ("2026-11-10T08:00:00Z", "fresh"),
    ("2026-11-10T08:00:01Z", "clock_skew"), (None, "missing"),
])
def test_readability_and_time_are_independent(snapshot, capsys, stamp, state):
    snapshot(stamp)
    quick = read(capsys)
    deep = read(capsys, quick=False)
    for payload in (quick, deep):
        assert payload["snapshot_status"] == state and payload["data_as_of"] == stamp
        assert payload["stale"] is payload["snapshot_stale"] is (state != "fresh")
        assert payload["snapshot_clock_skew"] is (state == "clock_skew")
        if state in ("missing", "stale"):
            assert "jobradar update" in payload["advice"]
        elif state == "clock_skew":
            assert "时钟" in payload["advice"] and "已过期" not in payload["advice"]
    assert quick["integrity_checked"] is False and all(quick["readable"].values())


@pytest.mark.parametrize("brief", [False, True])
def test_unparseable_observation_is_not_available_as_a_date(snapshot, capsys, brief):
    snapshot("broken-stamp")
    quick = read(capsys, quick=brief)
    assert quick["snapshot_status"] == "invalid" and quick["snapshot_stale"]
    assert quick["data_as_of"] is None
    if brief:
        assert quick["readable"]["jobs"]
    assert "broken-stamp" not in json.dumps(quick) and "jobradar update" in quick["advice"]


def test_missing_snapshot_does_not_create_files_or_expose_local_paths(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    result = read(capsys)
    assert result["snapshot_status"] == "missing" and result["snapshot_stale"]
    assert not any(result["readable"].values()) and not list(tmp_path.glob("*.db"))
    assert "home" not in result and "data_dir" not in result


def test_first_turn_does_not_open_a_writable_or_migrating_connection(snapshot, monkeypatch, capsys):
    snapshot(NOW)
    monkeypatch.setattr(cli, "connect", lambda *a: pytest.fail("migration"))
    monkeypatch.setattr(cli, "_local_db_ok", lambda *a: pytest.fail("full scan"))
    monkeypatch.setattr(cli, "_open", lambda *a: pytest.fail("regular query"))
    result = read(capsys)
    assert result["snapshot_status"] == "fresh" and result["integrity_checked"] is False
