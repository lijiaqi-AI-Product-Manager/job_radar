"""Release the same self-contained Skill on Windows and POSIX, without local notes."""

import importlib.util
import shutil
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def bundle(tmp_path):
    spec = importlib.util.spec_from_file_location("package_skill", ROOT / "scripts/package_skill.py")
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    script.SKILL = tmp_path / "副本" / "jobradar"
    shutil.copytree(ROOT / "skill/jobradar", script.SKILL)
    return script


def test_skill_archive_contains_only_reviewed_files(bundle, tmp_path):
    for name in ("references/draft.md", "references/简历.md", ".env", "jobs.db", "references/private.log"):
        (bundle.SKILL / name).write_text("private", encoding="utf8")
    target = tmp_path / "jobradar-skill.zip"
    bundle.package(target)
    with zipfile.ZipFile(target) as z:
        assert sorted(z.namelist()) == sorted(bundle.FILES)
        assert all(b"private" not in z.read(name) for name in z.namelist())
        assert "SKILL.md" in z.namelist()
        assert z.testzip() is None
        z.extractall(tmp_path / "fresh")
    for name in bundle.FILES:
        assert (tmp_path / "fresh" / name).read_text(encoding="utf8") == (bundle.SKILL / name).read_text(encoding="utf8")


def test_export_is_reproducible_across_checkout_line_endings(bundle, tmp_path):
    out = tmp_path / "dist/jobradar-skill.zip"
    bundle.package(out)
    first = out.read_bytes()
    for path in bundle.SKILL.rglob("*.md"):
        path.write_bytes(path.read_text(encoding="utf8").replace("\n", "\r\n").encode())
    bundle.package(out)
    assert first == out.read_bytes()


@pytest.mark.parametrize("old,new", [
    ("name: jobradar", "name: other"),
    ("description:", "summary:"),
    ("name: jobradar", "name: bad\nname: jobradar"),
    ("name: jobradar", "name: jobradar\nunexpected: x"),
    ("---\nname", "name"),
])
def test_skill_entrypoint_requires_importable_metadata(bundle, tmp_path, old, new):
    path = bundle.SKILL / "SKILL.md"
    text = path.read_text(encoding="utf8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf8")
    with pytest.raises(ValueError):
        bundle.package(tmp_path / "bad.zip")


@pytest.mark.parametrize("link", [
    "references/SETUP.md", "references/../references/setup.md", "references/missing.md#part",
    r"references\setup.md", "file:///local", "/etc/hosts", "./../private.md", "references/extra.md",
])
def test_bundle_links_must_resolve_with_portable_exact_paths(bundle, tmp_path, link):
    (bundle.SKILL / "references/extra.md").write_text("draft", encoding="utf8")
    with (bundle.SKILL / "SKILL.md").open("a", encoding="utf8") as f:
        f.write(f"\n[新条目]({link})\n")
    with pytest.raises(ValueError):
        bundle.package(tmp_path / "bad.zip")


def test_skill_is_complete_even_if_a_doc_is_no_longer_linked(bundle, tmp_path):
    path = bundle.SKILL / "SKILL.md"
    path.write_text(path.read_text(encoding="utf8").split("# Job Radar")[0] + "# Job Radar\n", encoding="utf8")
    with pytest.raises(ValueError):
        bundle.package(tmp_path / "bad.zip")


def test_no_reading_documents_through_symbolic_links(bundle, tmp_path):
    external = tmp_path / "notes.md"
    path = bundle.SKILL / "references/fields.md"
    path.rename(external)
    try:
        path.symlink_to(external)
    except OSError:
        pytest.skip("symlink permission required")
    with pytest.raises(ValueError):
        bundle.package(tmp_path / "bad.zip")


def test_pack_failure_does_not_destroy_last_good_bundle(bundle, tmp_path, monkeypatch):
    out = tmp_path / "good.zip"
    bundle.package(out)
    previous = out.read_bytes()
    before = set(tmp_path.iterdir())

    def stop(*args, **kwargs):
        raise OSError("interrupted")

    monkeypatch.setattr(zipfile.ZipFile, "writestr", stop)
    with pytest.raises(OSError, match="interrupted"):
        bundle.package(out)
    assert previous == out.read_bytes()
    assert set(tmp_path.iterdir()) == before


def test_partial_source_checkout_cannot_replace_bundle(bundle, tmp_path):
    out = tmp_path / "good.zip"
    bundle.package(out)
    previous = out.read_bytes()
    (bundle.SKILL / "references/fields.md").unlink()
    with pytest.raises(ValueError):
        bundle.package(out)
    assert previous == out.read_bytes()

def test_entry_routes_all_registered_tools_to_importable_instructions(bundle):
    import ast
    import re

    tools = set()
    module = ast.parse((ROOT / "src/jobradar/mcp_server.py").read_text(encoding="utf8"))
    for node in module.body:
        if isinstance(node, ast.FunctionDef) and any(ast.unparse(item) == "server.tool()" for item in node.decorator_list):
            tools.add(node.name)
    entry = bundle.collect_files()["SKILL.md"].decode()
    assert tools and tools <= set(re.findall(r"`([a-z_]+)`", entry))
    assert "references/calendar.md" in entry and "references/evidence.md" in entry


def test_user_entrypoint_does_not_require_a_frontend_or_file_delivery(bundle):
    for name, data in bundle.collect_files().items():
        assert b"--format html" not in data and b"--output " not in data, name


def test_copyable_skills_root_has_no_accidental_standalone_skill():
    root = ROOT / "skill"
    assert [p for p in root.iterdir() if p.is_file() and p.suffix.lower() == ".md"] == []
    assert {p.parent.name for p in root.glob("*/SKILL.md")} == {"jobradar"}


def test_guide_links_cover_the_actual_reference_tree(bundle):
    guide = (ROOT / "docs/SKILL-GUIDE.md").read_text(encoding="utf8")
    for name in bundle.collect_files():
        assert f"](../skill/jobradar/{name})" in guide
