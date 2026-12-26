"""导出可独立导入的求职查询技能包，不包含数据或本地配置。"""

import argparse
import re
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import yaml

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "skill/jobradar"

FILES = (
    "SKILL.md",
    "references/calendar.md",
    "references/candidate-workflow.md",
    "references/evidence.md",
    "references/examples.md",
    "references/fields.md",
    "references/setup.md",
)


def _validate_entry(text: str) -> None:
    header = re.match(r"^---\n(.+?)\n---\n", text, re.S)
    if header:
        try:
            parsed = yaml.compose(header[1], Loader=yaml.SafeLoader)
            if isinstance(parsed, yaml.MappingNode) and len(parsed.value) == 2:
                fields = yaml.safe_load(header[1])
                description = fields.get("description")
                if (fields.get("name") == "jobradar" and isinstance(description, str)
                        and 0 < len(description.strip()) <= 1024 and not re.search(r"[<>]", description)):
                    return
        except yaml.YAMLError as exc:
            raise ValueError("技能元数据不是有效的 YAML") from exc
    raise ValueError("技能入口需要唯一的 name: jobradar 和简短 description")


def collect_files() -> dict[str, bytes]:
    """Read the allowlist once, verify the links against the exact bytes to ship."""
    files = {}
    links = set()
    for name in FILES:
        path = SKILL / name
        if (not path.is_file() or SKILL.is_symlink() or path.is_symlink() or path.parent.is_symlink()
                or path.resolve() != SKILL.resolve() / name):
            raise ValueError(f"技能文件缺失或重定向：{name}")
        text = path.read_text(encoding="utf-8")
        if not text.strip() or "\0" in text:
            raise ValueError(f"技能文件为空或包含无效字符：{name}")
        files[name] = text.encode("utf-8")
        if name == "SKILL.md":
            _validate_entry(text)
        for link in re.findall(r"\[[^\]]*\]\(([^)]+)\)", text):
            if link.startswith(("https://", "http://", "#")):
                continue
            raw = link.split("#", 1)[0]
            target = (PurePosixPath(name).parent / raw).as_posix()
            if raw != PurePosixPath(raw).as_posix() or target not in FILES:
                raise ValueError(f"技能包引用不可独立读取：{name} -> {link}")
            if name == "SKILL.md":
                links.add(target)
    missing = set(FILES) - links - {"SKILL.md"}
    if missing:
        raise ValueError(f"技能入口未引用：{sorted(missing)}")
    return files


def package(destination: Path) -> None:
    files = collect_files()
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "skill.zip"
        with zipfile.ZipFile(staged, "w") as archive:
            for name, data in sorted(files.items()):
                info = zipfile.ZipInfo(name, (2026, 11, 3, 0, 0, 0))
                info.create_system = 3
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
                archive.writestr(info, data)
        with zipfile.ZipFile(staged) as archive:
            if archive.namelist() != sorted(files) or any(archive.read(k) != v for k, v in files.items()):
                raise ValueError("技能包写入校验失败")
        staged.replace(destination)
    print(f"{destination}: {len(files)} files, {destination.stat().st_size} bytes")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    package(parser.parse_args().output)


if __name__ == "__main__":
    main()
