"""Generate the static learning dashboard from every `<root>/<subject>/<topic>/postep.yaml`.

Usage: uv run python tools/dashboard/build.py [--root ~/edu] [--out ~/edu/dashboard.html] [--today YYYY-MM-DD]

Only reads the root; the one file written is --out. Broken topics are shown as error cards and
reported on stderr; the exit code is non-zero only when the output cannot be written (1) or the
root does not exist (2).
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import sys
import tempfile
from pathlib import Path

import model
import render


def build(root: Path, out: Path, today: dt.date) -> list[model.Topic]:
    """Write the dashboard to `out` (atomically) and return the loaded topics."""
    topics = model.load_root(root, today)
    page = render.render_page(topics, today, out)
    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=out.parent, prefix=f".{out.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(page)
        os.replace(tmp_name, out)
    except BaseException:
        Path(tmp_name).unlink(missing_ok=True)
        raise
    return topics


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path("~/edu"), help="folder with <subject>/<topic>/postep.yaml (default ~/edu)")
    parser.add_argument("--out", type=Path, default=None, help="output file (default <root>/dashboard.html)")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=None, metavar="YYYY-MM-DD", help="override today's date")
    args = parser.parse_args(argv)
    args.root = args.root.expanduser()
    args.out = (args.out if args.out is not None else args.root / "dashboard.html").expanduser()
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    today = args.today or dt.date.today()
    if not args.root.is_dir():
        print(f"error: root folder {args.root} does not exist", file=sys.stderr)
        return 2
    try:
        topics = build(args.root, args.out, today)
    except OSError as exc:
        print(f"error: cannot write {args.out}: {exc}", file=sys.stderr)
        return 1
    for topic in topics:
        if topic.error:
            print(f"warning: {topic.path / 'postep.yaml'}: {topic.error}", file=sys.stderr)
    tasks = sum(len(t.tasks) for t in topics)
    print(f"{args.out}: {len(topics)} topics, {tasks} tasks")
    return 0


if __name__ == "__main__":
    sys.exit(main())
