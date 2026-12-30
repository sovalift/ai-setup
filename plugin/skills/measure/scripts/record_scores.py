import argparse
import json
import re
import subprocess
import sys
import textwrap
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "hooks"))
from pending import default_branch, git  # noqa: E402

RECORDS = Path(".claude/reviews")
SURVIVAL_DAYS = 7
# the author judges a fix by merging it, so fates are read on main; a repo with no origin has only its own
BRANCH = default_branch(".")
MAIN = f"origin/{BRANCH}" if git(".", "rev-parse", "--verify", "--quiet", f"origin/{BRANCH}") else BRANCH
MEANINGFUL_LINE = 10
# two reviewers this close in one file name the same problem
NEAR_LINES = 3
# fewer findings than this say nothing about a reviewer, so no takeaway fires
MIN_FINDINGS = 3
# the trend compares two halves only once each half has this many runs
MIN_HALF_RUNS = 2
# a finding's text in the lists is cut here; the record holds it whole
QUOTE_LENGTH = 150
# where in the repo a finding lands: its path's first part, named here when that reads badly
AREA_NAMES = {".claude": "harness"}
# what a reviewer's checked line says it found
NOTHING_FOUND = ("nothing", "none")
NOT_RUN = ("no plan", "skipped", "not run")

MEANINGS = {
    "runs": "Review runs that dispatched this reviewer.",
    "findings": "Findings the reviewer returned, all severities.",
    "a run": "Findings per run. A rise with no rise in applied findings is noise.",
    "applied": (
        "Findings the session applied in the round commit, of all findings. A "
        "reviewer whose findings mostly get skipped is mostly noise."
    ),
    "refuted": "Findings skipped because the claim did not hold at its line.",
    "serious": (
        "Critical and major findings the session applied, of all the reviewer's "
        "critical and major. The rest were overruled, each with a reason in the "
        "record."
    ),
    "minor or nit": (
        "Minor and nit findings the session applied anyway, of all the reviewer's "
        "minor and nit (beside the findings column, how much of its output is "
        "small). The default is to skip them, so a high applied share means "
        "polish is creeping back in."
    ),
    "overlap": (
        f"Findings within {NEAR_LINES} lines of another reviewer's in the same "
        "file and run. Lasting overlap argues for merging the two reviewers."
    ),
    "kept": (
        f"Applied fixes still mostly in place on {MAIN} {SURVIVAL_DAYS} days after "
        "they landed, of the fixes old enough to judge. A dash: none judged yet."
    ),
    "unique": (
        "Kept fixes no other reviewer flagged within "
        f"{NEAR_LINES} lines in the run, of all kept fixes. Near zero over many "
        "runs means the reviewer adds nothing the others miss."
    ),
    "cost a run": "Tokens one run of the reviewer spends, in thousands.",
    "hook fires": (
        "Times a Claude hook denied or warned on a branch before its review, by "
        "the hook's check. Only fires are counted, never passes. A check with no "
        "fires over many counted runs stops nothing; one that fires often marks a "
        "rule the instructions do not carry."
    ),
    "tests written by": (
        "Who wrote a branch's new tests: the test-writer agent from the plan and "
        "the interface, the session that wrote the code, or both. Set from the "
        "record's tests_by; runs that add no tests say nothing."
    ),
    "learned": (
        "Lines /learn wrote: auto in the run that ends every /review, manual from "
        "a lesson the user typed. Runs that kept nothing are not counted."
    ),
    "cost a kept fix": (
        f"Tokens spent in runs at least {SURVIVAL_DAYS} days old, per fix kept on "
        "main: the cost of one useful finding. Younger runs are left out so their "
        "pending fixes do not skew it."
    ),
}


class Finding(NamedTuple):
    run: str
    reviewer: str
    section: str
    file: str
    line: int
    severity: str
    text: str
    fix: str | None
    reason: str | None
    skipped: str | None

    @property
    def is_small(self) -> bool:
        return self.severity in ("minor", "nit")

    @property
    def is_applied(self) -> bool:
        return bool(self.fix) and not self.skipped


