#!/usr/bin/env python3
"""Line caps for the instruction files, numbers in the edited repo's .claude/caps.json. As a hook,
denies an edit that grows a file past its cap; --check <file>... reports files on disk."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import edited
from pending import deny

HOOK = "caps.py"
CAPS = ".claude/caps.json"


def caps_of(path: str) -> Path | None:
    """The caps of the repo holding the file, so an edit in a sibling repo meets its
    own caps; a repo without the file caps nothing."""
    for folder in Path(os.path.abspath(path)).parents:
        if (folder / CAPS).is_file():
            return folder / CAPS
        if (folder / ".git").exists():
            return None
    return None


def cap_for(path: str) -> int | None:
    caps = caps_of(path)
    if caps is None:
        return None
    # first matching pattern wins
    for cap in json.loads(caps.read_text()).get("caps", []):
        if re.search(cap["pattern"], f"/{path}"):
            return cap["max"]
    return None


def line_count(text: str) -> int:
    return text.count("\n") + (0 if text == "" or text.endswith("\n") else 1)


def check(files: list[str]) -> int:
    status = 0
    for file in files:
        path = Path(file)
        cap = cap_for(file)
        if not path.is_file() or cap is None:
            continue
        lines = line_count(path.read_text())
        if lines > cap:
            print(f"{file}:1: cap: {lines} lines, max {cap} (.claude/caps.json) → split the topic, delete the copy, cut the why")
            status = 1
    return status


def main() -> int:
    if sys.argv[1:2] == ["--check"]:
        return check(sys.argv[2:])
    given = json.load(sys.stdin).get("tool_input", {})
    file_path = given.get("file_path") or ""
    cap = cap_for(file_path) if file_path else None
    if cap is None:
        return 0
    current = edited.before(file_path)
    before, after = line_count(current), line_count(edited.after(current, given))
    # a file already over its cap may still shrink
    if after > cap and after > before:
        reason = (
            f"{file_path} would have {after} lines; its cap is {cap} (.claude/caps.json). Split the topic, "
            "delete a line another home states, or cut the why. Raise the cap last, in the same commit."
        )
        deny(HOOK, "over-cap", reason, file_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
