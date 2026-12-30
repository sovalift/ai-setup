"""Finds a sentence of ten words or more that two harness files both state:
a rule has one home. lint_harness.py runs it."""

import re
import subprocess
from collections import defaultdict
from pathlib import Path

# Shorter runs repeat by chance; ten words in the same order do not.
MIN_WORDS = 10
LIST_MARKER = re.compile(r"^(?:[-*>]|\d+\.)\s+")
SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def harness_markdown(untracked: bool = False) -> list[str]:
    """The harness .md files git tracks; with untracked, new ones too."""
    listed = Path(".claude/harness-files")
    if not listed.is_file():
        return []
    lines = listed.read_text().splitlines()
    pathspecs = [line for line in lines if line.strip() and not line.startswith("#")]
    # git lists every file when given no pathspec
    if not pathspecs:
        return []
    tracked = subprocess.run(
        ["git", "ls-files", "-z", "-c", *(["-o", "--exclude-standard"] if untracked else []), "--", *pathspecs],
        capture_output=True, text=True, check=True,
    ).stdout.split("\0")  # fmt: skip
    # a file moved or deleted but not staged is still listed; a symlink is its target's text again
    return [path for path in tracked if path.endswith(".md") and Path(path).is_file() and not Path(path).is_symlink()]


def paragraphs(path: str) -> list[tuple[int, str]]:
    """Prose joined across wrapped lines; code blocks and tables left out."""
    found: list[tuple[int, str]] = []
    start, words, in_code = 0, [], False
    for number, raw in enumerate(Path(path).read_text().splitlines(), 1):
        line = raw.strip()
        ends = not line or line.startswith(("#", "|", "```", "---"))
        starts = bool(LIST_MARKER.match(line))
        if words and (ends or starts):
            found.append((start, " ".join(words)))
            words = []
        if line.startswith("```"):
            in_code = not in_code
        if in_code or ends:
            continue
        if not words:
            start = number
        words.append(LIST_MARKER.sub("", line))
    if words:
        found.append((start, " ".join(words)))
    return found


def sentences(path: str) -> list[tuple[int, str]]:
    return [
        (line, sentence.rstrip(".!?"))
        for line, paragraph in paragraphs(path)
        for sentence in SENTENCE_END.split(paragraph)
        if len(sentence.split()) >= MIN_WORDS
    ]


def is_superseded(path: str) -> bool:
    # A superseded ADR is frozen history; its successor restates the points that stand.
    return "/adr/" in path and "\nSuperseded by [ADR-" in Path(path).read_text()


def report(files: list[str]) -> int:
    checked = set(files)
    homes: dict[str, list[tuple[str, int]]] = defaultdict(list)
    for path in harness_markdown():
        if is_superseded(path):
            continue
        for line, sentence in sentences(path):
            homes[sentence].append((path, line))
    status = 0
    for places in homes.values():
        if len({path for path, _ in places}) < 2:
            continue
        for path, line in places:
            if path not in checked:
                continue
            elsewhere = next(f"{p}:{n}" for p, n in places if p != path)
            print(f"{path}:{line}: copies: also at {elsewhere} → keep one home")
            status = 1
    return status