def section_name(raw: str) -> str:
    """'6. Other rules files (api.md, …)' reads as 'Other rules files', so one
    check counts as one across runs that word it differently."""
    without_number = re.sub(r"^\d+[a-z]?\.\s*", "", raw.strip())
    return re.sub(r"\s*\(.*?\)", "", without_number).strip()


def check_outcome(line: str) -> tuple[str, str]:
    """A reviewer's checked line as (section, outcome): found, nothing or not run."""
    section, _, said = line.partition(":")
    said = said.strip().lower()
    if said.startswith(NOTHING_FOUND):
        return section_name(section), "nothing"
    if said.startswith(NOT_RUN):
        return section_name(section), "not run"
    return section_name(section), "found"


def area_of(file: str) -> str:
    first = file.split("/", 1)[0] if "/" in file else "other"
    return AREA_NAMES.get(first, first)


def quote(text: str) -> str:
    flat = " ".join(text.split())
    return flat if len(flat) <= QUOTE_LENGTH else flat[: QUOTE_LENGTH - 1] + "…"


class Run(NamedTuple):
    """One /review run: one file under .claude/reviews/."""

    name: str
    day: date
    branch: str
    reviewers: list[str]
    tokens: dict[str, int]
    checked: dict[str, list[str]]
    findings: list[Finding]
    # None: a record from before hook fires and learned lines were counted
    hooks: list[dict] | None
    learn: list[dict] | None
    tests_by: str | None

    @classmethod
    def load(cls, path: Path) -> "Run":
        """record.schema.json, checked when Claude writes the record, holds every field read here."""
        record = json.loads(path.read_text())
        findings = [
            Finding(
                path.stem,
                raw["reviewer"],
                section_name(raw["section"]),
                raw["file"],
                raw["line"],
                raw["severity"],
                raw["finding"],
                raw.get("fix"),
                raw.get("reason"),
                raw.get("skipped"),
            )
            for raw in record["findings"]
            if raw["source"] == "agent"
        ]
        return cls(
            path.stem,
            date.fromisoformat(record["date"]),
            record["branch"],
            record["reviewers"],
            record["tokens"],
            record["checked"],
            findings,
            record.get("hooks"),
            record.get("learn"),
            record.get("tests_by"),
        )

    def others_near(self, finding: Finding) -> set[str]:
        """Other reviewers with a finding in the same file within NEAR_LINES."""
        return {
            other.reviewer
            for other in self.findings
            if other.reviewer != finding.reviewer
            and other.file == finding.file
            and abs(other.line - finding.line) <= NEAR_LINES
        }


class Git:
    """The few questions the scorecard asks git."""

    @staticmethod
    def run(*args: str) -> str:
        return subprocess.run(
            ["git", *args], check=True, capture_output=True, text=True
        ).stdout

    @staticmethod
    def succeeds(*args: str) -> bool:
        finished = subprocess.run(["git", *args], capture_output=True, check=False)
        return finished.returncode == 0

    @staticmethod
    def on_a_branch(sha: str) -> bool:
        refs = ["refs/heads", "refs/remotes"]
        command = ["git", "for-each-ref", "--contains", sha, "--count=1", *refs]
        branches = subprocess.run(command, capture_output=True, text=True, check=False)
        return branches.returncode == 0 and bool(branches.stdout.strip())


