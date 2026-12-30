#!/usr/bin/env python3
"""Blocks a command that runs a tool where it does harm."""

import json
import re
import sys

from pending import block

HOOK = "wrong_tool.py"
# instruction files are hand-wrapped; prettier's defaults rewrite their examples and tables
# only a run that writes; prettier in command position, through any runner or path; named in a heredoc's text it is no command
PRETTIER_ON_INSTRUCTIONS = re.compile(
    r"(?:^|[;&|(])\s*(?:(?:npx|bunx|yarn|pnpm(?:\s+exec)?)\s+)?(?:\S*/)?prettier(?:@\S*)?\s(?=[^;&|\n]*\s?(?:-w|--write)\b)"
    r"[^;&|\n]*(?:\.claude/|docs/(?:adr|architecture)/)",
    re.M,
)


def main() -> None:
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    if PRETTIER_ON_INSTRUCTIONS.search(command):
        block(HOOK, "prettier-on-instructions", "never run prettier on instruction files; they are hand-wrapped")


if __name__ == "__main__":
    main()
