---
name: review-tests
description: Used by the reviewer agent to check that a diff's tests can fail - an assert bent to match new code, a test that passes whatever the code does, a pure function with an invariant and no property test.
---

# Review: tests

Tests may be written by AI and read by nobody. Does each test added or
changed still fail when the code is wrong? Read the repo's testing rules in
`.claude/rules/` first; they are the standard, this file never restates one.

## Read first

- The plan, when the prompt names one (`Plan: <path>`): a behaviour change
  it states is the one reason an existing assert may change.
- The drift log: `grep '"test_drift.py"' "$(git rev-parse --path-format=absolute
  --git-common-dir)/review-pending.jsonl"`, the lines whose `branch` is this
  one. Each `detail` is `<test>=<source>`: an assert changed in that test
  while its source changed on the branch. Read it, never edit it.

## Questions

Each is one `checked` line, in order.

1. **Drift pairs.** Every logged pair, and every existing assert or expect
   the diff changes in a test whose source the diff also changes. Did it
   change because the plan changed that behaviour, or did it weaken: a
   looser match, a removed case, a wider tolerance, `skip`, `xfail`, an
   expected value copied from the new output? Weakened with no plan line
   behind it: major, evidence the old and new assert.
2. **Tests that cannot fail.** A test added or changed that passes whatever
   the code does: no assert, an assert on a mock's own return value, on a
   constant, or on something the change made meaningless. Name the change
   to the code the test would not notice.
3. **Missing property test.** A pure function the diff adds or changes
   with an invariant of a kind the testing rules list, and example tests only.
   Name the invariant.
