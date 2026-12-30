---
name: review-quality
description: Used by the reviewer agent to check a diff for code quality and tests - readability for someone who did not write it, extensibility, complexity, duplication, dead code, and tests that are missing or twinned.
---

# Review: quality and tests

Does the next person read this code easily, and change it cheaply and
safely? The style rules (`${CLAUDE_SKILL_DIR}/../../rules/style.md` and
`style-code.md` beside it; a reviewer does not get them injected), the repo's
testing rules in `.claude/rules/` and its
`.claude/steps/review-quality.md` are the standard; this file never restates
one.

## Checklist

Each section is one `checked` line. A finding names its cost: what the
reader has to work out, or the next change and what it takes.

1. **Readability.** Every name, shape and comment the diff adds, against
   `style-code.md`'s name and comment rules. Read each one as a stranger would.
2. **Extensibility.** For each enum the diff touches, grep where its values are listed or branched on, and count
   the edits the next value would take.
3. **Complexity.** A count the repo's linters already cap is
   theirs; never report that. Judge what
   a count cannot see: `style-code.md`'s branch ceiling, a second job the diff
   added to one function, a chain that needs reading twice, and a split made
   only to beat the count, which hides the logic instead of naming it.
4. **Duplication and fit.** Grep for a helper the diff re-implements; a
   pattern unlike the code around it for no reason; dead code and orphaned
   files.
5. **Tests.** New logic with no test. For every test added or changed, find
   its twin in the home layer and name it: the unit test an
   end-to-end test repeats, the table of cases a one-case test repeats, the
   fixture or factory a local helper
   repeats, and what the repo's steps file adds.
