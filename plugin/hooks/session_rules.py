#!/usr/bin/env python3
"""Loads the plugin's rules files into every session: a plugin cannot ship
always-loaded rules, so SessionStart hands them over as context."""

import json
from pathlib import Path

RULES = Path(__file__).resolve().parent.parent / "rules"


def main() -> None:
    text = "\n\n".join(path.read_text() for path in sorted(RULES.glob("*.md")))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}}))


if __name__ == "__main__":
    main()
