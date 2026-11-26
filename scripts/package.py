#!/usr/bin/env python3
"""Create two local ZIPs from an explicit public-file allowlist; never upload.

Default: package existing docs after completeness/support-copy checks, requiring
only Python. --build first rebuilds with build.py (also needs Node and Pandoc).
ZIPs contain current working files, not Git history, remotes or tags.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
# Exact paths keep credentials, screenshots, private logs, caches and archives
# out of both ZIPs even if someone adds them within an otherwise public folder.
SITE_FILES = (
    "index.html", ".nojekyll", "article.md", "search-log.md",
    "assets/site.css", "assets/site.js", "assets/probability.js",
    "data/results.json", "data/sources.json",
    "source/calculate.py", "source/verify_reference.py",
)
PROJECT_FILES = (
    "README.md", "LOCAL_USAGE.md", ".gitignore", ".gitattributes",
    ".github/workflows/pages.yml",
    "research/article.md", "research/search-log.md", "research/sources.json",
    "scripts/build.py", "scripts/serve.py", "scripts/package.py",
    "scripts/calculate.py", "scripts/verify_reference.py", "scripts/page-template.html",
    "tests/test_build.py", "tests/test_reference.py", "tests/probability.test.cjs",
) + tuple("docs/" + name for name in SITE_FILES)
SUPPORT_COPIES = (
    ("research/article.md", "docs/article.md"),
    ("research/search-log.md", "docs/search-log.md"),
    ("research/sources.json", "docs/data/sources.json"),
    ("scripts/calculate.py", "docs/source/calculate.py"),
    ("scripts/verify_reference.py", "docs/source/verify_reference.py"),
)


def public_file(relative: str) -> Path:
    path = ROOT / relative
    if not path.is_file():
        raise ValueError(f"缺少交付文件：{relative}；请先完成文件或运行 python scripts/build.py。")
    if any(part.is_symlink() for part in (path, *path.parents) if ROOT in part.parents):
        raise ValueError(f"不打包符号链接：{relative}")
    if not path.resolve().is_relative_to(ROOT.resolve()):
        raise ValueError(f"文件位于项目之外：{relative}")
    return path


def write_zip(destination: Path, entries: list[tuple[Path, str]]) -> None:
    # A temporary neighbor preserves an existing ZIP on a failed write.
    temporary = destination.with_suffix(".zip.tmp")
    try:
        with ZipFile(temporary, "w", compression=ZIP_DEFLATED) as archive:
            for source, name in entries:
                archive.write(source, arcname=name)
        temporary.replace(destination)
    finally:
        if temporary.exists():
            temporary.unlink()
    print(f"本地生成：{destination}（{len(entries)} 个文件）")
    for _, name in entries:
        print(f"  {name}")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="在 dist 生成网站 ZIP 和完整项目 ZIP；不会上传。")
    parser.add_argument("--build", action="store_true", help="先运行 build.py；默认使用现成网页，不需要 Node/Pandoc")
    args = parser.parse_args(argv)
    try:
        if args.build:
            subprocess.run([sys.executable, str(ROOT / "scripts" / "build.py")], cwd=ROOT, check=True)
        site = [(public_file("docs/" + name), name) for name in SITE_FILES]
        project = [(public_file(name), name) for name in PROJECT_FILES]
        for source, destination in SUPPORT_COPIES:
            if public_file(source).read_bytes() != public_file(destination).read_bytes():
                raise ValueError(f"支持文件已过期：{destination}；请先运行 python scripts/build.py。")
        print("使用现成 docs；已检查允许清单及支持文件同步，未运行数学复现或 Pandoc 字节核验。")
        dist = ROOT / "dist"
        if dist.is_symlink() or not dist.resolve().is_relative_to(ROOT.resolve()):
            raise ValueError("dist 必须是项目内的普通目录，不能是符号链接。")
        dist.mkdir(exist_ok=True)
        for filename, entries in (("sanguosha-site.zip", site), ("sanguosha-project.zip", project)):
            destination = dist / filename
            if destination.is_symlink() or destination.with_suffix(".zip.tmp").is_symlink():
                raise ValueError(f"不写入符号链接：{destination}")
            write_zip(destination, entries)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"本地打包停止：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
