# AI setup

The `sovalift` Claude Code plugin (`plugin/`) any repo can
install: hooks, the review and its record, `/learn`, `/measure`,
`/audit`, the test-writer and the style rules. `docs/standard.md` says what
each piece is; `make help` lists the targets.

## Stack

Stdlib Python 3 hooks and scripts, unittest, Markdown skills and agents.
No third-party package: a hook runs on every tool call in every repo.

## Decisions

`docs/adr/` holds the decisions, numbered from 0001. **Read the ones your
change touches before designing, and follow them.** If one looks wrong, say
so and propose a superseding ADR rather than quietly deviating.
`docs/ai-setup-lessons.md` holds what was tried and dropped.

## Rules for this repo

- Nothing in `plugin/` names a repo's paths, stack or domain. A repo adds
  its own steps in its `.claude/steps/<skill or agent>.md`.
- Load the `ai-setup` skill before editing anything under `plugin/`; it holds
  the shape of a hook, skill and rule. `test_speed.py` holds each hook's
  50 ms budget.
- A change here reaches the other repos after a push to `main` and their
  next plugin update. Try it first with `claude --plugin-dir plugin`
  from the other repo.

## Git

Never commit to `main`; branch first. Stage explicit paths. A commit subject
is `type(scope): what`; the body holds only the why the diff cannot show.

## Definition of done

`make test` and `make lint` pass. Before every PR, run
`/sovalift:review`; `git_safety.py` blocks `gh pr create` until its
record exists.
