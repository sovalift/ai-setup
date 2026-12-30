---
name: measure
description: Use when asked how the review harness is doing on real PRs, or on the monthly cadence. Reads the review records and reports how each reviewer is working, with suggestions where the data carries them. Not for reviewing a diff (/sovalift:review) or auditing code (/sovalift:audit).
---

# Measure the review harness

How the reviewers are working on real PRs, read from `.claude/reviews/`. The
script gathers the data; this skill turns it into a report a person reads and
thinks about.

## 1. Gather

Run from the repo root (free, no model calls):

```
python3 ${CLAUDE_SKILL_DIR}/scripts/record_scores.py --explain
```

Add `--days 30` on the monthly cadence: the trend then compares the last 30
days with the 30 before instead of the earlier runs with the later.

The output is input for you, not the user: totals, a row per reviewer, each
run, the trend, each reviewer per run, each check a reviewer runs, severity,
where findings land, the findings behind the numbers with the session's
reasons, hook fires, lines learned, who wrote the tests, and threshold takeaways. Never paste it.

## 2. Read it

For each reviewer, work out how it is doing:

- What it catches: which checks fire, on what kind of diff, at what severity,
  in which part of the repo. Quote a finding or two.
- What becomes of its findings: applied, skipped or refuted, and the reasons
  the session gave. Read the reasons; a pattern in them says more than the
  share.
- Whether it moves: its own runs over time, and the trend.
- What it shares with the others (overlap), and, once fixes are judged on
  main, what survives and what only it caught.
- What it costs, per run and per kept fix.

Then the hooks and `/learn`: which checks fire and how often, and how many
lines came from the automatic run against typed lessons, and how the
runs whose tests the test-writer wrote fare against the session's. Then light runs
(record.md) against full ones: a human finding or a later fix on a light-run
branch is a bug the light tier missed, and says whether review's line limit
holds. A check that never
fires over many counted runs, or fires in most, is worth a suggestion.

Two things to hold while reading:

- **Silence is not waste.** A check that guards a rare event (a permission
  leak, a broken ADR) earns its place by the one time it fires. Count its
  silence only over runs whose diff gave it something to check.
- **Small data says little.** Under 10 runs, or before any fix is judged on
  main, describe what is there and what it still needs; do not read a
  direction into it.

## 3. Report

A report on how each reviewer is working, for a person who wants to understand
it, not a scorecard of verdicts. Open with what the data covers (runs, days,
fixes judged) and how far it can be trusted. Then a section per reviewer that
says what it catches and what becomes of it, with the numbers and a finding
or two behind each statement, and the other readings the numbers allow.

Then suggestions, of any size the data carries: rewording a review skill, a
check to watch, drop or merge, a reviewer to change or retire, a record field
that would make the next reading clearer. Each says what the data shows, the
reasoning, what would argue against it, and the file it would touch. Give one
only when the data carries it; no suggestion is a fine result, and none is
made for the sake of it.

End with what to look at next time, and when the data will say more.

Change nothing here. A suggestion becomes a plan, or a `/learn` line, on the
user's word.
