#!/usr/bin/env python3
"""Denies a git commit whose message breaks the commit shape in CLAUDE.md."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from pending import deny
from shell import PLACEHOLDER, commands_by_folder, git_call, resolved, without_heredocs

HOOK = "commit_msg.py"
TYPES = "feat|fix|refactor|perf|test|docs|chore|ci|build|style|revert"
SUBJECT = re.compile(rf"^({TYPES})(\([^)]+\))?!?: \S")
# git folds these into an earlier commit, so their subject never lands
AUTOSQUASH = re.compile(r"^(?:fixup|squash|amend)! ")
MAX_SUBJECT = 72
MAX_BODY = 8
TRAILER = re.compile(r"^[A-Za-z-]+: ")
# `-m`, `-am`, `-mtext`: letters that take no value, then the flag, then what is attached
SHORT_FLAG = re.compile(r"^-[aepqsvnz]*([mF])(.*)$", re.S)
LONG_FLAG = re.compile(r"^--(message|file)(?:=(.*))?$", re.S)


def message_flags(args: list[str]) -> list[tuple[str, str]]:
    """Each message source of a `git commit`, as (m or F, its value)."""
    found: list[tuple[str, str]] = []
    rest = iter(args)
    for word in rest:
        if word == "--":
            break
        flag = LONG_FLAG.match(word) or SHORT_FLAG.match(word)
        if flag:
            kind = "F" if flag.group(1) in ("F", "file") else "m"
            found.append((kind, flag.group(2) or next(rest, "")))
    return found


def text_of(kind: str, value: str, args: list[str], heredocs: list[str], cwd: str) -> str:
    from_stdin = kind == "F" and value == "-"
    placeholder = PLACEHOLDER.search(" ".join(args) if from_stdin else value)
    if placeholder:
        return heredocs[int(placeholder.group(1))]
    if kind == "m":
        return value
    source = Path(cwd, value)
    return source.read_text() if source.is_file() else ""


def messages(command: str, cwd: str) -> list[tuple[str, str]]:
    """Each commit's folder and message."""
    plain, heredocs = without_heredocs(command)
    found = []
    for directory, words in commands_by_folder(plain, cwd):
        folders, args = git_call(words) if words[0] == "git" else ([], [])
        for folder in folders:
            directory = resolved(directory, folder)
        if args[:1] != ["commit"]:
            continue
        parts = [text_of(kind, value, args, heredocs, directory) for kind, value in message_flags(args[1:])]
        found.append((directory, "\n\n".join(part for part in parts if part)))
    return [(directory, text) for directory, text in found if text]


def problem(text: str) -> str | None:
    lines = text.strip().splitlines()
    subject = lines[0] if lines else ""
    # `$MSG` or `$(cat file)`: the shell fills it in after the hook has run
    if AUTOSQUASH.match(subject) or subject.startswith(("$", "`")):
        return None
    if not SUBJECT.match(subject):
        return f"subject must be '<type>(<scope>): <what>' with type one of {TYPES.replace('|', ', ')}"
    if len(subject) > MAX_SUBJECT:
        return f"subject is {len(subject)} characters, max {MAX_SUBJECT}"
    if subject.endswith("."):
        return "subject ends with a period"
    body = [line for line in lines[1:] if line.strip() and not TRAILER.match(line)]
    if len(body) > MAX_BODY:
        return f"body has {len(body)} lines, max {MAX_BODY}: keep the why the diff cannot show, not the diff restated"
    return None


def main() -> None:
    hook = json.load(sys.stdin)
    command = hook.get("tool_input", {}).get("command", "")
    if "commit" not in command:
        return
    cwd = hook.get("cwd") or "."
    for directory, text in messages(command, cwd):
        error = problem(text)
        if error:
            deny(HOOK, "message-shape", f"{error}.", directory)


if __name__ == "__main__":
    main()
