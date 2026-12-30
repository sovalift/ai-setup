---
name: audit
description: Use when asked to audit the whole codebase for complexity, drift or duplication, to find what deserves a new design principle or ADR, before planning a large feature, or on the monthly cadence. Not for a diff, a branch or a PR; that is /sovalift:review.
---

# Auditing the repo for recurring complexity

## What this finds

Every copy of a shape passes a diff review, because each copy looks fine alone.
This skill reads the whole tree and asks which shape keeps re-emerging and
which rule does not exist yet. Output is principle candidates with counts, not
findings to fix today.

Mechanical duplication (verbatim clones, dead exports, import direction) is
cheaper by tool; the repo's `.claude/steps/audit.md` names its tools.
This skill is for the semantic kind: one idea, five spellings.

## Run it cold, one agent per area

Dispatch one `sovalift:auditor` agent (by that `subagent_type`) per
row, all in one message. Areas are data:
a new part of the repo is a new row, not a new prompt.

The rows are the repo's `.claude/steps/audit.md`, a table of `Area`, `Reads`,
`Writes`. Without one, one row per top-level code folder, plus `ai-setup`:
the files `.claude/harness-files` names, else those under the `ai-setup`
skill's `paths:`, judged against that skill.

`<out>` is `docs/audits/<YYYY-MM-DD>/`. Create it first. When
`git check-ignore -q <out>` fails, add `docs/audits/*/` to the file
`git rev-parse --git-path info/exclude` prints: area reports stay untracked.

The prompt to each agent is three lines: the area row, the `<out>` path, and
the path of the newest previous `docs/audits/*.md` (or "none"). No
hypotheses, no list of suspected smells. The agent reads `CLAUDE.md`, the ADRs
and the previous audit itself to learn what is already settled.

Agent types load at session start: in a session older than the agent file, tell
a `general-purpose` agent to read the plugin's `agents/auditor.md` and act as it.

## Collect from files, never from the notification

An agent's completion message is truncated at a few thousand characters and
the report is longer. Read `<out>/<area>.md` with `Read`; ignore the
notification body beyond "done" or "failed". An agent that returns a report
inline instead of a path is asked to write the file and reply with the path.

## Synthesise

The area reports are inputs. The audit document is the output, and it has
this shape, in this order:

1. **Header.** Scope (which trees, line counts), method (one cold agent per area plus
   what the parent read directly), the counting rule: a shape counts at 2+
   sites and no rule in `.claude/rules/`, `CLAUDE.md` or an ADR already names it.
2. **Principles, ranked by sites removed.** Cluster first: a shape that appears
   in two or more area reports under different names is one principle, and
   that cross-area link is the value no single agent can produce. Each
   principle carries: a name that is the rule itself ("whoever opens it closes it"),
   evidence bullets with `file:line` and counts drawn from the reports, one
   sentence of principle text, and a **home**: ADR when there is a real fork
   with two defensible roads; `.claude/rules/` bullet when there is no serious
   alternative; mechanism (shared helper, fixture, base class) when a prose rule
   already exists and failed.
3. **Findings by area not folded above.** Compact, one paragraph per area.
4. **Movement.** For every principle in the previous audit, count now against
   count then, from the same grep the earlier report used. Shapes absent from
   the previous audit are marked new. A first audit says so and skips this.
5. **Unresolved.** Every claim in an area report that contradicts an ADR, a
   `CLAUDE.md` statement or a stored memory, with the single command that
   settles it. A claim about test behaviour is settled by running that test,
   never by reading it; run it before the document is written when it is one
   test, list it here when it is not.
6. **What already holds.** So the next run and the next refactor leave it
   alone.
7. **Recommendation.** Which principles to write first and why, in one
   paragraph.
8. **Source reports.** One path per area.

Write it to `docs/audits/<YYYY-MM-DD>.md` beside the `<out>`
directory. Nothing is committed by this skill; the user decides what becomes an
ADR, a bullet or a branch.

## Cost and cadence

Each agent reads most of one tree. Run it monthly, or before planning a feature
large enough to have its own plan file. Never per branch: a branch gets
`/sovalift:review`.
