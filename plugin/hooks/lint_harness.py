#!/usr/bin/env python3
"""Lints the instruction files: caps, copies, rules shape, ADR links, ADR shape,
architecture paths. Run from the repo root; no files given: every harness .md file.
harness_check.py runs it on every edited one."""

import re
import sys
from pathlib import Path

import caps
import copies

ADR_USED = re.compile(r"\[ADR-\d{4}\](?=[^(:]|$)", re.M)
ADR_DEFINED = re.compile(r"^(\[ADR-\d{4}\]): (.*)$")
# a backticked path under a top-level folder the repo has
ARCHITECTURE_PATH = re.compile(r"`([\w.-]+/[^` ]+)`")
# pages about the ADRs, not ADRs
ADR_FOLDER_PAGES = {"readme.md", "index.md", "template.md"}
ADR_NAME = re.compile(r"^\d{4}-[a-z0-9-]+\.md$")
ADR_STATUS = re.compile(r"^(Accepted|Superseded by \[ADR-\d{4}\]\([^)]+\.md\))$")
ADR_SECTIONS = ["Status", "Context", "Decision", "Alternatives considered", "Consequences"]


class Report:
    def __init__(self) -> None:
        self.status = 0

    def __call__(self, file: str, line: int, kind: str, message: str) -> None:
        print(f"{file}:{line}: {kind}: {message}")
        self.status = 1


def has_paths_header(lines: list[str]) -> bool:
    if len(lines) < 2 or lines[0] != "---":
        return False
    for line in lines[1:]:
        if line == "---":
            return False
        if line.startswith("paths:"):
            return True
    return False


def long_rule_starts(lines: list[str]) -> list[int]:
    starts, in_rules, start, count = [], False, 0, 0
    for number, line in enumerate(lines, 1):
        if line.startswith("## "):
            in_rules = line == "## Rules"
        if in_rules and line.startswith("- "):
            start, count = number, 1
        elif in_rules and start and re.match(r"^  +[^ ]", line):
            count += 1
            if count == 3:
                starts.append(start)
        else:
            start = 0
    return starts


def lint_rules(file: str, lines: list[str], report: Report) -> None:
    # the plugin's rules load in every session, a repo's by path
    if file.startswith(".claude/") and not has_paths_header(lines):
        report(file, 1, "rules", "no paths: header → scope it to the narrowest glob it governs")
    for section in ["## Rules", "## Examples"]:
        if section not in lines:
            report(file, 1, "rules", f"no '{section}' section")
    for start in long_rule_starts(lines):
        report(file, start, "rules", "bullet longer than 2 lines → cut the why, or split it into two rules")


def lint_links(file: str, text: str, report: Report) -> None:
    for ref in sorted(set(ADR_USED.findall(text))):
        if f"{ref}:" not in text:
            report(file, 1, "links", f"{ref} used but not defined → add '{ref}: <path>' at the bottom")
    for number, line in enumerate(text.splitlines(), 1):
        defined = ADR_DEFINED.match(line)
        is_url = defined and defined.group(2).startswith("https://")
        if defined and not is_url and not (Path(file).parent / defined.group(2)).is_file():
            report(file, number, "links", f"target {defined.group(2)} does not exist → fix the path")


def lint_architecture(file: str, lines: list[str], report: Report) -> None:
    for number, line in enumerate(lines, 1):
        for found in ARCHITECTURE_PATH.findall(line):
            path = re.sub(r":\d+$", "", found.rstrip("*"))
            if Path(path.split("/")[0]).is_dir() and not re.search(r"[*{<…]", path) and not Path(path).exists():
                report(file, number, "drift", f"{path} does not exist → fix the path")


def lint_adr(file: str, lines: list[str], report: Report) -> None:
    if not ADR_NAME.match(Path(file).name):
        report(file, 1, "adr", "name → NNNN-<plain-english-title>.md")
    for section in ADR_SECTIONS:
        if f"## {section}" not in lines:
            report(file, 1, "adr", f"no '## {section}' section")
    if "## Status" not in lines:
        return
    after_status = lines.index("## Status") + 1
    for number, line in enumerate(lines[after_status:], after_status + 1):
        if line.strip():
            if not ADR_STATUS.match(line):
                report(file, number, "adr", f"status '{line}' → Accepted or Superseded by [ADR-NNNN](<file>)")
            return


def lint(files: list[str]) -> int:
    report = Report()
    report.status |= caps.check(files) | copies.report(files)
    for file in files:
        if not Path(file).is_file():
            continue
        text = Path(file).read_text()
        lines = text.splitlines()
        if re.match(r"^(?:\.claude|plugin)/rules/[^/]+\.md$", file):
            lint_rules(file, lines, report)
        lint_links(file, text, report)
        if re.match(r"^docs/architecture/.*\.md$", file):
            lint_architecture(file, lines, report)
        if re.match(r"^docs/adr/(?:[^/]+/)?[^/]+\.md$", file) and Path(file).name.lower() not in ADR_FOLDER_PAGES:
            lint_adr(file, lines, report)
    return report.status


def main() -> int:
    return lint(sys.argv[1:] or copies.harness_markdown())


if __name__ == "__main__":
    sys.exit(main())
