#!/usr/bin/env python3
"""Keeps the test-writer agent to its tests: it edits only test files and reads
Python source only as signatures, so its tests never copy a body."""

import json
import os
import re
import sys
from fnmatch import fnmatch
from pathlib import PurePosixPath

from layout import is_test
from pending import block, git
from shell import commands_in, git_call, without_heredocs

HOOK = "test_writer_sandbox.py"
AGENT = "test-writer"
# Python source, which signatures prints without bodies
SOURCE = re.compile(r"\.py$")
SOURCE_IN_TEXT = re.compile(r"[^\s;&|'\"()<>=]+\.py\b")
# these name a source file without printing it: the red check swaps and removes files
SILENT_COMMANDS = {"signatures", "signatures.py", "rm", "ls"}
SILENT_GIT = {"checkout", "restore", "rm", "add", "status", "ls-files"}
# these run a script; `-c` could print one instead
RUNNERS = {"python", "python3", "pytest", "uv", "poetry", "pdm", "hatch", "tox", "nox", "coverage"}
READ_ONLY_INTERFACES = "the test-writer agent reads Python source only through 'signatures <file>'"


def is_source(path: str) -> bool:
    return bool(SOURCE.search(path)) and not is_test(path)


def check_edit(given: dict) -> None:
    path = given.get("file_path") or ""
    if not is_test(path):
        # its tests are the spec; code it touched would be shaped to them
        message = "the test-writer agent edits only test files; report code that looks wrong instead"
        block(HOOK, "test-writer-outside-tests", message, str(PurePosixPath(path).parent))


def check_read(given: dict) -> None:
    path = given.get("file_path") or ""
    if is_source(path):
        block(HOOK, "test-writer-reads-source", READ_ONLY_INTERFACES, str(PurePosixPath(path).parent))


def can_show_source(given: dict) -> bool:
    path = given.get("path") or "."
    if os.path.isfile(path) or is_source(path):
        return is_source(path)
    if is_test(path + "/") or given.get("type") not in (None, "py"):
        return False
    names = given.get("glob") or "*"
    listed = git(path, "ls-files", "-co", "--exclude-standard", "*.py").splitlines()
    sources = [name for name in listed if is_source(f"{path}/{name}")]
    # fnmatch knows no braces, so `*.{py,rs}` counts by what it names
    return any("{" in names and "py" in names or fnmatch(name, names) or fnmatch(PurePosixPath(name).name, names) for name in sources)


def check_grep(given: dict) -> None:
    if given.get("output_mode") == "content" and can_show_source(given):
        block(HOOK, "test-writer-reads-source", f"{READ_ONLY_INTERFACES}; grep source for file names only (files_with_matches)")


def is_silent(words: list[str]) -> bool:
    program = PurePosixPath(words[0]).name
    if program == "git":
        return bool(SILENT_GIT & set(git_call(words)[1][:1]))
    return program in SILENT_COMMANDS or (program in RUNNERS and "-c" not in words)


def check_bash(given: dict) -> None:
    plain, heredocs = without_heredocs(given.get("command", ""))
    for words in commands_in(plain):
        # a script run by its own path is no read
        named = SOURCE_IN_TEXT.findall(" ".join(words[1:]))
        if any(is_source(path) for path in named) and not is_silent(words):
            block(HOOK, "test-writer-reads-source", READ_ONLY_INTERFACES)
        if PurePosixPath(words[0]).name in RUNNERS and any(is_source(path) for body in heredocs for path in SOURCE_IN_TEXT.findall(body)):
            block(HOOK, "test-writer-reads-source", READ_ONLY_INTERFACES)


CHECKS = {"Edit": check_edit, "Write": check_edit, "MultiEdit": check_edit, "Read": check_read, "Grep": check_grep, "Bash": check_bash}


def main() -> None:
    hook = json.load(sys.stdin)
    check = CHECKS.get(hook.get("tool_name", ""))
    # a plugin agent is named <plugin>:test-writer
    if (hook.get("agent_type") or "").split(":")[-1] == AGENT and check:
        check(hook.get("tool_input", {}))


if __name__ == "__main__":
    main()
