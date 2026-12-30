---
name: review-break-it
description: Used by the reviewer agent on every /sovalift:review - attack a diff for how it fails, and reproduce every finding or drop it.
---

# Review: break it

One lens: how does this change fail? A finding without a reproduction is
dropped.

## Steps

The repo's `.claude/steps/review-break-it.md`, when present, names its
outside inputs, who sends them, its invariants and how to reproduce. Read it
first; it adds to each step below.

1. **Rank the surface.** Order the changed files by what they take from
   outside: arguments, requests, files and environment read in, work
   retried or run twice. Attack the top of the list hard; one `checked` line
   names what you attacked and what you left out.
2. **Who controls what.** For each boundary the diff crosses, name who
   sends what across it. Read the docs and ADRs that state its invariants;
   a stated invariant the diff can break is the first target.
3. **Attack** through each lens, all in one `checked` line:
   - input: blanks, ranges, wrong types, locale formats;
   - access: someone else's data, a right taken away after the check;
   - repeats: a retry, a rerun, two runs at once, a stop halfway;
   - time: period boundaries, time zones, two clocks that disagree.
4. **Reproduce.** Each candidate gets a scratch file whose run shows the
   failure, run as the agent's safe list says. Never a shared or real
   environment: a write would land in real data. No reproduction: drop it.

## Findings

- `evidence` is the command and the output line that shows the failure.
- Nothing breaks: say so in `checked`; never fill the report with style.
