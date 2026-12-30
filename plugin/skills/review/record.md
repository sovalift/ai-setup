# Review record

The file `/sovalift:review` writes in step 5 of `SKILL.md` beside this file.

`.claude/reviews/<YYYY-MM-DDTHHMM>-<branch>.json`, the UTC time the record is
written (`date -u +%Y-%m-%dT%H%M`), `/` in the branch written as `-`. Its
shape is `record.schema.json` and `scripts/check_record.py` beside this file,
which `hooks/harness_check.py` checks the record against each time Claude
writes it. `harness` is `scripts/harness-hash.sh`. An agent finding is copied
unchanged, plus `source`, `reviewer` (its skill) and `fix` or `skipped`; a
human one is step 4's. Each skill's `checked` lands under its name, each
dispatch's token count from its notice under `tokens`. `tests_by` says who
wrote the branch's new tests: `test-writer`, `session` or `both`.
`changed_lines` is the dispatch count that picked the reviewers; a record
whose `reviewers` is `["review-general"]` alone is a light run.
Step 6 adds `hooks` and `learn`. A rebase rewrites the SHAs a record names: remap
`base`, `head` and `fix` old to new by commit order, in the same push.

Corrections after the round go in a follow-up record: `"reviewers": []`,
human findings only, `step: after-review`. User seems done (before a push
or PR) and some are unrecorded: ask whether to write it.

Review waived by the user for a branch: write a record with `"reviewers": []`
and no findings, so the PR guard passes; its commit body says it was waived.

```json
{"date": "2030-01-02", "branch": "feat/retry-uploads",
 "base": "11111111", "head": "22222222",
 "harness": "0123456789ab", "model": "claude-opus-5-5", "changed_lines": 310,
 "reviewers": ["review-break-it"],
 "checked": {"review-break-it": ["1. Rank the surface: attacked upload.py, left out the docs",
                                 "2. Who controls what: nothing; the server sends the status",
                                 "3. Attack: one finding",
                                 "4. Reproduce: ran the upload against a stub that times out"]},
 "tokens": {"review-break-it": 50000},
 "findings": [{"source": "agent", "reviewer": "review-break-it", "section": "3. Attack",
               "severity": "major", "file": "src/upload.py", "line": 120,
               "finding": "A timeout uploads the file twice. Send the same upload key on a retry.",
               "evidence": "stub times out once: the server holds two copies",
               "fix": "33333333"}]}
```
