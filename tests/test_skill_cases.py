"""Every original question has a read-only evidence path or an explicit boundary."""

import importlib.util
import json
from contextlib import closing
from pathlib import Path

import pytest
import yaml

from helpers import make_job
from jobradar import cli, local
from jobradar.pipeline.ingest import ingest_run
from jobradar.store.migrate import connect

ROOT = Path(__file__).resolve().parents[1]
CASES = ROOT / "evals/commands.txt"
QUESTIONS = ROOT / "evals/questions.yaml"


@pytest.fixture
def runner():
    path = ROOT / "scripts/check_skill_cases.py"
    assert path.exists(), "no executable question-to-command mapping"
    spec = importlib.util.spec_from_file_location("check_skill_cases", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_all_original_prompts_are_mapped_and_only_two_require_no_query(runner):
    plan = runner.load_plan()
    questions = yaml.safe_load(QUESTIONS.read_text(encoding="utf-8"))
    assert len(questions) >= 30 and set(plan) == {q["id"] for q in questions}
    assert {k for k, v in plan.items() if not v} == {"neg-03", "neg-04"}
    assert all("refuse_out_of_scope" in q["checks"] for q in questions if not plan[q["id"]])
    assert {step[0] for commands in plan.values() for step in commands} == {
        "search", "show", "calendar", "diff", "trends", "compare", "sources", "doctor", "stats"}


@pytest.mark.parametrize(("key", "required"), [
    ("lookup-01", "腾讯 campus 技术 2027"), ("lookup-02", "字节跳动 北京 intern 算法"),
    ("lookup-03", "美团 杭州 产品经理 campus"), ("lookup-04", "深圳 后端 campus 10"),
    ("lookup-05", "2028 暑期 intern"), ("lookup-06", "阿里巴巴云智能事业群 campus"),
    ("lookup-07", "长鑫存储 campus 2027"), ("lookup-08", "芯片设计 campus"),
    ("diff-01", "腾讯 this-week open"), ("diff-02", "campus 3 close company"),
    ("diff-03", "字节跳动 last-week this-week"), ("diff-04", "show --url @url"),
    ("diff-05", "奇瑞汽车 7 open"), ("trend-01", "腾讯 campus @start @today"),
    ("trend-02", "--by category"), ("trend-03", "@year-ago"),
    ("compare-01", "阿里 字节跳动 算法"), ("compare-02", "腾讯 美团 campus 后端"),
    ("compare-03", "产品经理 intern"), ("compare-04", "论文 算法"),
    ("compare-05", "药明康德 正大天晴 研发 campus"), ("compare-06", "中金公司 中信建投 campus"),
    ("fresh-01", "sources --summary"), ("fresh-02", "doctor --quick"),
    ("fresh-03", "--last-status failed --include-companies"),
    ("neg-01", "某某不存在科技有限公司"), ("neg-02", "腾讯 算法"), ("neg-05", "--missing-field city"),
])
def test_required_scope_is_never_lost(runner, key, required):
    tokens = {word for step in runner.load_plan()[key] for word in step}
    assert set(required.split()) <= tokens


def test_input_refuses_unlabelled_duplicate_or_missing_questions(runner):
    data = CASES.read_text(encoding="utf-8")
    for bad in ("search\n" + data, data + "\n# [diff-02]\ndiff\n", data.replace("# [diff-01]", "# [oops-01]"),
                data.replace("# [lookup-02]", ""), data + "\n# [neg-03]\nsearch"):
        with pytest.raises(ValueError):
            runner.load_plan(bad)


@pytest.mark.parametrize("line", [
    "update", "crawl", "calendar-build", "doctor --robots", "search --output a", "search --out a",
    "search --ou=a", "search --format html", "search --table", "doctor", "stats --help",
    "search --company 腾讯 | foo", "diff ; echo", "search --keyword $(date)", "search --keyword @foo",
    "search --no-such-option", "compare A B --per-company 0", "search --limit 100000", "search -h",
])
def test_unapproved_command_or_option_cannot_run(runner, line):
    with pytest.raises(ValueError):
        runner.parse_step(line)


def test_word_splitting_retains_one_literal_search_value(runner):
    assert runner.parse_step('search --text "PyTorch 大模型" --limit 5') == [
        "search", "--text", "PyTorch 大模型", "--limit", "5"]


def test_execution_failure_does_not_look_like_an_empty_search_or_print_input(runner, monkeypatch, capsys):
    def fail(_):
        print("private-marker")
        raise SystemExit("private-marker")
    monkeypatch.setattr(cli, "main", fail)
    with pytest.raises(ValueError) as err:
        runner.run_cli(["search"])
    assert "private-marker" not in str(err.value)
    assert "private-marker" not in capsys.readouterr().out


@pytest.mark.parametrize("value", ["{}", "not-json", '{"error":"hidden"}', "null", "[]"])
def test_invalid_output_is_not_a_pass(runner, monkeypatch, value):
    monkeypatch.setattr(cli, "main", lambda args: print(value))
    with pytest.raises(ValueError):
        runner.run_cli(["search"])


def test_empty_response_keeps_coverage_state_and_limited_query_cannot_overflow(runner, monkeypatch):
    result = {"data_as_of": "2026-11-03T00:00:00Z", "snapshot_stale": False, "stale": False,
              "results": [], "total": 0, "empty_reason": "no_match"}
    monkeypatch.setattr(cli, "main", lambda args: print(json.dumps(result)))
    assert runner.run_cli(["search", "--limit", "1"]) == result
    result.update(results=[{"id": "a"}, {"id": "b"}], total=2)
    with pytest.raises(ValueError):
        runner.run_cli(["search", "--limit", "1"])


def test_dry_boundaries_never_access_database(runner, monkeypatch):
    monkeypatch.setattr(cli, "main", lambda *a: pytest.fail("unexpected tool call"))
    assert runner.replay("neg-03", [])["mode"] == "manual"
    assert runner.replay("neg-04", [])["mode"] == "manual"


def test_stale_simulation_restores_time_and_keeps_real_file_intact(runner, tmp_path, monkeypatch):
    monkeypatch.setenv("JOBRADAR_HOME", str(tmp_path))
    original = local.now_ts
    with closing(connect(tmp_path / "jobs.db", "jobs")) as conn:
        ingest_run(conn, "s1", [make_job(1)], ts=original())
    before = (tmp_path / "jobs.db").read_bytes()
    summary = runner.replay("fresh-02", runner.load_plan()["fresh-02"])
    assert summary["checks"][0]["snapshot_stale"] is True and summary["mode"] == "simulated"
    assert local.now_ts is original and (tmp_path / "jobs.db").read_bytes() == before


def test_sample_link_can_only_come_from_this_questions_first_step(runner):
    with pytest.raises(ValueError):
        runner.replay("diff-04", [["show", "--url", "@url"]])


def test_workflow_fetches_a_generation_and_does_not_evaluate_untrusted_shell_lines():
    workflow = (ROOT / ".github/workflows/eval-queries.yml").read_text(encoding="utf-8")
    assert "jobradar update --no-index" in workflow and "scripts/check_skill_cases.py" in workflow
    assert "eval " not in workflow and "head -c" not in workflow and "download data-latest" not in workflow
    assert "contents: read" in workflow


@pytest.mark.parametrize("key", ["lookup-01", "lookup-07"])
def test_unknown_cohort_is_a_separate_optional_list_with_the_same_scope(runner, key):
    primary, review = runner.load_plan()[key]
    first, second = (cli.build_parser().parse_args(step) for step in (primary, review))
    assert first.grad_year == 2027 and first.missing_field is None
    assert second.grad_year is None and second.missing_field == "grad_year"
    for option in ("--company", "--type", "--category"):
        assert (primary[primary.index(option) + 1] if option in primary else None) == (
            review[review.index(option) + 1] if option in review else None)


@pytest.mark.parametrize(("key", "role", "scope"), [
    ("lookup-04", "后端开发", "深圳 后端 campus"),
    ("compare-01", "算法", "阿里 字节跳动 算法 intern"),
    ("compare-05", "研发项目管理", "药明康德 正大天晴 campus"),
])
def test_role_sample_rechecks_titles_without_erasing_the_wider_query(runner, key, role, scope):
    primary, same_role = runner.load_plan()[key]
    assert primary[0] == same_role[0]
    assert set(scope.split()) <= set(same_role)
    assert same_role[same_role.index("--keyword") + 1] == role
    assert "--keyword" not in primary or primary[primary.index("--keyword") + 1] != role


def test_parent_company_keyword_is_a_lead_after_the_subsidiary_and_calendar_check(runner):
    direct, batch, title, body = runner.load_plan()["lookup-06"]
    assert direct[direct.index("--company") + 1] == "阿里巴巴云智能事业群"
    assert batch[0] == "calendar"
    for cmd, option in ((title, "--keyword"), (body, "--text")):
        assert cmd[0] == "search" and cmd[cmd.index(option) + 1] == "云智能"
        assert cmd[cmd.index("--company") + 1] == "阿里巴巴" and cmd[cmd.index("--type") + 1] == "campus"


@pytest.mark.parametrize("result", [{}, {"review_only": False}, {"review_only": True, "query": {"missing_field": "city"}}])
def test_a_missing_cohort_result_without_its_exact_review_marker_cannot_pass(runner, monkeypatch, result):
    def fake(_):
        print(json.dumps({"snapshot_stale": False, "data_as_of": "2026-12-26T00:00:00Z", "results": [], **result}))
    monkeypatch.setattr(cli, "main", fake)
    with pytest.raises(ValueError, match="review"):
        runner.run_cli(["search", "--missing-field", "grad_year"])
