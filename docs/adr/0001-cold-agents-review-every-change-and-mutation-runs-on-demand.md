# ADR-0001: Cold agents review every change, and mutation testing runs on demand

## Status

Accepted

## Context

Code is written by Claude and reviewed by one person, its author. A session
that wrote a change has talked itself into its assumptions: asked to review
it, it finds what it meant, not what it wrote. Asked to test it, it puts its
misreading of the plan into both the code and the assert, and the test
passes. A reviewer asked for gaps finds some even in sound work.

## Decision

1. **We decided review runs in cold read-only agents, one dispatch per review
   type**, because a fresh context sees only the diff and its skill, and one
   type per context reads one kind of evidence in depth.
2. **We decided the diff's changed-line count picks the review types: a small
   diff gets the general review alone, a larger one every type**, because on small
   diffs every serious finding came from the general review while each run
   cost every type's tokens. The count picks, never a judgement of "small",
   and every record keeps the count and the types it ran, so runs compare
   within a tier.
3. **We decided every run leaves a committed record, with the reviewers'
   findings copied unchanged**, because without it every finding dies with
   the session, and a summary by the code's author softens what it disagrees
   with.
4. **We decided tests for new behaviour come from a separate agent that reads
   the plan and the committed interface, never the bodies, and edits only
   the test folders**, because a test written beside the code copies the
   code's bug into the assert.
5. **We decided mutation testing runs on demand over the whole repo, never
   in a review**, because it takes minutes per module, holds up every
   review, and almost never finds a serious issue; a whole-repo run now and
   then still shows whether the tests can fail.

## Alternatives considered

- **Review in the writing session.** Rejected: it shares the writer's
  reading of the change.
- **Several reviewer personas in one context.** Rejected: they share one
  reading of the diff.
- **Every type on every review.** Rejected: a one-line fix cost about as
  much as a feature and the extra types found nothing serious on small
  diffs.
- **Skipping review below a size, or outside risky paths.** Rejected: a
  one-line fix can hold a big bug, and a list of risky paths is a guess.
- **Mutation on each review's changed files.** Rejected: slow, and almost
  every survivor was no bug.
- **Choosing review types by the session's judgement.** Rejected: the
  session that wrote the change stretches "small" to skip what it dislikes.
- **Rating findings with 👍/👎 on PR threads.** Rejected: a judgement away from
  the change, sparse, and one author rating their own PRs.
- **The test agent for bug fixes and renames too.** Rejected: the session
  knows the bug, and a test failing first proves it; a worktree agent costs
  more than it guards.
- **A test agent that may edit code.** Rejected: a failing test answered with
  a code edit gets shaped to pass.

## Consequences

- A review costs one dispatch per type it runs; reviewers read, tests and
  linters run once in the session.
- A small diff loses the rules and ADR reads; measure watches light runs for
  a bug found after review, which would move the limit.
- Work is committed before review, so every reviewer sees the same diff.
- The author's revert in a diff tool is the label the record trusts.
- New behaviour takes a committed interface before its body.
