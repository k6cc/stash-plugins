#!/usr/bin/env python3
"""Maintain plugins/rc/index.yml — the opt-in rc plugin source.

Why a separate file: plugins/main/index.yml is the source everyone shares, so a
rc entry written there replaces the stable entry of the same id and every Stash
user sees "update available" for an unfinished build. rc publishes go here
instead; stable publishes drop their id from here.

The id is never suffixed (-rc) because Stash matches an installed plugin by the
name inside its own yml — a renamed id would show up as a second, unrelated
plugin.

Usage:
    # rc 发布：写入或就地更新一条
    rc_index.py set plugins/rc/index.yml --id stashDiscover --version 2.10.0-rc3 \
        --date "2026-12-12 12:30:00" --path https://…/stashDiscover-v2.10.0-rc3.zip \
        --sha256 <64hex> [--description "…"]

    # 正式版发布：把该 id 从 rc 源移走（rc 已收敛进 main）
    rc_index.py drop plugins/rc/index.yml --id stashDiscover
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

PLACEHOLDER = "[]\n"


def looks_like_entry(line: str) -> bool:
    return line.startswith("- ")


def split_preamble(raw: str) -> tuple[str, list[dict]]:
    """Return (header comments, entries) so hand-written notes survive edits."""
    lines = raw.splitlines(True)
    preamble: list[str] = []
    for index, line in enumerate(lines):
        if looks_like_entry(line):
            body = yaml.safe_load("".join(lines[index:])) or []
            if not isinstance(body, list):
                raise SystemExit(f"expected a YAML list of entries, got {type(body).__name__}")
            return "".join(preamble), body
        preamble.append(line)
    return "".join(preamble), []


def dump(preamble: str, entries: list[dict], target: Path) -> None:
    text = preamble
    if not text.endswith("\n") and text:
        text += "\n"
    if entries:
        text += yaml.safe_dump(
            entries,
            allow_unicode=True,
            sort_keys=False,
            default_flow_style=False,
            width=100000,
        )
    else:
        text += PLACEHOLDER
    target.write_text(text, encoding="utf-8")


def cmd_set(args: argparse.Namespace) -> int:
    target = Path(args.file)
    preamble, entries = split_preamble(target.read_text(encoding="utf-8") if target.exists() else "")
    entry = next((item for item in entries if str(item.get("id")) == args.id), None)
    if entry is None:
        entry = {"id": args.id, "name": args.id, "metadata": {}}
        entries.append(entry)
    entry["name"] = args.id
    metadata = entry.setdefault("metadata", {})
    if args.description:
        metadata["description"] = args.description
    entry["version"] = args.version
    entry["date"] = args.date
    entry["path"] = args.path
    entry["sha256"] = args.sha256
    target.parent.mkdir(parents=True, exist_ok=True)
    dump(preamble, entries, target)
    print(f"set {args.id} {args.version} in {target}")
    return 0


def cmd_drop(args: argparse.Namespace) -> int:
    target = Path(args.file)
    if not target.exists():
        print(f"{target} does not exist — nothing to drop")
        return 0
    preamble, entries = split_preamble(target.read_text(encoding="utf-8"))
    kept = [item for item in entries if str(item.get("id")) != args.id]
    if len(kept) == len(entries):
        print(f"{args.id} not in {target} — nothing to drop")
        return 0
    dump(preamble, kept, target)
    print(f"dropped {args.id} from {target} ({len(kept)} rc entries left)")
    return 0


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="maintain plugins/rc/index.yml")
    sub = parser.add_subparsers(dest="command", required=True)

    setter = sub.add_parser("set", help="insert or update one rc entry")
    setter.add_argument("file")
    setter.add_argument("--id", required=True)
    setter.add_argument("--version", required=True)
    setter.add_argument("--date", required=True)
    setter.add_argument("--path", required=True)
    setter.add_argument("--sha256", required=True)
    setter.add_argument("--description", default="")
    setter.set_defaults(func=cmd_set)

    dropper = sub.add_parser("drop", help="remove one id from the rc source")
    dropper.add_argument("file")
    dropper.add_argument("--id", required=True)
    dropper.set_defaults(func=cmd_drop)

    args = parser.parse_args(argv[1:])
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
