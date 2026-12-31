---
name: review-rules
description: Used by the reviewer agent to check a diff against CLAUDE.md and the rules files in .claude/rules/, the repo's own checks first.
---

# Review: rules

The rules in `.claude/rules/` are the standard; this file never restates
one. It says what to read, the order to apply the rules in and how to find
what they forbid.

## Read first

`CLAUDE.md`, every file in `.claude/rules/` (all of them; path scoping
loads only some) and the `ai-setup` skill. Never review files the diff does
not touch. The style rules and the testing rules are `review-quality`'s:
nothing here is checked against them.

## Checklist

In this order, most severe first. Each line names its rule and the recipe for
finding a breach. Each section is one `checked` line.

1. **The repo's own checks**, from its `.claude/steps/review-rules.md`, in
   its order and under its section names, numbered from 1; the two below
   follow, numbered after them. The file numbers its sections
   `1. **Title.** what to check`; a section in any other shape is not counted. No steps file: this section stays, "nothing".
2. **Instruction files** (the `ai-setup` skill). Only when the diff touches
   a file under its `paths:` or one `.claude/harness-files` names. For every added sentence, grep its key phrase
   across those files: a second home is a finding. Grep the added lines for
   `because|so that|since`. In a skill or agent, a line that restates a rule
   instead of naming it.
3. **Every other rules file** whose `paths:` match a changed file: each
   rule against the lines the diff adds or changes.
