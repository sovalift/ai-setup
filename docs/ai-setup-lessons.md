# AI setup lessons

What was tried on the AI setup and dropped, and what was kept from it. The
setup itself is `docs/standard.md`; its reasons are the ADRs under
`docs/adr/`.

## Lesson: a replay suite, tried and dropped

Fixed cases were replayed through the reviewers, 3 runs each, to compare a
reviewer change before and after on the same input.

- Small planted bugs: every one caught in every run.
- Harder cases, scored only on the bug's own lines: nearly all caught.
- One reviewer alone caught about as many as all of them together.

Why it was dropped:

- The same kind of model writes the cases and reviews them, so they are bugs
  it finds. The catch rate saturates: it can show harm, never a gain.
- A run is expensive, and every hit needs reading by hand.
- Cases go stale as the code moves.
- The review records answer the same question for free, from real work.

Kept: one experiment before a structural change can be worth a run; a
standing gate per change is not.

## Lesson: mutation in every review

A reviewer ran mutation testing on each branch's changed files. It almost
never raised a serious finding, and took minutes per changed module. It now runs on demand over a whole repo.

## Lesson: property tests go where mutants survive

The first property tests moved no mutation score: they covered functions the
example tests already guarded. Start from the list of survivors, and write
the property that kills a named one.

Read each survivor by hand first: many are unreachable, equivalent or wording
only, and need no test.

## Lesson: the test writer's first trials

- The first trial wrote nothing. Its worktree starts from the default branch,
  so the committed interface never reached it, and its first command printed
  the whole source file. The prompt now names a `Ref:` to check out, and
  `test_writer_sandbox.py` blocks source reads except as signatures.
- The second wrote tests that all failed on the stub and passed on the real
  code. It also named a gap the plan left open, which tests written from the
  code would have asserted as correct.

## Lesson: a hand-drawn diagram per feature

It needed redrawing on every change. A capture of the running program costs
nothing to keep current.
