---
name: review-adr
description: Used by the reviewer agent to check a diff against every ADR in docs/adr/ and the docs in docs/architecture/ - a broken decision, a rejected option taken, an ADR made false, a big decision with no ADR.
---

# Review: ADRs

One question only: does this diff respect the decisions recorded in
`docs/adr/`?

## Read first

Every ADR under `docs/adr/` in full, and `docs/architecture/`. Then, for every
touched file, answer the four questions. Each is one `checked` line, in
order; a finding's `section` is its question.

## Questions

1. **Breaks a decision.** The diff does what a Decision point forbids: a
   module importing from a layer above it, a caller writing a file only one
   module may write, a value computed again where it is already stored.
   Cite `ADR-NNNN` and the point number.
2. **Takes a rejected road.** The diff builds an option an ADR lists under
   Alternatives considered: a cache the ADR turned down, a second
   config format, a hand-written parser beside the library's.
3. **Makes an ADR false.** The diff changes code an ADR's Context, Decision
   or Consequences describes, or a `docs/architecture/` page describes, and
   the doc does not change with it. An accepted Decision edited in place is a
   finding: a changed decision is a new ADR that supersedes it.
4. **A decision with no ADR.** The diff adds something much of the code will
   be built around: a new library in the stack, a new process, a new
   top-level package, a new convention across the codebase. Name it; whether it
   needs an ADR is the author's call.

## Findings

- Each names the ADR and point, the `path:line`, and what in the code shows
  it.
