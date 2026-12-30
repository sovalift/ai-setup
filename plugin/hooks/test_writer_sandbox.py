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
from pending import block, git, in_repo
from shell import Command, commands_in, git_call, without_heredocs

HOOK = "test_writer_sandbox.py"
AGENT = "test-writer"
# Python source, which signatures prints without bodies
SOURCE = re.compile(r"\.py$")
WORD_IN_TEXT = re.compile(r"[^\s;&|'\"()<>=]+")
NAMES_SOURCE = re.compile(r".+\.py\b")
SUBSTITUTION = re.compile(r"\$\(((?:[^()]|\([^()]*\))*)\)|`([^`]*)`")
REDIRECT = re.compile(r"^\d?>>?\|?(.*)$")
# past this a word is no path
MAX_PATH = 4096
# these name a source file without printing it: the red check swaps and removes files
SILENT_COMMANDS = {"signatures", "signatures.py", "rm", "ls", "wc", "stat", "test", "[", "echo", "printf"}
SILENT_GIT = {"checkout", "restore", "rm", "add", "status", "ls-files"}
# these run a script; `-c` could print one instead
RUNNERS = {"python", "python3", "pytest", "uv", "poetry", "pdm", "hatch", "tox", "nox", "coverage"}
FLAT_SEARCHES = {"grep", "egrep", "fgrep"}
SEARCHES = {*FLAT_SEARCHES, "rg", "ag"}
RECURSIVE = re.compile(r"^(?:-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)$")
FILE_FILTERS = {"--include", "--glob", "-g", "--type", "-t"}
# a search that prints file names or counts, no lines
NAMES_ONLY_SEARCH = re.compile(r"^(?:-[a-zA-Z]*[lcq][a-zA-Z]*|--files(?:-with(?:out)?-match(?:es)?)?|--count|--quiet)$")
# git prints file text with these, unless told to print names or counts only
PRINTING_GIT = {"show", "diff", "log"}
NAMES_ONLY_GIT = {"--stat", "--shortstat", "--numstat", "--name-only", "--name-status", "--no-patch", "-s"}
READ_ONLY_INTERFACES = "the test-writer agent reads Python source only through 'signatures <file>'"
ONLY_TESTS = "the test-writer agent edits only test files; report code that looks wrong instead"


def is_source(path: str) -> bool:
    return bool(SOURCE.search(path)) and not is_test(in_repo(path))


def holds_source(path: str, names: str = "*") -> bool:
    """Whether a file is source, or a folder holds a source file by that name."""
    if os.path.isfile(path) or SOURCE.search(path):
        return is_source(path)
    # one git call for the folder: a repo can hold thousands of files
    listed = git(path, "ls-files", "-co", "--exclude-standard", "--full-name", "*.py").splitlines()
    # fnmatch knows no braces, so `*.{py,rs}` counts by what it names; `!x` leaves the rest
    takes_any = names.startswith("!") or ("{" in names and "py" in names)
    return any(takes_any or fnmatch(name, names) or fnmatch(PurePosixPath(name).name, names) for name in listed if not is_test(name))


def named_paths(words: list[str]) -> list[str]:
    """The words that are files or folders, with `*` expanded as the shell will."""
    found = []
    for word in words:
        if word.startswith("-") or len(word) > MAX_PATH:
            continue
        found += glob.glob(word) if "*" in word else []
        found += [word] if os.path.exists(word) or SOURCE.search(word) else []
    return found


def sources_in(text: str) -> list[str]:
    found = [NAMES_SOURCE.match(word) for word in WORD_IN_TEXT.findall(text)]
    return [match.group() for match in found if match and is_source(match.group())]


def search_prints_source(words: Command) -> bool:
    if any(NAMES_ONLY_SEARCH.match(word) for word in words):
        return False
    filters, plain = [], []
    rest = iter(words[1:])
    for word in rest:
        flag, _, value = word.partition("=")
        if flag in FILE_FILTERS:
            value = value or next(rest, "")
            filters.append(f"*.{value}" if flag in ("--type", "-t") else value)
        elif not word.startswith("-"):
            plain.append(word)
    is_recursive = words[0] not in FLAT_SEARCHES or any(RECURSIVE.match(word) for word in words)
    # the first plain word is the pattern
    paths = named_paths(plain[1:])
    if not is_recursive:
        paths = [path for path in paths if not os.path.isdir(path)]
    elif not paths and not words.reads_pipe:
        paths = ["."]
    return any(holds_source(path, names) for path in paths for names in filters or ["*"])


