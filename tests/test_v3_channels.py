import json

import pytest

from helpers import make_job
from jobradar import cli
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect

LANGS = "zh en ja ko fr de es ru".split()


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    conn = connect(tmp_path / "jobs.db", "jobs")
    ingest_run(conn, "s1", [make_job(1), make_job(2, degree_min="博士")], ts="2026-11-01T00:00:00Z")
    conn.close()
    return tmp_path


@pytest.mark.parametrize("lang", LANGS)
@pytest.mark.parametrize("fmt", ["text", "html", "json"])
def test_candidate_exports(sample, capsys, lang, fmt):
    target = sample / f"list.{fmt}"
    argv = ["search", "--degree", "本科", "--sort-by", "deadline", "--lang", lang, "--format", fmt]
    cli.main(argv)
    result = capsys.readouterr().out
    assert "后端开发工程师 1" in result and "后端开发工程师 2" not in result
    if fmt == "json":
        assert len(json.loads(result)["results"]) == 1
    cli.main([*argv, "--output", str(target)])
    assert target.read_text(encoding="utf-8").strip() == result.strip()
    assert not capsys.readouterr().out
    target.write_text("keep", encoding="utf-8")
    with pytest.raises(SystemExit):
        cli.main([*argv, "--output", str(target)])
    assert target.read_text(encoding="utf-8") == "keep"


@pytest.mark.parametrize("lang", LANGS)
def test_mcp_text_and_data(sample, lang):
    server = pytest.importorskip("jobradar.mcp_server")
    params = dict(degree="本科", sort_by="recent")
    localized = server.search_jobs(**params, lang=lang)
    assert "后端开发工程师 1" in localized["summary"]
    assert "后端开发工程师 2" not in localized["summary"]
    original = server.search_jobs(**params)
    assert "summary" not in original
    assert original["results"] == localized["results"]


@pytest.mark.parametrize("lang", LANGS)
def test_empty_install(tmp_path, monkeypatch, lang):
    from jobradar.presentation import render_error

    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    with pytest.raises(SystemExit) as err:
        cli.main(["search", "--lang", lang, "--format", "text"])
    assert render_error("no_data", lang) in str(err.value)
    server = pytest.importorskip("jobradar.mcp_server")
    assert render_error("no_data", lang) in server.search_jobs(lang=lang)["error"]


@pytest.mark.parametrize("opts", [["--format", "html", "--table"], ["--table", "--output", "a"],
                                  ["--lang", "bad"], ["--sort-by", "salary"], ["--degree", "bogus"]])
def test_incompatible_options(sample, opts):
    with pytest.raises(SystemExit):
        cli.main(["search", *opts])


def test_quick_status_distinguishes_readability_from_validation(sample, monkeypatch, capsys):
    monkeypatch.setattr(cli, "_local_db_ok", lambda *a: pytest.fail("unexpected deep scan"))
    cli.main(["doctor", "--quick"])
    status = json.loads(capsys.readouterr().out)
    assert status["integrity_checked"] is False
    assert status["readable"] == {"jobs": True, "text": False, "calendar": False}
    assert status["data_as_of"] == "2026-11-01T00:00:00Z"
    assert "jobradar update" in status["advice"]


def test_quick_status_no_snapshot(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    cli.main(["doctor", "--quick"])
    result = json.loads(capsys.readouterr().out)
    assert result["data_as_of"] is None and not any(result["readable"].values())
    assert "jobradar update" in result["advice"]
    assert not list(tmp_path.glob("*.db"))


def test_quick_status_all_databases(sample, capsys):
    connect(sample / "jd_text.db", "text").close()
    connect(sample / "calendar.db", "calendar").close()
    cli.main(["doctor", "--quick"])
    assert all(json.loads(capsys.readouterr().out)["readable"].values())
