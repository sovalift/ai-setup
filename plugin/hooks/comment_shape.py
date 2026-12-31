#!/usr/bin/env python3
"""Comment and docstring shape from style-code.md. Denies a new module docstring
or docstring section header; warns on comment lines past two. Old breaks never block."""

import json
import re
import sys
from pathlib import Path

import edited
from layout import CODE
from pending import deny, git, warn

HOOK = "comment_shape.py"
CHECKED = (*CODE, ".css", ".scss")
# a hook opens with a docstring saying what it checks (the ai-setup skill)
HOOK_FILE = re.compile(r"/hooks/[^/]+\.py$")
MIGRATION = re.compile(r"^down_revision\b", re.M)
SECTION_HEADER = re.compile(r"^\s*(Args|Arguments|Parameters|Params|Returns|Return|Raises|Yields):\s*$", re.M)
QUOTES = ('"""', "'''")
STRING_PREFIX = re.compile(r"^[rRbBuU]+")


def has_module_docstring(text: str) -> bool:
    for line in text.splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            return STRING_PREFIX.sub("", line)[:3] in QUOTES
    return False


def line_comment_overflow(text: str, marker: re.Pattern[str]) -> int:
    # lines past two, summed over every run of line comments
    run = overflow = 0
    for line in text.splitlines():
        if marker.match(line) and not line.startswith("#!"):
            run += 1
            overflow += run > 2
        else:
            run = 0
    return overflow


def block_comment_overflow(text: str) -> int:
    # lines past two, summed over every /* */ and <!-- --> comment
    in_block, span, overflow = False, 0, 0
    for line in text.splitlines():
        closes = "*/" in line or "-->" in line
        if not in_block and re.match(r"^\s*(/\*|<!--)", line) and not closes:
            in_block, span = True, 1
            continue
        if in_block:
            span += 1
            overflow += span > 2
            in_block = not closes
    return overflow


def docstring_overflow(text: str) -> int:
    # text lines past two, summed over every function and class docstring
    quote, lines, overflow, after_colon = "", 0, 0, False
    for line in text.splitlines():
        if quote:
            closes = line.find(quote)
            body = line[:closes] if closes >= 0 else line
            if body.strip():
                lines += 1
                overflow += lines > 2
            quote = "" if closes >= 0 else quote
            continue
        stripped = STRING_PREFIX.sub("", line.lstrip())
        if after_colon and stripped[:3] in QUOTES:
            after_colon = False
            if stripped[:3] not in stripped[3:]:
                quote, lines = stripped[:3], 1 if stripped[3:].strip() else 0
            continue
        if line.strip() and not line.lstrip().startswith("#"):
            after_colon = line.rstrip().endswith(":")
    return overflow


def comment_overflow(text: str, file_path: str) -> int:
    marker = re.compile(r"^\s*#" if file_path.endswith(".py") else r"^\s*//")
    overflow = line_comment_overflow(text, marker) + block_comment_overflow(text)
    if file_path.endswith(".py") and not MIGRATION.search(text):
        overflow += docstring_overflow(text)
    return overflow


def check_docstrings(file_path: str, current: str, after: str) -> None:
    # a migration tool opens each file it writes with a docstring
    if not file_path.endswith(".py") or MIGRATION.search(after):
        return
    if not HOOK_FILE.search(file_path) and has_module_docstring(after) and not has_module_docstring(current):
        reason = f"new module docstring in {file_path} → no top-of-file docstrings (style-code.md); put the why in a name or on the function"
        deny(HOOK, "module-docstring", reason, file_path)
    if len(SECTION_HEADER.findall(after)) > len(SECTION_HEADER.findall(current)):
        reason = f"docstring section header (Args:, Returns:, ...) in {file_path} → the signature says it; keep only the why (style-code.md)"
        deny(HOOK, "docstring-sections", reason, file_path)


def is_generated(file_path: str) -> bool:
    # a tool writes the file (an API client, a migration): .gitattributes marks it linguist-generated
    directory = str(Path(file_path).parent)
    while not Path(directory).is_dir():
        directory = str(Path(directory).parent)
    return git(directory, "check-attr", "linguist-generated", "--", file_path).endswith((": set", ": true"))


def main() -> None:
    given = json.load(sys.stdin).get("tool_input", {})
    file_path = given.get("file_path") or ""
    if not file_path.endswith(CHECKED) or is_generated(file_path):
        return
    current = edited.before(file_path)
    after = edited.after(current, given)
    check_docstrings(file_path, current, after)
    if comment_overflow(after, file_path) > comment_overflow(current, file_path):
        context = (
            f"{file_path} gained comment or docstring lines past two. style-code.md: past two, the thought "
            "belongs in a name, or the code is wrong. Shorten it unless the extra lines carry a why the code cannot."
        )
        warn(HOOK, "long-comment", context, file_path)


if __name__ == "__main__":
    main()
