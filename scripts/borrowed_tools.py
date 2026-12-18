#!/usr/bin/env python3
"""Compare or borrow tooling shared with another repository.

Usage:
    python scripts/borrowed-tools.py diff
    python scripts/borrowed-tools.py diff --reverse
    python scripts/borrowed-tools.py diff ../other_repo
    python scripts/borrowed-tools.py borrow
    python scripts/borrowed-tools.py borrow ../other_repo
"""

from __future__ import annotations

import argparse
import difflib
import shutil
import sys
import pdb
from pathlib import Path

DEFAULT_OTHER_REPO = "../yggdrasil_rapidjson"
FILES = ("pixi.toml", "cliff.toml", "pyproject.toml")
WORKFLOW_DIR = Path(".github") / "workflows"
BORROW_DIRS = ("githooks",)
BORROW_FILES = (
    "scripts/update_version.py",
)


def add_other_repo_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "other_repo",
        nargs="?",
        default=DEFAULT_OTHER_REPO,
        help="repository to use (relative to this repository)",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    diff_parser = subparsers.add_parser(
        "diff",
        help="display unified diffs for shared tooling",
    )
    add_other_repo_arg(diff_parser)
    diff_parser.add_argument(
        "--reverse",
        action="store_true",
        help="show changes from this repository to the other one",
    )

    borrow_parser = subparsers.add_parser(
        "borrow",
        help="copy shared tooling from the other repository",
    )
    add_other_repo_arg(borrow_parser)
    return parser


def resolve_other(repo: str, root: Path) -> Path:
    other = Path(repo)
    if not other.is_absolute():
        other = root / other
    return other.resolve()


def read_lines(path: Path) -> list[str]:
    if not path.is_file():
        return []
    text = path.read_text(encoding="utf-8", errors="replace")
    return text.splitlines(keepends=True)


def file_pairs(root: Path, other: Path) -> list[tuple[str, Path, Path]]:
    pairs = []
    for relative in FILES:
        pairs.append((relative, root / relative, other / relative))

    workflow_names = set()
    for base in (root, other):
        directory = base / WORKFLOW_DIR
        if directory.is_dir():
            for pattern in ("*.yml", "*.yaml"):
                workflow_names.update(
                    path.name
                    for path in directory.glob(pattern)
                    if path.is_file()
                )

    for name in sorted(workflow_names):
        relative = WORKFLOW_DIR / name
        pairs.append((str(relative), root / relative, other / relative))
    return pairs


def run_diff(root: Path, other: Path, reverse: bool) -> int:
    pairs = file_pairs(root, other)
    changed = 0
    for label, local_path, other_path in pairs:
        missing_msg = []
        if not local_path.is_file():
            missing_msg.append(
                f"{label} missing from local repository")
        if not other_path.is_file():
            missing_msg.append(
                f"{label} missing from other repository")
        if missing_msg:
            for msg in missing_msg:
                print(msg, file=sys.stderr)
            continue
        local_lines = read_lines(local_path)
        other_lines = read_lines(other_path)
        if reverse:
            fromfile, from_lines = str(local_path), local_lines
            tofile, to_lines = str(other_path), other_lines
        else:
            fromfile, from_lines = str(other_path), other_lines
            tofile, to_lines = str(local_path), local_lines

        diff = list(
            difflib.unified_diff(
                from_lines,
                to_lines,
                fromfile=fromfile,
                tofile=tofile,
            )
        )
        if not diff:
            print(f"same: {label}", file=sys.stderr)
            continue
        changed += 1
        print(f"diff: {label}", file=sys.stderr)
        sys.stdout.writelines(diff)
        if not diff[-1].endswith("\n"):
            print()
        print(f"diff: {label}", file=sys.stderr)
        pdb.set_trace()

    print(
        f"borrowed-tools: {changed} of {len(pairs)} files differ",
        file=sys.stderr,
    )
    return 0


def run_borrow(root: Path, other: Path) -> int:
    directories = []
    for relative in BORROW_DIRS:
        source = other / relative
        if not source.is_dir():
            print(
                f"borrowed-tools: error: missing directory: {source}",
                file=sys.stderr,
            )
            return 1
        directories.append((relative, source, root / relative))

    files = []
    for relative in BORROW_FILES:
        source = other / relative
        if source.is_file():
            files.append((relative, source, root / relative))
    if not files:
        print(
            f"borrowed-tools: error: missing script in {other}: "
            + " or ".join(BORROW_FILES),
            file=sys.stderr,
        )
        return 1

    for relative, source, target in directories:
        shutil.copytree(source, target, dirs_exist_ok=True)
        print(f"copied: {relative}", file=sys.stderr)
    for relative, source, target in files:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        print(f"copied: {relative}", file=sys.stderr)
    return 0


def main() -> int:
    args = build_parser().parse_args()
    root = Path(__file__).resolve().parents[1]
    other = resolve_other(args.other_repo, root)

    if not other.is_dir():
        print(
            f"borrowed-tools: error: not a directory: {other}",
            file=sys.stderr,
        )
        return 1

    if args.command == "borrow":
        return run_borrow(root, other)
    return run_diff(root, other, args.reverse)


if __name__ == "__main__":
    sys.exit(main())
