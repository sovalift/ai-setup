# ADR-0003: A change to the AI setup comes with its measure

## Status

Accepted

## Context

Every reviewer, rule and hook costs context or a dispatch on every run.
Without a number before and after, a change to the setup cannot be told apart
from noise or from a model upgrade, and the setup only ever grows.

## Decision

1. **We decided a new reviewer, rule or hook names the signal that shows
   whether it helped, and its baseline**, because a change nobody can measure
   cannot be judged or removed.
2. **We decided the review records are that signal**, because they hold
   every run, the empty ones included, and say which setup and model made it.
3. **We decided the misses are counted, not assumed small: findings the
   author makes are logged beside the agents'**, because AI review recovers
   only part of what human reviewers catch.
4. **We decided mutation testing measures whether a test can fail**, because
   AI may write the tests with no human reading them, so a passing suite says
   nothing on its own.

## Alternatives considered

- **Adding what seems useful and judging by feel.** Rejected: a model
  upgrade or noise looks the same as an improvement.
- **One overall score.** Rejected: it hides the trade-off between catching
  more and adding noise.
- **Logging every hook pass.** Rejected: that is every tool call; a fire is
  the one time a hook did something.

## Consequences

- `/measure` reads the records; a setup change waits for enough runs to
  compare.
- A dropped experiment is written up, dated, in
  [AI setup lessons](../ai-setup-lessons.md).
- Records are committed, so they survive a reclone and join to PRs and fix
  commits.
