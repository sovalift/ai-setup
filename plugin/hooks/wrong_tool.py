#!/usr/bin/env python3
"""Blocks a command that runs a tool where it does harm."""

import json
import re
import sys
from pathlib import PurePosixPath

from pending import block
from shell import commands_in, without_heredocs

HOOK = "wrong_tool.py"
RUNNERS = {"npx", "bunx", "yarn", "pnpm", "exec", "dlx"}
INSTRUCTIONS = re.compile(r"(?:^|/)(?:\.claude/|docs/(?:adr|architecture)/|(?:CLAUDE|AGENTS)\.md$)")


def rewrites_instructions(words: list[str]) -> bool:
    while words and (words[0] in RUNNERS or words[0].startswith("-")):
        words = words[1:]
    # `prettier`, `prettier@3` or a path to it
    is_prettier = bool(words) and PurePosixPath(words[0]).name.split("@")[0] == "prettier"
    # a run that only checks changes nothing
    writes = "-w" in words or "--write" in words
    return is_prettier and writes and any(INSTRUCTIONS.search(word) for word in words[1:] if not word.startswith("!"))


def main() -> None:
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    if "prettier" not in command:
        return
    # instruction files are hand-wrapped; prettier's defaults rewrite their examples and tables
    if any(rewrites_instructions(words) for words in commands_in(without_heredocs(command)[0])):
        block(HOOK, "prettier-on-instructions", "never run prettier on instruction files; they are hand-wrapped")


if __name__ == "__main__":
    main()
