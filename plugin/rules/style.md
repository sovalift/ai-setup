# Style

Rules for every file and every reply. Names, functions and comments in code
are `style-code.md`.

## Rules

- Write for a person who skims: outcome first, then detail, short sentences,
  plain words. Covers code, comments, commits and replies.
- Say a thing once. No filler, recaps or padding, in replies or in files.
- Deliver what was asked, at the scope intended. A better way or a wrong
  request gets one sentence; then do the task as asked.
- Read the code before changing or explaining it. Never guess a name, path,
  package or API; a guess breaks at run time.
- Make the code pass the tests as they are; a weakened test hides the bug.
  Never hard-code or special-case one. A test that looks wrong: say so.
- Match the code around you: its names, patterns and helpers.
  Before a new helper, grep for one doing the same; extend it.
- Build the plainest rule that works. Missing data gives no answer, never a
  substitute; a case is added only once real use needs it.

## Examples

Reply:

```text
bad:  I have now updated the handler, which should hopefully fix the issue.
good: Fixed: the handler retried on 4xx errors. Tests pass.
```
