"""Rebuild a pinned report from public archives. Writes a small JSON file only."""

import argparse
import gzip
import hashlib
import json
import re
import shutil
import tempfile
from pathlib import Path

import httpx
from check_preservation import FILES, compare
from prune_snapshot_assets import manifest_name

ROOT = Path(__file__).resolve().parents[1]
URL = "https://github.com/lijiaqi-AI-Product-Manager/job_radar/releases/download/data-latest/"
MAX_DATABASE_BYTES = 2 * 1024**3
CHECKS = ("missing_ids", "changed_first_seen", "changed_job_identity", "lost_or_changed_events",
          "missing_jd_links", "changed_unrefreshed_job_rows", "changed_unrefreshed_text_rows",
          "added_unrefreshed_jobs")


def _valid(ref):
    for field, size in (("generation", 20), ("manifest_sha256", 64)):
        value = ref.get(field)
        if not isinstance(value, str) or not re.fullmatch(r"[a-f0-9]+", value) or len(value) != size:
            raise ValueError("Invalid archive reference")


def _download(client, path, digest, limit, *, exact=False):
    check = hashlib.sha256()
    size = 0
    with client.stream("GET", URL + path.name) as response, path.open("xb") as out:
        response.raise_for_status()
        for block in response.iter_bytes(1024**2):
            size += len(block)
            if size > limit:
                raise ValueError("Archive exceeded its byte limit")
            out.write(block)
            check.update(block)
    if (exact and size != limit) or check.hexdigest() != digest:
        raise ValueError("Size or SHA-256 mismatch")


def restore(client, ref, work):
    """Verify the canonical manifest and compressed files before unpacking."""
    _valid(ref)
    generation = ref["generation"]
    digest = ref["manifest_sha256"]
    target = work / generation
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        archive = Path(tmp)
        name = f"manifest-{generation}-{digest[:20]}.json"
        record = archive / name
        _download(client, record, digest, 65536)
        manifest = json.loads(record.read_bytes())
        if manifest_name(manifest) != name:
            raise ValueError("Unpinned manifest")
        unpacked = archive / "databases"
        unpacked.mkdir()
        for filename in FILES.values():
            entry = manifest["files"][filename + ".gz"]
            if entry["size"] > MAX_DATABASE_BYTES:
                raise ValueError("Unexpected database size")
            source = archive / entry["asset"]
            _download(client, source, entry["sha256"], entry["size"], exact=True)
            with gzip.open(source, "rb") as raw, (unpacked / filename).open("xb") as out:
                while block := raw.read(1024**2):
                    if out.tell() + len(block) > MAX_DATABASE_BYTES:
                        raise ValueError("Unpacked database exceeded its byte limit")
                    out.write(block)
        if target.exists():
            raise FileExistsError("Archive staging directory already exists")
        shutil.move(unpacked, target)
    return target


def payload(release, report):
    """Bind a successful comparison to the two pinned generations and the README counts."""
    _valid(release)
    _valid(release["previous"])
    previous = release["previous"]["generation"]
    if previous == release["generation"] or report.get("all_preserved") is not True:
        raise ValueError("Missing independent preservation evidence")
    for key in ("count_as_of", "data_as_of"):
        if report.get(key) != release[key]:
            raise ValueError("Unexpected snapshot time")
    for key in ("total_jobs", "visible_jobs", "calendar_entries", "calendar_manual"):
        if type(report["statistics"].get(key)) is not int or report["statistics"][key] != release[key]:
            raise ValueError("Unexpected statistics")
    if any(type(report["preservation"].get(key)) is not int or report["preservation"][key] != 0
           for key in CHECKS):
        raise ValueError("Incomplete or failed preservation check")
    proof = {**report, "version": 2, "snapshot_generation": release["generation"],
             "previous_generation": previous, "manifest_sha256": release["manifest_sha256"],
             "previous_manifest_sha256": release["previous"]["manifest_sha256"]}
    return (json.dumps(proof, sort_keys=True, indent=2) + "\n").encode("ascii")


def prepare(client, release, directory):
    with tempfile.TemporaryDirectory(prefix="jobradar-archive-") as tmp:
        previous = restore(client, release["previous"], Path(tmp))
        current = restore(client, release, Path(tmp))
        proof = payload(release, compare(previous, current, count_as_of=release["count_as_of"]))
    if hashlib.sha256(proof).hexdigest() != release["preservation_sha256"]:
        raise ValueError("Recomputed report differs from the release review")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"preservation-{release['generation']}.json"
    with path.open("xb") as handle:
        handle.write(proof)
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "docs/release-snapshot.json")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    release = json.loads(args.snapshot.read_text(encoding="utf-8"))
    with httpx.Client(timeout=120, follow_redirects=True) as client:
        print(prepare(client, release, args.output).name)


if __name__ == "__main__":
    main()
