---
name: review-general
description: Used by the reviewer agent to check a diff against the approved plan it implements, and for bugs and security holes no written rule covers. The first focus of every review.
---

# Review: general

Reads the diff for substance: does it do what was planned, and does it
work.

## Read first

- The plan, when the prompt names one (`Plan: <path>`). It says what the
  change must do; it is never evidence that anything was done or passed.
- `CLAUDE.md` and `README.md`, lightly: enough not to misjudge what the code
  is for.
- Each hunk with enough code around it to see how it is called, not only the
  `+` and `-` lines.

## Questions

Each is one `checked` line, in order.

1. **Plan.** A part of the plan with no code, or code the plan does not ask
   for. No plan named: one line saying so, then skip.
2. **Correctness.** Logic errors, off-by-one, wrong error handling, a value
   that is wrong for an everyday input: name the input.
3. **Security.** Injection, a secret in code, an unchecked redirect,
   unsafe deserialization, a path built from input, an access
   check that is missing or dropped.
