"""The skill link, installation and public counts must travel together in every translation."""

import json
import re
from pathlib import Path

import pytest

from jobradar import __version__

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/lijiaqi-AI-Product-Manager/job_radar"
READMES = sorted(ROOT.glob("README*.md"))


def test_release_index_keeps_all_language_editions():
    assert {p.name for p in READMES} == {"README.md", *(f"README.{code}.md" for code in "en de fr es ja ko ru".split())}


@pytest.mark.parametrize("path", READMES, ids=lambda p: p.name)
def test_every_language_offers_the_actual_skill_before_setup(path):
    body = path.read_text(encoding="utf-8")
    download = f"{URL}/releases/download/v{__version__}/jobradar-skill.zip"
    assert download in body and body.index(download) < body.index("pip install")
    assert "Job Radar" in body[:180] and "Skill" in body[:300]
    assert "jobradar doctor --quick" in body and "jobradar --version" in body
    assert "jobradar update" in body and 'pip install --upgrade "jobsearchradar[mcp]"' in body
    assert "jobradar-mcp" in body and "/blob/main/docs/SKILL-GUIDE.md" in body


@pytest.mark.parametrize("path", READMES, ids=lambda p: p.name)
def test_release_examples_stay_in_the_conversation(path):
    text = path.read_text(encoding="utf-8")
    assert 'jobradar show "<job_id>" --focus' in text and "--period this-week" in text
    assert "jobradar sources --summary" in text and "--by company" in text
    assert len(re.findall("^> ", text, re.M)) >= 4
    for obsolete in ("shortlist.html", "--format html", "search-3.gif", "shortlist-3.png", "radar-3.png"):
        assert obsolete not in text


@pytest.mark.parametrize("path", READMES, ids=lambda p: p.name)
def test_headline_coverage_is_bound_to_one_release_generation(path):
    snapshot = json.loads((ROOT / "docs/release-snapshot.json").read_text(encoding="utf-8"))
    assert "preservation_sha256" in snapshot and "previous" in snapshot
    text = path.read_text(encoding="utf-8")
    assert snapshot["count_as_of"] in text and snapshot["data_as_of"] in text
    for key in ("total_jobs", "visible_jobs", "calendar_entries", "calendar_manual"):
        assert f"{snapshot[key]:,}" in text
    assert text.count("<!-- project-growth:start -->") == 1


def test_skill_paths_are_linked_to_the_current_installation_target():
    target = json.loads((ROOT / "docs/install-target.json").read_text(encoding="utf-8"))
    assert target["version"] == __version__
    assert f"/archive/v{__version__}.zip" in (ROOT / "docs/INSTALLATION.md").read_text(encoding="utf-8")
    for path in ("GETTING-STARTED.md", "CANDIDATE-SEARCH.md", "INSTALLATION.md", "SKILL-GUIDE.md"):
        text = (ROOT / "docs" / path).read_text(encoding="utf-8")
        assert "--format html" not in text and "导出网页" not in text and "离线网页" not in text


@pytest.mark.parametrize("path", READMES, ids=lambda p: p.name)
def test_scoped_shortlist_example_is_accessible_from_every_edition(path):
    text = path.read_text(encoding="utf-8").split("<!-- project-growth:start -->")[0]
    assert f"Job Radar Skill · {__version__}" in text
    assert "within_ids" in text and "review_unknowns" in text
    assert "/skill/jobradar/references/candidate-workflow.md" in text
