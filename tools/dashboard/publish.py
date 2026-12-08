"""Publish the learning dashboard to Cloudflare Pages (behind Cloudflare Access).

Usage: uv run python tools/dashboard/publish.py [--root ~/edu] [--site DIR] [--project plms-dashboard]
                                                [--today YYYY-MM-DD] [--dry-run]

Builds a site folder with `index.html` plus every file the page links to (lecture and exercise
PDFs, solution photos), keeping their paths relative to the root, then runs
`npx wrangler pages deploy` on it. With --dry-run it only builds the folder.

The site folder is wiped and rebuilt on every run, so it must be either missing, empty, or a
folder this script made before (it holds a `.plms-dashboard-site` marker). The root is only read.

Exit codes: 0 ok, 1 cannot build the site folder, 2 root missing, 3 deploy failed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import shutil
import subprocess
import sys
from pathlib import Path

import model
import render

MARKER = ".plms-dashboard-site"
MAX_FILE_BYTES = 25 * 1024 * 1024  # Cloudflare Pages limit per file
HEADERS = """\
/*
  X-Robots-Tag: noindex, nofollow
  Referrer-Policy: no-referrer
  Cache-Control: private, no-cache
"""


def linked_files(topics: list[model.Topic]) -> list[tuple[model.Topic, str]]:
    """Every (topic, relative path) the page may link to; existence is checked later."""
    found = []
    for topic in topics:
        if topic.error:
            continue
        for rel in (topic.lecture, topic.exercises):
            if rel:
                found.append((topic, rel))
        for task in topic.tasks:
            for attempt in task.attempts:
                if attempt.photo:
                    found.append((topic, attempt.photo))
    return found


def prepare_site_dir(site: Path) -> None:
    """Empty `site` for a rebuild, refusing to touch a folder this script did not create."""
    if site.exists():
        if not site.is_dir():
            raise OSError(f"{site} exists and is not a folder")
        if any(site.iterdir()) and not (site / MARKER).is_file():
            raise OSError(f"{site} is not empty and was not made by publish.py; choose another --site")
        shutil.rmtree(site)
    site.mkdir(parents=True)
    (site / MARKER).write_text("Built by tools/dashboard/publish.py; wiped on every run.\n", encoding="utf-8")


def build_site(root: Path, site: Path, today: dt.date) -> tuple[list[model.Topic], list[str], list[str]]:
    """Write the site folder. Returns (topics, copied paths, warnings)."""
    root = root.resolve()
    topics = model.load_root(root, today)
    prepare_site_dir(site)
    # Links are computed as if the page sat in the root, so they match the copied file layout.
    page = render.render_page(topics, today, root / "index.html")
    (site / "index.html").write_text(page, encoding="utf-8")
    (site / "_headers").write_text(HEADERS, encoding="utf-8")

    copied: list[str] = []
    warnings: list[str] = []
    seen: set[Path] = set()
    for topic, rel in linked_files(topics):
        source = (topic.path / rel).resolve()
        if source in seen or not source.is_file():
            continue  # missing files are already shown as "brak pliku" on the page
        seen.add(source)
        try:
            target_rel = source.relative_to(root)
        except ValueError:
            warnings.append(f"{topic.subject}/{topic.folder}: {rel} is outside the root, not published")
            continue
        if any(part.startswith(".") for part in target_rel.parts):
            warnings.append(f"{target_rel}: hidden path, not published")
            continue
        size = source.stat().st_size
        if size > MAX_FILE_BYTES:
            warnings.append(f"{target_rel}: {size / 2**20:.1f} MiB is over the 25 MiB Pages limit, not published")
            continue
        target = site / target_rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        copied.append(target_rel.as_posix())
    for topic in topics:
        if topic.error:
            warnings.append(f"{topic.path / 'postep.yaml'}: {topic.error}")
    return topics, copied, warnings


def deploy_command(site: Path, project: str) -> list[str]:
    return [
        "npx", "--yes", "wrangler@4", "pages", "deploy", str(site),
        "--project-name", project, "--branch", "main", "--commit-dirty=true",
    ]  # fmt: skip


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path("~/edu"), help="folder with <subject>/<topic>/postep.yaml (default ~/edu)")
    parser.add_argument("--site", type=Path, default=Path("~/.cache/plms-dashboard/site"), help="build folder (default ~/.cache/plms-dashboard/site)")
    parser.add_argument("--project", default="plms-dashboard", help="Cloudflare Pages project name (default plms-dashboard)")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, metavar="YYYY-MM-DD", help="override today's date")
    parser.add_argument("--dry-run", action="store_true", help="build the site folder but do not deploy")
    args = parser.parse_args(argv)
    args.root = args.root.expanduser()
    args.site = args.site.expanduser()
    return args


def main(argv: list[str] | None = None, run=subprocess.run) -> int:
    args = parse_args(argv)
    today = args.today or dt.date.today()
    if not args.root.is_dir():
        print(f"error: root folder {args.root} does not exist", file=sys.stderr)
        return 2
    try:
        topics, copied, warnings = build_site(args.root, args.site, today)
    except OSError as exc:
        print(f"error: cannot build {args.site}: {exc}", file=sys.stderr)
        return 1
    for warning in warnings:
        print(f"warning: {warning}", file=sys.stderr)
    tasks = sum(len(t.tasks) for t in topics)
    print(f"{args.site}: {len(topics)} topics, {tasks} tasks, {len(copied)} linked files")
    if args.dry_run:
        return 0
    command = deploy_command(args.site, args.project)
    print("$ " + " ".join(command))
    try:
        result = run(command, check=False)
    except FileNotFoundError:
        print("error: npx not found; install Node.js (brew install node)", file=sys.stderr)
        return 3
    if result.returncode != 0:
        print(f"error: wrangler exited with {result.returncode}", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
