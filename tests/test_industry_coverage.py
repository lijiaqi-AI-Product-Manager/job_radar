"""行业代表池的命名和别名只在同一批候选中判定。"""

import importlib.util
import json
from pathlib import Path

import pytest

from jobradar.models import SourceConfig

spec = importlib.util.spec_from_file_location(
    "coverage_report", Path(__file__).parent.parent / "scripts/coverage_report.py")
cov = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cov)


@pytest.fixture
def report(monkeypatch, capsys):
    targets = {"sectors": {"软件": ["腾讯", "京东", "猎聘", "没有来源"]},
               "blocked": {"猎聘": "当前不可核验"}}
    industries = {"平台": {"互联网": ["腾讯"], "云计算": ["腾讯云", "华为云"],
                         "硅片": ["TCL中环"], "招聘": ["猎聘"], "医疗": ["京东健康"]},
                  "其他": {"重复": ["腾讯", "TCL中环"]}}
    sources = [
        SourceConfig(id=f"src-{i}", company=name, adapter="example",
                     compliance={"checked_on": "2026-10-30", "robots": "allowed", "terms": "public"})
        for i, name in enumerate(["腾讯", "京东", "中环股份", "猎聘"])
    ]
    monkeypatch.setattr(cov, "load_targets", lambda: targets)
    monkeypatch.setattr(cov, "load_sources", lambda _: sources)
    monkeypatch.setattr(cov, "load_industries", lambda: industries)
    monkeypatch.setattr(cov, "load_industry_aliases", lambda: {"TCL中环": ["中环股份"]})
    monkeypatch.setattr(cov, "load_careers", lambda _: {})

    def run(*args):
        monkeypatch.setattr("sys.argv", ["coverage_report.py", *args])
        assert cov.main() == 0
        text = capsys.readouterr().out
        return json.loads(text) if "--json" in args else text

    return run


def test_core_exact_company_is_not_a_subsidiary(report):
    data = report("--json")
    assert data["industry_covered"] == 3
    assert data["industry_rows"] == 6
    assert data["industry_by_sector"]["平台"] == {"rows": 5, "covered": 2}


def test_distinct_representatives_and_cross_pool_union(report):
    data = report("--json")
    assert (data["industry_companies"], data["industry_companies_covered"]) == (6, 2)
    assert (data["targets"], data["covered"]) == (4, 2)
    assert (data["union_targets"], data["union_covered"]) == (8, 3)


def test_json_and_markdown_share_the_same_counts(report):
    text = report()
    assert "细分行业覆盖（6 行）" in text
    assert "| 平台 | 5 | 2 | 40% |" in text
    assert "6 家里有源 **2**" in text
    assert "合计目标 **8** 家，已覆盖 **3**" in text


def test_industry_scope_retains_its_own_aliases(report, monkeypatch):
    monkeypatch.setattr(cov, "load_industries", lambda: {"半导体": {"硅片": ["TCL中环"]}})
    assert report("--json")["industry_covered"] == 1


def test_blocked_match_does_not_count_even_with_a_configured_alias(report, monkeypatch):
    monkeypatch.setattr(cov, "load_industries", lambda: {"招聘": {"平台": ["猎聘"]}})
    assert report("--json")["industry_covered"] == 0


def test_optional_empty_industry_pool_does_not_change_core_metrics(report, monkeypatch):
    monkeypatch.setattr(cov, "load_industries", lambda: {})
    data = report("--json")
    assert data["industry_rows"] == data["industry_companies"] == 0
    assert data["union_targets"] == data["targets"]
    assert data["union_covered"] == data["covered"]
