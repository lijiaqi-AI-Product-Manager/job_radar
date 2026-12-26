"""Secure a read-only, generation-pinned proof before the existing PyPI gate."""

import gzip
import hashlib
import importlib.util
import json
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def mod(monkeypatch):
    path = ROOT / "scripts/prepare_release_proof.py"
    assert path.exists()
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    spec = importlib.util.spec_from_file_location("proof", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(data):
    return hashlib.sha256(data).hexdigest()


def generation(seed):
    files, archive = {}, {}
    for name in ("jobs.db.gz", "jd_text.db.gz", "calendar.db.gz"):
        raw = gzip.compress(seed + name.encode(), mtime=0)
        key = sha(raw)[:20] + "-" + name
        archive[key] = raw
        files[name] = {"asset": key, "sha256": sha(raw), "size": len(raw)}
    code = sha(json.dumps(files, sort_keys=True).encode())[:20]
    manifest = json.dumps({"version": 1, "generation": code, "files": files},
                          sort_keys=True, separators=(",", ":")).encode()
    digest = sha(manifest)
    archive[f"manifest-{code}-{digest[:20]}.json"] = manifest
    return {"generation": code, "manifest_sha256": digest}, archive


def mock(archive):
    def response(request):
        assert request.method == "GET" and request.url.host == "github.com"
        assert not request.headers.get("Authorization")
        key = request.url.path.split("/")[-1]
        return httpx.Response(200, content=archive[key])
    return httpx.Client(transport=httpx.MockTransport(response))


def test_both_archives_are_pinned_to_their_original_contents(mod, tmp_path):
    for seed in [b"earlier", b"later"]:
        ident, files = generation(seed)
        with mock(files) as client:
            target = mod.restore(client, ident, tmp_path)
        assert sorted(p.name for p in target.iterdir()) == ["calendar.db", "jd_text.db", "jobs.db"]
        for file in target.iterdir():
            assert file.read_bytes() == seed + file.name.encode() + b".gz"


def test_bad_manifest_cannot_commit_a_database(mod, tmp_path):
    ident, files = generation(b"before")
    key = next(k for k in files if k.startswith("manifest-"))
    files[key] += b" "
    with mock(files) as client, pytest.raises(ValueError):
        mod.restore(client, ident, tmp_path)
    assert not list(tmp_path.rglob("*.db"))


@pytest.mark.parametrize("part", ["jobs", "jd_text", "calendar"])
def test_modified_archive_never_survives_the_digest_check(mod, tmp_path, part):
    ident, files = generation(b"later")
    key = next(k for k in files if k.endswith("-" + part + ".db.gz"))
    files[key] = bytes([files[key][0] ^ 4]) + files[key][1:]
    with mock(files) as client, pytest.raises(ValueError):
        mod.restore(client, ident, tmp_path)
    assert not list(tmp_path.rglob(part + ".db"))


@pytest.mark.parametrize("bad", ["", "A" * 20, "/outside", "../other", "a" * 19, "x" * 20])
def test_unknown_generation_never_controls_a_url_or_path(mod, tmp_path, bad):
    ref, files = generation(b"known")
    ref["generation"] = bad
    with mock(files) as client, pytest.raises(ValueError):
        mod.restore(client, ref, tmp_path)


def test_decompression_has_a_fixed_budget(mod, tmp_path, monkeypatch):
    ref, files = generation(b"big")
    monkeypatch.setattr(mod, "MAX_DATABASE_BYTES", 4)
    with mock(files) as client, pytest.raises(ValueError):
        mod.restore(client, ref, tmp_path)


def test_a_manifest_cannot_redesign_the_generation_or_name_a_path(mod, tmp_path):
    ref, files = generation(b"known")
    key = next(k for k in files if k.startswith("manifest-"))
    payload = json.loads(files.pop(key))
    payload["files"]["jobs.db.gz"]["asset"] = "../other"
    manifest = json.dumps(payload).encode()
    ref["manifest_sha256"] = sha(manifest)
    files[f"manifest-{ref['generation']}-{sha(manifest)[:20]}.json"] = manifest
    with mock(files) as client, pytest.raises(ValueError):
        mod.restore(client, ref, tmp_path)


@pytest.fixture
def inputs():
    previous, _ = generation(b"earlier")
    active, _ = generation(b"now")
    stats = {"total_jobs": 3, "visible_jobs": 2, "calendar_entries": 1, "calendar_manual": 1}
    release = {**stats, **active, "previous": previous, "data_as_of": "2026-12-26T03:00:00Z",
               "count_as_of": "2026-12-26"}
    evaluation = {"statistics": stats, "data_as_of": release["data_as_of"], "count_as_of": "2026-12-26",
                  "all_preserved": True, "previous_data_as_of": "2026-11-01T03:00:00Z",
                  "preservation": {k: 0 for k in (
                      "missing_ids", "changed_first_seen", "changed_job_identity", "lost_or_changed_events",
                      "missing_jd_links", "added_unrefreshed_jobs", "changed_unrefreshed_job_rows",
                      "changed_unrefreshed_text_rows")}}
    return release, evaluation


def test_canonical_proof_is_bound_to_both_generations(mod, inputs):
    release, report = inputs
    data = mod.payload(release, report)
    parsed = json.loads(data)
    assert parsed["snapshot_generation"] == release["generation"]
    assert parsed["previous_generation"] == release["previous"]["generation"]
    assert parsed["statistics"] == report["statistics"] and parsed["version"] == 2
    assert data == mod.payload(release, dict(reversed(list(report.items()))))
    assert data.endswith(b"\n") and b"\r" not in data


@pytest.mark.parametrize("bad", [
    "false", "bool", "generation", "date", "stats", "events", "jobs", "clock", "missing", "identity",
])
def test_a_report_cannot_publish_if_metadata_or_counts_are_inconsistent(mod, inputs, bad):
    release, report = inputs
    if bad == "false":
        report["all_preserved"] = False
    if bad == "bool":
        report["preservation"]["missing_ids"] = False
    if bad == "generation":
        release["previous"]["generation"] = release["generation"]
    if bad == "date":
        report["count_as_of"] = "2027-01-01"
    if bad == "stats":
        release["visible_jobs"] = 1
    if bad == "events":
        report["preservation"]["lost_or_changed_events"] = 4
    if bad == "jobs":
        report["preservation"]["changed_unrefreshed_job_rows"] = 1
    if bad == "clock":
        report["data_as_of"] = "2026-12-21T00:00:00Z"
    if bad == "missing":
        report["preservation"].pop("missing_jd_links")
    if bad == "identity":
        report["preservation"]["changed_job_identity"] = 1
    with pytest.raises(ValueError):
        mod.payload(release, report)


def test_publication_only_transfers_the_report_and_never_overwrites_an_asset():
    flow = (ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8")
    assert "prepare_release_proof.py" in flow and "record-preservation" in flow
    assert "gh release upload data-latest" in flow and "--clobber" not in flow
    upload = flow.split("  record-preservation:\n")[1].split("  publish-pypi:\n")[0]
    assert "contents: write" in upload and "checkout@" not in upload
    assert "cmp " in upload and "gh release download data-latest" in upload
    assert "needs: [build, record-preservation]" in flow
    assert "check_release_consistency.py --dist dist --online" in flow