def git_prints_source(args: list[str]) -> bool:
    if args[0] == "grep":
        # it searches the repo even when its input is a pipe
        return search_prints_source(Command(["git grep", *args[1:]]))
    if args[0] not in PRINTING_GIT:
        return args[0] not in SILENT_GIT and bool(sources_in(" ".join(args)))
    if NAMES_ONLY_GIT & set(args) or (args[0] == "log" and not {"-p", "-u", "--patch"} & set(args)):
        return False
    after_dashes = args[args.index("--") + 1 :] if "--" in args else []
    # `HEAD:tests/test_x.py` names a file at a commit
    at_commit = [word.split(":", 1)[1] for word in args if ":" in word and not word.startswith("-")]
    return any(holds_source(path) for path in after_dashes or at_commit or named_paths(args[1:]) or ["."])


def prints_what_it_is_given(words: list[str]) -> bool:
    program = PurePosixPath(words[0]).name if words else ""
    if program in SEARCHES:
        return not any(NAMES_ONLY_SEARCH.match(word) for word in words)
    return program not in {"", *SILENT_COMMANDS, *RUNNERS}


def lists_source(words: list[str]) -> bool:
    """Whether the files a command lists, for xargs or -exec to read, hold source."""
    if words[:1] != ["find"]:
        return any(holds_source(path) for path in named_paths(words[1:]))
    names = [words[index + 1] for index, word in enumerate(words[:-1]) if word in ("-name", "-iname", "-path")]
    first_test = next((index for index, word in enumerate(words) if word.startswith("-")), len(words))
    return any(holds_source(folder, name) for folder in words[1:first_test] or ["."] for name in names or ["*"])


def prints_source(words: Command, piped_from: list[str]) -> bool:
    program = PurePosixPath(words[0]).name
    if program == "git":
        args = git_call(words)[1]
        return bool(args) and git_prints_source(args)
    if program in SEARCHES:
        return search_prints_source(words)
    if program == "find":
        run = next((index for index, word in enumerate(words) if word.startswith("-exec")), len(words))
        return prints_what_it_is_given(words[run + 1 :]) and lists_source(words)
    if program == "xargs":
        # past its own flags and their values, `-n 1` or `-I {}`
        given = next((index for index, word in enumerate(words) if index and re.match(r"[a-z/]", word)), len(words))
        return prints_what_it_is_given(words[given:]) and lists_source(piped_from)
    if program in SILENT_COMMANDS or (program in RUNNERS and "-c" not in words):
        return False
    # a script run by its own path is no read; `$(<file)` has no program at all
    read = words if words[0].startswith("<") else words[1:]
    return bool(sources_in(" ".join(read))) or any(is_source(path) for path in named_paths(read))


def writes_source(words: list[str]) -> bool:
    for index, word in enumerate(words):
        redirect = REDIRECT.match(word)
        if redirect and is_source(redirect.group(1) or " ".join(words[index + 1 : index + 2])):
            return True
    return False


def check_bash_text(plain: str, heredocs: list[str]) -> None:
    piped_from: list[str] = []
    for words in commands_in(plain):
        if writes_source(words):
            block(HOOK, "test-writer-outside-tests", ONLY_TESTS)
        runs_text = PurePosixPath(words[0]).name in RUNNERS and any(sources_in(body) for body in heredocs)
        if runs_text or prints_source(words, piped_from):
            block(HOOK, "test-writer-reads-source", READ_ONLY_INTERFACES)
        for word in words:
            for inner in SUBSTITUTION.findall(word):
                check_bash_text("".join(inner), [])
        piped_from = words


def check_bash(given: dict) -> None:
    check_bash_text(*without_heredocs(given.get("command", "")))


def check_edit(given: dict) -> None:
    path = given.get("file_path") or ""
    if not is_test(in_repo(path)):
        # its tests are the spec; code it touched would be shaped to them
        block(HOOK, "test-writer-outside-tests", ONLY_TESTS, str(PurePosixPath(path).parent))


def check_read(given: dict) -> None:
    path = given.get("file_path") or ""
    if is_source(path):
        block(HOOK, "test-writer-reads-source", READ_ONLY_INTERFACES, str(PurePosixPath(path).parent))


def check_grep(given: dict) -> None:
    is_other_language = given.get("type") not in (None, "py")
    if given.get("output_mode") == "content" and not is_other_language and holds_source(given.get("path") or ".", given.get("glob") or "*"):
        block(HOOK, "test-writer-reads-source", f"{READ_ONLY_INTERFACES}; grep source for file names only (files_with_matches)")


CHECKS = {"Edit": check_edit, "Write": check_edit, "MultiEdit": check_edit, "Read": check_read, "Grep": check_grep, "Bash": check_bash}


def main() -> None:
    hook = json.load(sys.stdin)
    check = CHECKS.get(hook.get("tool_name", ""))
    # a plugin agent is named <plugin>:test-writer
    if (hook.get("agent_type") or "").split(":")[-1] == AGENT and check:
        check(hook.get("tool_input", {}))


if __name__ == "__main__":
    main()
