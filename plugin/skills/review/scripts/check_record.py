import json
import re
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
# a repo's own sections for a review skill, run before the skill's
STEPS = Path(".claude/steps")
# '1. **Breaks a decision.** ...' or '1. **Permission leaks** (`permissions.md`).'
SECTION = re.compile(r"^(\d+)\. \*\*(.+?)\.?\*\*", re.MULTILINE)
REPO_CHECKS = "The repo's own checks"
SMALL = ("minor", "nit")


def titles(path: Path) -> list[str]:
    return [title for _, title in SECTION.findall(path.read_text())] if path.is_file() else []


def sections_of(reviewer: str) -> list[str] | None:
    """'1. Breaks a decision', ... as the skill numbers them, the repo's own
    sections first where the skill takes them; None for no skill."""
    skill = SKILLS / reviewer / "SKILL.md"
    if not skill.is_file():
        return None
    names = titles(skill)
    steps = titles(STEPS / f"{reviewer}.md")
    # no steps file: the reviewer reports the section as it stands
    if REPO_CHECKS in names and steps:
        at = names.index(REPO_CHECKS)
        names[at : at + 1] = steps
    return [f"{number}. {title}" for number, title in enumerate(names, 1)]


def checked_problems(record: dict) -> list[str]:
    """Checked lines name the skill's sections in order and wording, so /measure
    counts one check as one."""
    problems = []
    for reviewer, lines in record["checked"].items():
        sections = sections_of(reviewer)
        named = [line.partition(":")[0] for line in lines]
        if sections is not None and named != sections:
            problems.append(f"{reviewer}: checked names {named}, skill has {sections}")
    return problems


def finding_problems(finding: dict) -> list[str]:
    """A section the skill names; an applied minor or nit carries its reason."""
    problems = []
    sections = sections_of(finding["reviewer"])
    if sections is not None and finding["section"] not in sections:
        problems.append(f"section {finding['section']!r} is not one of {sections}")
    if "fix" in finding and finding["severity"] in SMALL and "reason" not in finding:
        problems.append(f"applied {finding['severity']} has no reason")
    return [f"{finding['file']}:{finding['line']}: {problem}" for problem in problems]


def problems_in(path: Path) -> list[str]:
    record = json.loads(path.read_text())
    problems = checked_problems(record)
    for finding in record["findings"]:
        if finding["source"] == "agent":
            problems += finding_problems(finding)
    return [f"{path}: {problem}" for problem in problems]
