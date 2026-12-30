#!/usr/bin/env python3
"""Warns, never blocks, when an edit changes an existing assert or expect line in a
test whose source changed on the branch: the test may have been bent to the code."""

from __future__ import annotations

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path

import edited
from layout import CODE, SCRIPT, is_test
from pending import branch_base, git, warn

HOOK = "test_drift.py"
ASSERT_LINE = re.compile(r"^\s*(?:await\s+)?(?:assert\b|expect\b|self\.assert\w+\()")
# one line, or names in parentheses across lines as ruff wraps them
PYTHON_IMPORT = re.compile(r"^from ([A-Za-z_][\w.]*) import (?:\(([\w,\s]+)\)|([\w, ]+))", re.M)
# an alias (~/, @/) or a relative path
SCRIPT_IMPORT = re.compile(r"""from ['"](?:[~@]/|(\.{1,2}/))([^'"]+)['"]""")


def assert_lines(text: str) -> Counter[str]:
    return Counter(line.strip() for line in text.splitlines() if ASSERT_LINE.match(line))


def changed_asserts(before: str, after: str) -> bool:
    # an assert gone or changed counts, one only added does not; equal lines count by how often each appears
    return bool(assert_lines(before) - assert_lines(after))


def endings(test_path: str, test_text: str) -> list[str]:
    """Path endings of the sources a test may cover, from its imports; a changed
    file whose path ends with one is a match, wherever the repo keeps its source."""
    found = []
    for module, wrapped, one_line in PYTHON_IMPORT.findall(test_text):
        base = "/" + module.replace(".", "/")
        found += [f"{base}.py", f"{base}/__init__.py"]
        found += [f"{base}/{name.strip()}.py" for name in (wrapped or one_line).split(",") if name.strip()]
    for relative, path in SCRIPT_IMPORT.findall(test_text):
        if relative:
            path = os.path.normpath(os.path.join(str(Path(test_path).parent), relative + path))
        base = "/" + path.lstrip("/")
        found += [base] if path.endswith(CODE) else [f"{base}{end}{ext}" for end in ("", "/index") for ext in SCRIPT]
    return found


def changed_source(repo: str, test_path: str, test_text: str) -> str | None:
    committed = git(repo, "diff", "--name-only", f"{branch_base(repo)}...HEAD")
    uncommitted = git(repo, "diff", "--name-only", "HEAD")
    branch_changes = (committed + "\n" + uncommitted).split()
    sources = [path for path in branch_changes if path.endswith(CODE) and not is_test(path)]
    wanted = endings(test_path, test_text)
    imported = [path for path in sources if any(("/" + path).endswith(end) for end in wanted)]
    if imported:
        return imported[0]
    # no import names a changed file: fall back to the test's own name
    name = re.sub(r"^test_|_test$|\.(?:spec|test)$", "", Path(test_path).name.rsplit(".", 1)[0])
    return next((path for path in sources if Path(path).name.rsplit(".", 1)[0] == name), None)


def main() -> None:
    given = json.load(sys.stdin).get("tool_input", {})
    file_path = given.get("file_path") or ""
    if not is_test(file_path):
        return
    current = edited.before(file_path)
    after = edited.after(current, given)
    if not changed_asserts(current, after):
        return
    repo = git(str(Path(file_path).parent), "rev-parse", "--show-toplevel")
    test_file = file_path.removeprefix(repo + "/")
    # a folder above the repo named `test` makes no file in it a test
    source = changed_source(repo, test_file, current + "\n" + after) if repo and is_test(test_file) else None
    if not source:
        return
    context = (
        f"{test_file} changes an assert while {source} changed on this branch. If the behaviour changed on purpose, "
        "the plan should say so; if the test is being bent to pass, fix the code instead. review-tests will check this pair."
    )
    warn(HOOK, "assert-changed", context, file_path, f"{test_file}={source}")


if __name__ == "__main__":
    main()