class Fate:
    """What became of a finding: refuted, skipped, pending, kept, undone or
    unknown. An applied fix is judged on main SURVIVAL_DAYS after it landed."""

    @staticmethod
    def of(finding: Finding) -> str:
        if finding.skipped:
            refuted = finding.skipped.lower().startswith("refuted")
            return "refuted" if refuted else "skipped"
        return Fate._of_fix(finding.fix, finding.file, finding.run)

    @staticmethod
    def _of_fix(fix: str | None, file: str, run: str) -> str:
        if not fix or not Git.succeeds("cat-file", "-e", f"{fix}^{{commit}}"):
            return "unknown"
        is_on_main = Git.succeeds("merge-base", "--is-ancestor", fix, MAIN)
        landed = fix if is_on_main else Fate._squash_of(run)
        if not landed:
            return "pending" if Git.on_a_branch(fix) else "unknown"
        revision = Fate._main_after(landed)
        if revision is None:
            return "pending"
        judge_added = Fate._added if is_on_main else Fate._added_by_text
        return judge_added(fix, file, revision) or Fate._deleted(fix, file, revision)

    @staticmethod
    def _squash_of(run: str) -> str | None:
        """The commit that put the run's record on main: a squash merge lands the
        branch's fixes and its record as one."""
        if not Git.succeeds("rev-parse", "--verify", MAIN):
            return None
        record = str(RECORDS / f"{run}.json")
        added = Git.run("log", "--diff-filter=A", "--format=%H", MAIN, "--", record)
        return added.split()[-1] if added.strip() else None

    @staticmethod
    def _main_after(fix: str) -> str | None:
        """Main SURVIVAL_DAYS after the fix landed, or None while too young. A
        fix merged later is read on main as it is now."""
        landed_at = Git.run("show", "-s", "--format=%cI", fix).strip()
        # Python 3.10 reads no `Z`
        deadline = datetime.fromisoformat(landed_at.replace("Z", "+00:00")) + timedelta(days=SURVIVAL_DAYS)
        if deadline > datetime.now(timezone.utc):
            return None
        revision = Git.run("rev-list", "-1", f"--before={deadline.isoformat()}", MAIN)
        revision = revision.strip()
        merged_by_then = Git.succeeds("merge-base", "--is-ancestor", fix, revision)
        return revision if merged_by_then else MAIN

    @staticmethod
    def _added(fix: str, file: str, revision: str) -> str | None:
        """Kept while at least half the lines it added are still blamed to it."""
        added = Fate._changed_lines(fix, file, "+")
        if not added:
            return None
        full_sha = Git.run("rev-parse", fix).strip()
        try:
            blame = Git.run("blame", "-l", "-s", revision, "--", file)
        except subprocess.CalledProcessError:
            return "undone"
        left = sum(
            1 for line in blame.splitlines() if line.lstrip("^").startswith(full_sha)
        )
        return "kept" if left * 2 >= len(added) else "undone"

    @staticmethod
    def _added_by_text(fix: str, file: str, revision: str) -> str | None:
        """Kept while at least half the lines it added are still in the file: a
        squash is blamed for the whole branch, never for one fix."""
        added = Fate._meaningful(Fate._changed_lines(fix, file, "+"))
        if not added:
            return None
        present = Fate._lines_at(revision, file)
        left = sum(1 for line in added if line in present)
        return "kept" if left * 2 >= len(added) else "undone"

    @staticmethod
    def _meaningful(lines: list[str]) -> list[str]:
        # short lines (braces, blanks) recur anywhere; only longer ones show a copy
        stripped = [line.strip() for line in lines]
        return [line for line in stripped if len(line) >= MEANINGFUL_LINE]

    @staticmethod
    def _lines_at(revision: str, file: str) -> set[str]:
        """The file's lines there; none when it is gone."""
        if not Git.succeeds("cat-file", "-e", f"{revision}:{file}"):
            return set()
        text = Git.run("show", f"{revision}:{file}")
        return {line.strip() for line in text.splitlines()}

    @staticmethod
    def _deleted(fix: str, file: str, revision: str) -> str:
        """Undone once more than half the lines it deleted are back."""
        deleted = Fate._meaningful(Fate._changed_lines(fix, file, "-"))
        if not deleted:
            return "unknown"
        present = Fate._lines_at(revision, file)
        back = sum(1 for line in deleted if line in present)
        return "undone" if back * 2 > len(deleted) else "kept"

    @staticmethod
    def _changed_lines(fix: str, file: str, sign: str) -> list[str]:
        diff = Git.run("show", "--unified=0", "--format=", fix, "--", file)
        header = sign * 3
        return [
            line[1:]
            for line in diff.splitlines()
            if line.startswith(sign) and not line.startswith(header)
        ]


