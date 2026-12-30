#!/usr/bin/env python3
"""Keeps the test-writer agent to its tests: it edits only test files and reads
Python source only as signatures, so its tests never copy a body."""

import glob
import json
import os
import re
import sys
from fnmatch import fnmatch
from pathlib import PurePosixPath

from layout import is_test
from pending import block, folder_of, git
from shell import commands_in, git_call, without_heredocs

HOOK = "test_writer_sandbox.py"
AGENT = "test-writer"
# Python source, which signatures prints without bodies
SOURCE = re.compile(r"\.py$")
WORD_IN_TEXT = re.compile(r"[^\s;&|'\"()<>=]+")
NAMES_SOURCE = re.compile(r".+\.py\b")
# these name a source file without printing it: the red check swaps and removes files
SILENT_COMMANDS = {"signatures", "signatures.py", "rm", "ls", "wc", "stat", "test", "[", "echo", "printf"}
# past this a word is no path
MAX_PATH = 4096
SILENT_GIT = {"checkout", "restore", "rm", "add", "status", "ls-files"}
# these run a script; `-c` could print one instead
RUNNERS = {"python", "python3", "pytest", "uv", "poetry", "pdm", "hatch", "tox", "nox", "coverage"}
SEARCHES = {"grep", "egrep", "fgrep", "rg", "ag"}
# git prints file text with these, unless told to print names or counts only
PRINTING_GIT = {"show", "diff", "log"}
NAMES_ONLY_GIT = {"--stat", "--shortstat", "--numstat", "--name-only", "--name-status", "--no-patch", "-s"}
# a search that prints file names or counts, no lines
NAMES_ONLY_SEARCH = re.compile(r"^(?:-[a-zA-Z]*[lLcq][a-zA-Z]*|--files(?:-with(?:out)?-match(?:es)?)?|--count|--quiet)$")
READ_ONLY_INTERFACES = "the test-writer agent reads Python source only through 'signatures <file>'"


def in_repo(path: str) -> str:
    """The path from the repo's root: a folder above the repo named `test` makes no file a test."""
    if not os.path.isabs(path):
        return path
    root = git(folder_of(path), "rev-parse", "--show-toplevel")
    inside = os.path.relpath(os.path.realpath(path), os.path.realpath(root)) if root else path
    return path if inside.startswith("..") else inside


def is_source(path: str) -> bool:
    return bool(SOURCE.search(path)) and not is_test(in_repo(path))


def sources_named(text: str) -> list[str]:
    found = [NAMES_SOURCE.match(word) for word in WORD_IN_TEXT.findall(text)]
    return [match.group() for match in found if match and is_source(match.group())]


def check_edit(given: dict) -> None:
    path = given.get("file_path") or ""
    if not is_test(in_repo(path)):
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
    if is_test(in_repo(path) + "/") or given.get("type") not in (None, "py"):
        return False
    names = given.get("glob") or "*"
    listed = git(path, "ls-files", "-co", "--exclude-standard", "*.py").splitlines()
    sources = [name for name in listed if is_source(f"{path}/{name}")]
    # fnmatch knows no braces, so `*.{py,rs}` counts by what it names
    return any("{" in names and "py" in names or fnmatch(name, names) or fnmatch(PurePosixPath(name).name, names) for name in sources)


def check_grep(given: dict) -> None:
    if given.get("output_mode") == "content" and can_show_source(given):
        block(HOOK, "test-writer-reads-source", f"{READ_ONLY_INTERFACES}; grep source for file names only (files_with_matches)")


def search_shows_source(words: list[str]) -> bool:
    """A grep over folders, whose words name no source file."""
    if any(NAMES_ONLY_SEARCH.match(word) for word in words):
        return False
    is_recursive = words[0] not in ("grep", "egrep", "fgrep") or any(re.match(r"-[a-zA-Z]*[rR]|--recursive", word) for word in words[1:])
    globs = [word.split("=", 1)[1] for word in words if word.startswith(("--include=", "--glob="))]
    # the first plain word is the pattern
    folders = [word for word in words[1:] if not word.startswith("-")][1:]
    folders = [folder for folder in folders if os.path.exists(folder)] or ["."]
    return is_recursive and any(can_show_source({"path": folder, "glob": name}) for folder in folders for name in globs or ["*"])


def git_shows_source(args: list[str]) -> bool:
    subcommand = args[0]
    if subcommand == "grep":
        return search_shows_source(["git grep", *args[1:]])
    prints_text = subcommand != "log" or any(word in ("-p", "-u", "--patch") for word in args)
    if subcommand not in PRINTING_GIT or not prints_text or NAMES_ONLY_GIT & set(args):
        return False
    # `HEAD:tests/test_x.py`, or paths after `--`
    named = [word.split(":", 1)[1] for word in args if ":" in word] + (args[args.index("--") + 1 :] if "--" in args else [])
    return any(can_show_source({"path": path}) for path in named or ["."])


def prints_source(words: list[str]) -> bool:
    program = PurePosixPath(words[0]).name
    if program == "git":
        args = git_call(words)[1]
        if not args or args[0] in SILENT_GIT:
            return False
        return bool(sources_named(" ".join(words[1:]))) or git_shows_source(args)
    if program in SEARCHES:
        words = [program, *words[1:]]
        is_names_only = any(NAMES_ONLY_SEARCH.match(word) for word in words)
        return not is_names_only and (bool(sources_named(" ".join(words[1:]))) or search_shows_source(words))
    if program in SILENT_COMMANDS or (program in RUNNERS and "-c" not in words):
        return False
    if program == "find" and not any(word.startswith("-exec") for word in words):
        return False
    # a script run by its own path is no read
    matched = [path for word in words[1:] if "*" in word and len(word) < MAX_PATH for path in glob.glob(word)]
    return bool(sources_named(" ".join(words[1:]))) or any(is_source(path) for path in matched)


def check_bash(given: dict) -> None:
    plain, heredocs = without_heredocs(given.get("command", ""))
    for words in commands_in(plain):
        runs_text = PurePosixPath(words[0]).name in RUNNERS and any(sources_named(body) for body in heredocs)
        if runs_text or prints_source(words):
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
