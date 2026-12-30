---
name: learn
description: Use when a lesson should outlive the session - "add a rule", "remember this for the repo", "this keeps happening" - and with no argument at the end of every /sovalift:review. Places one line in its one home (hook, rule, CLAUDE.md, test) and checks it. Not for writing an ADR or architecture prose.
---

# Learn

Turns one lesson into one line in its one home, so the next session does not
repeat the mistake. Where a line goes is the table in the `ai-setup` skill;
this file never restates it.

## Input

- `$ARGUMENTS`: the lesson in the user's words; the only candidate, skip to
  step 2.
- Empty, at the end of a review: gather candidates from `.claude/reviews/*.json`,
  newest first, searched by that path (`.ignore` hides it from a root
  search). The newest holds this session's corrections; never read the raw
  session.
  - A human finding whose kind of correction appears in an older record, or
    with `times: 2`.
  - A round commit (a `fix` in any record) that a later commit reverts or
    rewrites: the review taught something wrong, or the code did.
  - A rule cited as `evidence` in two or more records.
- This repo's auto-memory: a convention the user taught that the repo should
  hold. Preferences, plans and links stay there.

## Steps

1. **Bar.** Strict: every line costs context on every run. Keep a candidate
   only when all hold, else report `None: <why>` and stop:
   - it repeats: two runs or more; one-offs stay in the record;
   - it cost real time: a review round, a correction or a fix commit;
   - code, tests, types and docs do not already hold it; a rule that exists
     and was ignored gets sharpened instead;
   - it applies to a kind of code. A lesson about one place (one file, one
     function, one call) is a comment at that place.
   "None" is the normal result.
2. **Home.** The first row of the `ai-setup` skill's table that fits, in this
   repo: an installed plugin is never edited. A bug becomes a regression
   test in this branch, not a rule. A rule cited in two or more records
   becomes a hook when a script can check it.
3. **ADR.** A decision with rejected options: say so and stop. The `ai-setup`
   skill says what an ADR needs.
4. **Duplicate.** Grep the meaning, not only the words, across every file
   `.claude/harness-files` names, hooks included. A line or check that already
   covers it gets changed instead of a new one added.
5. **Propose.** Ask with `AskUserQuestion`, never in prose: one question per
   kept candidate, up to four in one call. The question names the lesson and
   where it came from (records, memory); each option's `preview` shows
   the home and the exact line in its shape from the `ai-setup` skill. Options:
   the line as proposed (first, "(Recommended)"), a second wording or home
   when one is close, and "Skip". Write only what they pick.
6. **Write** it, then run `${CLAUDE_PLUGIN_ROOT}/hooks/lint_harness.py <file>`
   and fix what it reports. A line moved from memory is deleted there.
7. **Record** each written line, for the branch's next review record:
   `${CLAUDE_PLUGIN_ROOT}/hooks/pending.py learn <auto|manual> <added|changed|moved> <home>`.
   `auto` is the run at the end of a review; `manual` a typed lesson.

## Output

```text
Home: .claude/rules/files.md (rule for one area)
Line: - <the rule, in its rules-file shape>
Change: added | changed line N | removed the copy in <file> | moved from memory
Lint: clean
```

Nothing worth keeping: `None: <why>`, one line per candidate.
