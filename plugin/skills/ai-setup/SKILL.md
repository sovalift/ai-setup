---
name: ai-setup
description: Use before adding or changing an instruction file in any repo - CLAUDE.md, a rules file, skill, agent, hook, ADR or a repo's review checks - and when /learn places a line. Says where a line goes, the plugin or the repo, and the shape of each file.
paths:
  - "CLAUDE.md"
  - ".claude/**"
  - "docs/adr/**"
---

# AI setup

Rules for the instruction files themselves. Humans review these; they are the
source of truth, so they must read like a checklist, not an essay.

The `sovalift` plugin (folder `plugin/` of its own repo) holds everything that
fits any repo. A repo holds only what is its own.

## Where a line goes

One home per rule. Take the first row that fits.

"Plugin" below is for whoever maintains it: an installed copy is replaced at
the next update, so never edit one. In any other repo, plugin `hooks/` means a
hook in the repo's `.claude/settings.json`, plugin `rules/` its `CLAUDE.md` or
`.claude/rules/`, plugin `skills/` and `agents/` its `.claude/` folders.

| Kind of line                                              | Home                                             |
| --------------------------------------------------------- | ------------------------------------------------ |
| Check on Claude's edits, commands or instruction files    | plugin `hooks/`: one stdlib Python file per concern, opening with a docstring on what it checks, a test per check; it works in any repo |
| Check on every commit, for the rest of the repo           | pre-commit: off-the-shelf hook, else a `make` one; a check on instruction files or records is plugin `hooks/harness_check.py`, after each edit |
| Big decision, technical, product or AI setup, and its why | the `docs/adr/` of the repo it governs; the plugin's in the plugin repo |
| A docs page: what code cannot show, a guide, research     | the folder the repo's docs rules name            |
| The word for a domain thing, its synonyms, its code name  | the repo's glossary                              |
| Rule for one area of the code                             | `.claude/rules/<area>.md` in the repo            |
| Rule for every reply; names, functions, comments in code  | plugin `rules/style.md`; in code `style-code.md` |
| What every session in one repo needs regardless of file   | the repo's `CLAUDE.md`                           |
| Procedure for one user intent, invoked as `/<intent>`     | plugin `skills/<intent>/`; one repo's only: its `.claude/skills/<intent>/` |
| Procedure a worker loads by name, never typed by the user | plugin `skills/<intent>-<type>/`                 |
| One repo's steps for a plugin skill or agent              | the repo's `.claude/steps/<skill or agent>.md`   |
| Script only one skill or agent runs                       | `skills/<intent>/scripts/` beside it; an agent's on `PATH` from plugin `bin/` |
| Identity, tool limits and output shape of one worker      | plugin `agents/<worker>.md`                      |
| How to work with the user, plans in flight, outside links | auto-memory                                      |

## Rules

- One home per line, per the table. A hook or a test is the only enforcement.
- ADR: a big decision a lot rests on. Less is a rule or one docs line.
- A check that can run without judgement is a hook, never a rule. [ADR-0002]
- ADR reasons and rejected options come from the user; ask for any not given.
- Rules file: path-scoped to the narrowest glob that covers it (`style.md`
  excepted). A second scope is a second file, `<family>-<scope>.md`.
- A rules file links its ADRs as `[ADR-NNNN]`.
- A rule linking an ADR adds what the ADR does not say: the file, the call,
  the tool. Never restate the decision; `/sovalift:review` checks it.
- `CLAUDE.md`: the repo, pointers, git, definition of done. No conventions,
  no ADR list.
- Skill: procedure only, names its rule files. One intent, or one type of
  an intent's work, per skill.
- A script that prints a report explains every value with `--explain`, for a
  fresh session or a person.
- Agent: preloads the skill it runs with `skills:`, or loads the one its
  caller names with the Skill tool. Never dispatches agents.
- A procedure only one agent runs lives in the agent's body.
- Memory never carries a rule the repo states.
- `docs/standard.md` in the plugin repo says what each piece is; a changed
  piece updates it. Why a piece exists is its ADR in that repo's `docs/adr/`.

## Shape of a rules file

A rule is a code instruction a reviewer can check in a diff: where code goes,
what to import, call, log or never write. What the system does and why is an
ADR or `docs/architecture/`, until it becomes a code obligation.

Parts in order: short header, an optional table section, `## Rules`, `## Examples`.

- One rule per bullet, imperative, two lines max.
- A bullet says what to do first. A "never" names the wrong turn beside it,
  and stands alone only when there is nothing to do instead.
- An example beats a paragraph. Examples only for rules that get broken; bad
  snippet, then good, no prose between.
- A mapping is a table, not bullets.
- Plain statements read in one pass: no narrative, metaphor or "we".
- A rule covers a kind of code; one named thing or past bug is a test or comment.

Every instruction file has a line cap, counted with examples, in its repo's
`.claude/caps.json`. `caps.py` denies an edit that grows a file past it;
`lint_harness.py` checks caps, word-for-word copies, rules shape, ADR links,
ADR shape and architecture paths of each edited file, run by `harness_check.py`.

A cap is a prompt to look, not an instruction to shorten. Over it, in order:

1. Two topics in one file: split, and path-scope each half.
2. A line another home already states: delete this copy.
3. Why-prose in a rule or a page, story in an ADR: move it or cut it.
4. None of those: the file earned the lines. Raise the cap in `caps.json`, in
   the same commit.

A rule is never compressed until it stops saying what it said.

## Examples

Rule text:

```markdown
<!-- bad: rule, why, exception and story in one bullet -->
- **A file is never written in place.** A save can stop halfway, so a `save`
  that opens the target and then fails leaves it empty, and the next start
  reads that as a new user and writes the defaults over what was left. Write
  to a temporary file in the same folder first, …

<!-- good -->
- User file: write a temporary file beside it, then rename; never open the
  target for writing.
```

[ADR-0002]: https://github.com/sovalift/ai-setup/blob/main/docs/adr/0002-a-check-that-needs-no-judgement-is-a-hook-and-every-line-has-one-home.md
