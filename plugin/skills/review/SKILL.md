---
name: review
description: Review this repo's branch changes cold - commit uncommitted work, dispatch the reviewer agent once per review skill, then triage, apply and record. Use when asked to review a diff, a branch, a PR, or "the new code".
---

# Review

Dispatches the cold reviewers, then applies what matters and records the run.
The `reviewer` agent owns the severity scale and the report shape; each
review type is a skill it loads, which says what to check and how. What
counts, and what is applied, is decided here.

## Dispatch

- First `git status --porcelain`. A dirty tree is committed before dispatch,
  explicit paths, on a branch (never the default one), so every review reads the
  same committed diff and the record's `head` pins it. Then
  `git fetch origin <base>`, and below `<base>` is `origin/<base>`: a stale
  base hands reviewers merged PRs. No remote: the local branch.
- Count changed lines once: added plus deleted from
  `git diff --numstat <base>...HEAD`, leaving out lockfiles, generated code
  and `.claude/reviews/`. The count picks the reviewers, never a sense of
  "small": no change goes unreviewed, the reviewers scale to it.
- In a session that wrote or edited the change, never review inline. Dispatch
  `sovalift:reviewer` (by that `subagent_type`, never `"fork"`) once
  per review skill, all in the same message. Up to 40 lines: `review-general`
  only. Over 40: `review-rules`, `review-adr`, `review-general`,
  `review-quality`, `review-break-it`, `review-tests`.
- Each prompt is only `Skill: <name>. Scope: branch against <base>`, the base
  the default branch or a stacked branch's parent. No intent, no summary, no claim about
  what passed. `review-general`, `review-break-it` and `review-tests` also get
  `Plan: <path>` when this session implemented an approved plan file.
- Before naming it, amend the plan file with each decision the user changed
  during the build, so the plan the reviewer reads is the one that was built.
- Tests and linters run once, here, as the definition of done says.
- Session older than the agent file: tell a `general-purpose` agent to read
  the plugin's `agents/reviewer.md` and act as it.
- Review inline only when this session has not touched the change: load each
  review skill yourself and follow the agent file.

## After the reports

1. Read every report; the record keeps each one whole.
2. Check each claim at its line first; one that does not hold is skipped as
   `refuted: why`. Then apply critical and major; skip minor and nit as
   `minor: why` or `nit: why`. These calls are the session's; the reviewer
   only rates. Applying a minor or nit needs its one-line reason, as does
   skipping a critical or major. Applied fixes go in one commit,
   `fix: review round <n> on <branch>`; the user reverts what is wrong. A
   round that changed code reruns the checks for what it touched first.
3. Report in the shape below: the fixed findings, worst first, plus every
   critical or major skipped. Minor and nit skips are a count; the record
   holds them.
4. Human findings, from the session, not the diff: a change asked for because
   the code was wrong, a plan decision overruled, a review fix reverted or
   rewritten. Not: a question answered with no change, taste, a slip in the
   user's own words; scope added on purpose is `kind: scope`. Same correction
   twice is one finding, `times: 2`. List them one line each in the report and
   go on, never waiting: the user corrects them after, in a follow-up record.
5. Write the record, then run `/sovalift:learn` with no argument, in
   the same turn.
6. Run `python3 ${CLAUDE_SKILL_DIR}/scripts/fold_pending.py <record>`, then commit the
   record alone: `chore: review record for <branch>`.

An inline review takes the same steps, with `"reviewers": ["inline"]`. A run
with no findings skips steps 2 and 3 and still writes a record.

```markdown
Round `a1b2c3d4` on `feat-retry-uploads` (310 lines, full): 1 fixed, 5 skipped.

| Severity | Reviewer | Where | Found | Changed |
| --- | --- | --- | --- | --- |
| major | break-it | `src/upload.py:120` | A timeout uploads the file twice | sends the same upload key on a retry |

Skipped major (quality): `src/queue.py:9` two retry loops -> refuted: one is a test helper.
Skipped: 4 minor, 0 nit. Human findings: none (`.claude/reviews/2030-01-02T0304-feat-retry-uploads.json`).
```

## Record

The file's name, what goes in it, the follow-up record and an example are
`record.md` beside this file.