class Tally:
    """Counts over some runs' findings: what was found, applied and kept."""

    def __init__(
        self,
        runs: int,
        findings: list[Finding],
        fates: dict[Finding, str],
        near: dict[Finding, set[str]],
    ) -> None:
        self.runs = runs
        outcomes = Counter(fates[finding] for finding in findings)
        serious = [finding for finding in findings if not finding.is_small]
        self.total = len(findings)
        self.applied = sum(1 for finding in findings if finding.is_applied)
        self.refuted = outcomes["refuted"]
        self.skipped = outcomes["skipped"]
        small = [finding for finding in findings if finding.is_small]
        self.small = len(small)
        self.small_applied = sum(1 for finding in small if finding.is_applied)
        self.serious = len(serious)
        self.serious_applied = sum(1 for finding in serious if finding.is_applied)
        self.kept = outcomes["kept"]
        self.unique = sum(
            1 for finding in findings if fates[finding] == "kept" and not near[finding]
        )
        self.undone = outcomes["undone"]
        self.pending = outcomes["pending"]
        self.unknown = outcomes["unknown"]
        self.overlapping = sum(1 for finding in findings if near[finding])

    @property
    def judged(self) -> int:
        return self.kept + self.undone


def share(part: int, whole: int) -> str:
    """'3 (25%)': the count first, so a percentage never hides how few it is."""
    return f"{part} ({100 * part / whole:.0f}%)" if whole else "—"


def percent(part: int, whole: int) -> float:
    return 100 * part / whole if whole else 0.0


def counted(count: int, noun: str, nouns: str) -> str:
    """'1 finding', '3 findings': a count reads as a sentence, not a template."""
    return f"{count} {noun}" if count == 1 else f"{count} {nouns}"


def verb(count: int) -> str:
    return "was" if count == 1 else "were"


def finds_little(reviewer: str, counts: Tally) -> str | None:
    if counts.total >= counts.runs:
        return None
    return (
        f"{reviewer} finds little: {counted(counts.total, 'finding', 'findings')} "
        f"in {counted(counts.runs, 'run', 'runs')}, {counts.applied} applied."
    )


def mostly_small(reviewer: str, counts: Tally) -> str | None:
    if counts.total < MIN_FINDINGS or percent(counts.small, counts.total) < 80:
        return None
    return (
        f"{reviewer}: {counts.small} of its {counts.total} findings "
        f"{verb(counts.small)} minor or nit."
    )


def mostly_skipped(reviewer: str, counts: Tally) -> str | None:
    if counts.total < MIN_FINDINGS or percent(counts.applied, counts.total) >= 50:
        return None
    return (
        f"{reviewer}: only {counts.applied} of its {counts.total} findings "
        f"{verb(counts.applied)} applied."
    )


def often_refuted(reviewer: str, counts: Tally) -> str | None:
    if counts.refuted < 2:
        return None
    return (
        f"{reviewer}: {counts.refuted} of its {counts.total} findings did not hold "
        "at their line."
    )


def serious_overruled(reviewer: str, counts: Tally) -> str | None:
    overruled = counts.serious - counts.serious_applied
    if not overruled:
        return None
    return (
        f"{reviewer}: {overruled} of its {counts.serious} serious findings "
        f"{verb(overruled)} not applied."
    )


def overlaps_others(reviewer: str, counts: Tally) -> str | None:
    if counts.total < MIN_FINDINGS or percent(counts.overlapping, counts.total) < 50:
        return None
    return (
        f"{reviewer}: {counts.overlapping} of its {counts.total} findings sit "
        "beside another reviewer's, so the two may be one reviewer's job."
    )


def polish_creeping(reviewer: str, counts: Tally) -> str | None:
    if counts.small < MIN_FINDINGS or percent(counts.small_applied, counts.small) < 50:
        return None
    return (
        f"{reviewer}: {counts.small_applied} of its {counts.small} minor or nit "
        f"findings {verb(counts.small_applied)} applied anyway, so polish is "
        "creeping back in."
    )


