# ADR-0004: The AI setup is one plugin every repo installs

## Status

Accepted

## Context

Several repos need the same way of working with Claude Code: the hooks, the
review and its record, `/learn`, `/measure`, the test-writer, the style
rules. Written inside one repo, they carry its paths. A repo without them
works with no guard on commits and no review.

## Decision

1. **We decided everything that fits any repo is one Claude Code plugin,
   `sovalift`, in this repo**, because one copy cannot drift and a
   fix is made once for every repo.
2. **We decided the plugin names no repo's paths**: a test is known by its
   name or folder, a generated file by `.gitattributes`, and a repo's own
   checks for a plugin skill sit in its `.claude/steps/`, because a hook or
   skill that assumes one layout breaks in the next repo.
3. **We decided each repo installs the plugin from GitHub, declared in its
   committed `.claude/settings.json`, and chooses itself whether it
   auto-updates**, because one source keeps every machine on the same setup,
   while an update runs new hooks on it unseen.
4. **We decided review records stay in the repo they review**, because the
   PR guard, `/learn` and `/measure` read the repo they run in.
5. **We decided the instruction files and review records are checked right
   after Claude edits one, by a plugin hook, not in pre-commit**, because an
   error shown at the edit is fixed before the next one.

## Alternatives considered

- **A copy of the setup in each repo.** Rejected: copies drift, and a fix
  is made once per repo.
- **The plugin from a local folder.** Rejected: it works on one
  machine with one folder layout only.
- **Review records of every repo in this repo.** Rejected: a review would
  commit across repos, and the PR guard would read another checkout.
- **This repo as a pre-commit hook repo.** Rejected: every error shows at
  the commit, late.
- **The check when Claude commits.** Rejected: it parsed `git add` and
  `commit -a` out of the command, and showed every error at once, late.

## Consequences

- A change to the plugin reaches a repo only after a push to `main` here,
  and its sessions pick it up after the next plugin update.
- Skills and agents are namespaced: `/sovalift:review`,
  `sovalift:test-writer`.
- Rules files cannot ship in a plugin: the style rules reach every session
  through a SessionStart hook, `ai-setup` and `adr` load as skills.
- No CI job lints the instruction files. A file changed through Bash
  (sed, a heredoc) or by hand skips the check; the review's `review-rules`
  still reads every instruction file in the diff.
