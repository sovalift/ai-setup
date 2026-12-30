---
name: adr
description: Use before writing or changing an ADR in docs/adr/, in any repo - the file name, numbering, sections and what a decision point says. When a choice earns an ADR is the ai-setup skill.
paths:
  - "docs/adr/**"
---

# ADRs

Rules for the shape of `docs/adr/` files. When a choice earns an ADR is in
the `ai-setup` skill.

## Rules

- File: `docs/adr/NNNN-<title>.md`, or `docs/adr/<area>/NNNN-<title>.md` in a
  repo that splits by area, one number sequence across all folders.
- Each repo numbers its own ADRs from 0001. A docs site's nav gets its line.
- Title names the concrete thing in plain English, no abstraction.
- Sections in order: `## Status`, `## Context`, `## Decision`,
  `## Alternatives considered`, `## Consequences`, `## Open questions` if any.
- Status: `Accepted`, or `Superseded by [ADR-NNNN](<file>)`. A changed
  decision is a new ADR; the old one changes only its status line.
- Context: the problem as it stands. Never "used to" or what a change removed.
- Decision: numbered points, each "We decided X, because Y".
- A point is a choice that could have gone another way and that much rests
  on. How the feature then works (steps, fallbacks, edge rules) is code.
- Alternatives considered: one line each, "**X.** Rejected: why", for every
  option a reader could propose instead. A tuning experiment is research.
- Consequences: what it costs and what it makes easier.
- A value code or config holds (a default, threshold, schedule, version) is
  named by its setting, never written; a number as evidence or example stays.
- Principle and why only. Recipe and enforcing tool go in rules; what code
  cannot show goes in `docs/architecture/`.
- No section linking docs pages: a page links its ADR, never the reverse.

## Examples

ADR decision point:

```markdown
<!-- bad: a rule, no reason -->
1. Uploads go through a queue.
<!-- good -->
1. **We decided uploads go through a queue**, because the sender can then
   close at once, and a slow server never blocks it.
```

Tuned value:

```markdown
<!-- bad: a retune now needs a new ADR -->
3. **We decided a failed upload retries 5 times, 30 seconds apart**
<!-- good: the shape is the decision; the settings hold the numbers -->
3. **We decided a failed upload retries with a growing delay, then stops**, …
```