def nothing_unique(reviewer: str, counts: Tally) -> str | None:
    if counts.kept < MIN_FINDINGS or counts.unique:
        return None
    return (
        f"{reviewer}: none of its {counts.kept} kept fixes was unique; another "
        "reviewer flagged each one too."
    )


# a reviewer's lines under "What stands out", in the order they print
TAKEAWAYS = [
    finds_little,
    mostly_small,
    mostly_skipped,
    often_refuted,
    serious_overruled,
    overlaps_others,
    polish_creeping,
    nothing_unique,
]


def print_table(headers: list[str], rows: list[list[str]], names: int) -> None:
    """The first `names` columns are words, read left to right; the rest
    are numbers, lined up on their last digit."""
    widths = [max(len(row[i]) for row in [headers, *rows]) for i in range(len(headers))]
    for cells in [headers, *rows]:
        padded = [
            cell.ljust(width) if index < names else cell.rjust(width)
            for index, (cell, width) in enumerate(zip(cells, widths, strict=True))
        ]
        print("  " + "  ".join(padded))


class Report:
    """The review records read for a person: totals, each reviewer, each run,
    the trend, then what stands out."""

    def __init__(self, runs: list[Run], today: date, days: int | None) -> None:
        self.runs = sorted(runs, key=lambda run: (run.day, run.name))
        self.today = today
        self.days = days
        findings = [finding for run in self.runs for finding in run.findings]
        runs_by_name = {run.name: run for run in self.runs}
        self.near = {f: runs_by_name[f.run].others_near(f) for f in findings}
        self.fates = {finding: Fate.of(finding) for finding in findings}
        self.reviewers = sorted({who for run in self.runs for who in run.reviewers})

    def tally(self, runs: list[Run], reviewer: str | None = None) -> Tally:
        """The runs' findings, or only one reviewer's of them."""
        findings = [
            finding
            for run in runs
            for finding in run.findings
            if reviewer in (None, finding.reviewer)
        ]
        return Tally(len(runs), findings, self.fates, self.near)

    def runs_of(self, reviewer: str) -> list[Run]:
        return [run for run in self.runs if reviewer in run.reviewers]

    def print(self) -> None:
        if not self.runs:
            print(f"No review runs to read in {RECORDS}.")
            return
        self._print_totals()
        self._print_reviewers()
        self._print_runs()
        self._print_trend()
        self._print_reviewer_by_run()
        self._print_checks()
        self._print_severities()
        self._print_areas()
        self._print_finding_lists()
        self._print_hooks()
        self._print_learned()
        self._print_tests_by()
        self._print_takeaways()

    def _print_totals(self) -> None:
        everything = self.tally(self.runs)
        first, last = self.runs[0].day, self.runs[-1].day
        print(f"Review records: {len(self.runs)} runs, {first} to {last}\n")
        per_run = everything.total / len(self.runs)
        print(f"  {everything.total} findings, {per_run:.1f} a run.")
        print(
            f"  Applied {share(everything.applied, everything.total)}, "
            f"skipped {everything.skipped}, refuted {everything.refuted}."
        )
        print(
            f"  Serious (critical or major): {everything.serious}, "
            f"{everything.serious_applied} applied. "
            f"Minor or nit: {everything.small}."
        )
        print(f"  {self._survival_line(everything)}")

    @staticmethod
    def _survival_line(everything: Tally) -> str:
        """Kept and undone are judged; pending waits for main and age; unknown
        is a fix rebased away or with nothing countable to judge."""
        waiting = (
            f"{everything.pending} pending (not on {MAIN} yet, or under "
            f"{SURVIVAL_DAYS} days old), {everything.unknown} unknown."
        )
        if not everything.judged:
            return f"Fixes kept on main: none judged yet. {waiting}"
        return (
            f"Fixes kept on main after {SURVIVAL_DAYS} days: "
            f"{share(everything.kept, everything.judged)}, {everything.undone} "
            f"undone. {waiting}"
        )

    def _print_reviewers(self) -> None:
        headers = [
            "reviewer",
            "runs",
            "findings",
            "a run",
            "applied",
            "refuted",
            "serious",
            "minor or nit",
            "overlap",
            "kept",
            "unique",
            "cost a run",
            "cost a kept fix",
        ]
        rows = [self._reviewer_row(reviewer) for reviewer in self.reviewers]
        print("\nBy reviewer")
        print_table(headers, rows, names=1)

    def _reviewer_row(self, reviewer: str) -> list[str]:
        runs = self.runs_of(reviewer)
        counts = self.tally(runs, reviewer)
        tokens = sum(run.tokens.get(reviewer, 0) for run in runs)
        return [
            reviewer,
            str(len(runs)),
            str(counts.total),
            f"{counts.total / len(runs):.1f}",
            share(counts.applied, counts.total),
            str(counts.refuted),
            f"{counts.serious_applied} of {counts.serious}",
            f"{counts.small_applied} of {counts.small}",
            share(counts.overlapping, counts.total),
            share(counts.kept, counts.judged),
            share(counts.unique, counts.kept),
            f"{tokens / len(runs) / 1000:.0f}k" if tokens else "—",
            self._tokens_a_kept_fix(runs, reviewer, counts.kept),
        ]

    def _tokens_a_kept_fix(self, runs: list[Run], reviewer: str, kept: int) -> str:
        """Only runs old enough to have fates, so pending runs do not skew it."""
        matured_by = self.today - timedelta(days=SURVIVAL_DAYS)
        tokens = sum(
            run.tokens.get(reviewer, 0) for run in runs if run.day <= matured_by
        )
        return f"{tokens / kept / 1000:.0f}k" if tokens and kept else "—"

    def _print_runs(self) -> None:
        headers = ["date", "branch", "findings", "applied", "refuted", "serious"]
        rows = []
        for run in self.runs:
            counts = self.tally([run])
            rows.append(
                [
                    str(run.day),
                    run.branch,
                    str(counts.total),
                    share(counts.applied, counts.total),
                    str(counts.refuted),
                    str(counts.serious),
                ]
            )
        print("\nRun by run, oldest first")
        print_table(headers, rows, names=2)

    def _print_trend(self) -> None:
        earlier, later, label = self._trend_sides()
        print("\nTrend")
        if len(earlier) < MIN_HALF_RUNS or len(later) < MIN_HALF_RUNS:
            print(f"  Too few runs on a side to compare; each needs {MIN_HALF_RUNS}.")
            return
        print(f"  {label}:")
        for row, before, after in self._trend_rows(earlier, later):
            print(f"  {row:<22}{before:>8}  ->  {after}")

    def _trend_sides(self) -> tuple[list[Run], list[Run], str]:
        """The earlier half of the runs against the later, or with --days the
        days before against the last ones, for the monthly reading."""
        if self.days is None:
            middle = len(self.runs) // 2
            earlier, later = self.runs[:middle], self.runs[middle:]
            label = f"The earlier {len(earlier)} runs against the later {len(later)}"
            return earlier, later, label
        start = self.today - timedelta(days=self.days)
        before_start = start - timedelta(days=self.days)
        earlier = [run for run in self.runs if before_start < run.day <= start]
        later = [run for run in self.runs if start < run.day]
        window = counted(self.days, "day", "days")
        label = (
            f"The {window} before ({len(earlier)} runs) against the last "
            f"{window} ({len(later)} runs)"
        )
        return earlier, later, label

    def _trend_rows(
        self, earlier: list[Run], later: list[Run]
    ) -> list[tuple[str, str, str]]:
        before = self.tally(earlier)
        after = self.tally(later)
        return [
            (
                "findings a run",
                f"{before.total / len(earlier):.1f}",
                f"{after.total / len(later):.1f}",
            ),
            (
                "applied",
                f"{percent(before.applied, before.total):.0f}%",
                f"{percent(after.applied, after.total):.0f}%",
            ),
            (
                "refuted",
                f"{percent(before.refuted, before.total):.0f}%",
                f"{percent(after.refuted, after.total):.0f}%",
            ),
            (
                "minor or nit",
                f"{percent(before.small, before.total):.0f}%",
                f"{percent(after.small, after.total):.0f}%",
            ),
            (
                "minor or nit applied",
                f"{percent(before.small_applied, before.small):.0f}%",
                f"{percent(after.small_applied, after.small):.0f}%",
            ),
        ]

    def _print_reviewer_by_run(self) -> None:
        """Each reviewer's findings and applied ones per run, so a reviewer's own
        trend shows; a dash is a run that did not dispatch it."""
        headers = [
            "reviewer",
            *(run.day.strftime("%m-%d") + " " + run.branch[:14] for run in self.runs),
        ]
        rows = []
        for reviewer in self.reviewers:
            cells = [reviewer]
            for run in self.runs:
                counts = self.tally([run], reviewer)
                ran = reviewer in run.reviewers
                cells.append(f"{counts.applied}/{counts.total}" if ran else "—")
            rows.append(cells)
        print("\nApplied of found, per reviewer per run")
        print_table(headers, rows, names=1)

    def _print_checks(self) -> None:
        """Each check a reviewer runs: how often it ran, found nothing, and what
        its findings became. A check that never finds anything is a cut candidate."""
        headers = [
            "reviewer",
            "check",
            "ran",
            "nothing",
            "not run",
            "findings",
            "applied",
            "refuted",
        ]
        rows = []
        for reviewer in self.reviewers:
            for section, outcomes in self._check_outcomes(reviewer).items():
                findings = [
                    f for f in self._findings_of(reviewer) if f.section == section
                ]
                counts = Tally(len(outcomes), findings, self.fates, self.near)
                rows.append(
                    [
                        reviewer,
                        section,
                        str(len(outcomes)),
                        str(outcomes.count("nothing")),
                        str(outcomes.count("not run")),
                        str(counts.total),
                        str(counts.applied),
                        str(counts.refuted),
                    ]
                )
        print("\nBy check (a reviewer's numbered sections)")
        print_table(headers, rows, names=2)

    def _check_outcomes(self, reviewer: str) -> dict[str, list[str]]:
        outcomes: dict[str, list[str]] = {}
        for run in self.runs:
            for line in run.checked.get(reviewer, []):
                section, outcome = check_outcome(line)
                outcomes.setdefault(section, []).append(outcome)
        return outcomes

    def _findings_of(self, reviewer: str) -> list[Finding]:
        return [f for run in self.runs for f in run.findings if f.reviewer == reviewer]

    def _print_severities(self) -> None:
        levels = ["critical", "major", "minor", "nit"]
        rows = []
        for reviewer in self.reviewers:
            found = Counter(f.severity for f in self._findings_of(reviewer))
            applied = Counter(
                f.severity for f in self._findings_of(reviewer) if f.is_applied
            )
            rows.append(
                [reviewer, *(f"{applied[level]}/{found[level]}" for level in levels)]
            )
        print("\nApplied of found, by severity")
        print_table(["reviewer", *levels], rows, names=1)

    def _print_areas(self) -> None:
        findings = [f for reviewer in self.reviewers for f in self._findings_of(reviewer)]
        areas = sorted({area_of(f.file) for f in findings})
        rows = []
        for reviewer in self.reviewers:
            found = Counter(area_of(f.file) for f in self._findings_of(reviewer))
            rows.append([reviewer, *(str(found[area]) for area in areas)])
        print("\nFindings by where they land")
        print_table(["reviewer", *areas], rows, names=1)

    def _print_finding_lists(self) -> None:
        """The findings behind the numbers, with the session's own reason, for the
        judgement the numbers cannot make."""
        findings = [f for run in self.runs for f in run.findings]
        lists = [
            (
                "Serious findings not applied",
                [f for f in findings if not f.is_small and not f.is_applied],
                "skipped",
            ),
            ("Refuted", [f for f in findings if self.fates[f] == "refuted"], "skipped"),
            (
                "Minor or nit applied anyway",
                [f for f in findings if f.is_small and f.is_applied],
                "reason",
            ),
            (
                "Minor or nit skipped",
                [f for f in findings if f.is_small and self.fates[f] == "skipped"],
                "skipped",
            ),
        ]
        for title, chosen, why in lists:
            print(f"\n{title} ({len(chosen)})")
            for finding in chosen:
                where = f"{finding.file}:{finding.line}"
                tag = f"{finding.run[:10]} {finding.reviewer} {finding.severity}"
                print(f"  - [{tag}] {where}")
                print(f"    found: {quote(finding.text)}")
                print(f"    why:   {quote(getattr(finding, why) or '—')}")

    def _print_hooks(self) -> None:
        counted_runs = [run for run in self.runs if run.hooks is not None]
        fires: Counter[tuple[str, str, str]] = Counter()
        runs_fired: Counter[tuple[str, str, str]] = Counter()
        for run in counted_runs:
            for fire in run.hooks or []:
                key = (fire["hook"], fire["check"], fire["action"])
                fires[key] += fire["times"]
                runs_fired[key] += 1
        print(f"\nHook fires ({len(counted_runs)} runs counted)")
        if not fires:
            print("  None.")
            return
        rows = [
            [*key, str(times), str(runs_fired[key])]
            for key, times in fires.most_common()
        ]
        print_table(["hook", "check", "action", "fires", "runs"], rows, names=3)

    def _print_learned(self) -> None:
        counted_runs = [run for run in self.runs if run.learn is not None]
        lines = [line for run in counted_runs for line in run.learn or []]
        print(f"\nLearned ({len(counted_runs)} runs counted)")
        for trigger in ("auto", "manual"):
            homes = Counter(
                line["home"] for line in lines if line["trigger"] == trigger
            )
            where = ", ".join(f"{home} {count}" for home, count in homes.most_common())
            print(f"  {trigger}: {homes.total()} lines" + (f" ({where})" if where else ""))

    def _print_tests_by(self) -> None:
        writers = Counter(run.tests_by for run in self.runs if run.tests_by)
        print(f"\nTests written by ({writers.total()} runs say)")
        for writer, runs in writers.most_common():
            print(f"  {writer}: {runs} runs")

    def _print_takeaways(self) -> None:
        lines = [
            line for reviewer in self.reviewers for line in self._takeaways(reviewer)
        ]
        everything = self.tally(self.runs)
        if everything.undone:
            lines.append(
                f"{counted(everything.undone, 'applied fix', 'applied fixes')} "
                f"{verb(everything.undone)} undone on main."
            )
        print("\nWhat stands out")
        for line in lines or ["Nothing yet: no reviewer crosses a threshold."]:
            print(
                textwrap.fill(
                    line, width=78, initial_indent="  - ", subsequent_indent="    "
                )
            )

    def _takeaways(self, reviewer: str) -> list[str]:
        counts = self.tally(self.runs_of(reviewer), reviewer)
        found = (check(reviewer, counts) for check in TAKEAWAYS)
        return [line for line in found if line]

    @staticmethod
    def print_meanings() -> None:
        print("\nWhat the columns mean")
        for column, meaning in MEANINGS.items():
            print(f"\n  {column}")
            print(
                textwrap.fill(
                    meaning, width=78, initial_indent="    ", subsequent_indent="    "
                )
            )


def main() -> None:
    parser = argparse.ArgumentParser(description="Review records, read for a person.")
    parser.add_argument(
        "--explain", action="store_true", help="print what each column means"
    )
    parser.add_argument(
        "--days",
        type=int,
        help="trend over two calendar windows: the last N days against the N before",
    )
    parser.add_argument(
        "--since",
        type=date.fromisoformat,
        help="only runs on or after this day (YYYY-MM-DD)",
    )
    args = parser.parse_args()
    runs = [Run.load(path) for path in sorted(RECORDS.glob("*.json"))]
    if args.since:
        runs = [run for run in runs if run.day >= args.since]
    Report(runs, datetime.now(timezone.utc).date(), args.days).print()
    if args.explain:
        Report.print_meanings()


if __name__ == "__main__":
    main()
