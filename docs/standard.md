# AI setup standard

How a repo is set up for coding with Claude Code: what each piece is. The
app-agnostic part is the `sovalift` plugin in this repo; each repo
installs it and keeps only what is its own. The rules for the instruction
files are the plugin's `ai-setup` skill; the reasons behind the big pieces
are the ADRs in `docs/adr/`.

## Principles

1. **Every line has one home.** Two copies drift apart, and the agent follows
   whichever one it read last.
2. **A hook for what needs no judgement.** An instruction is followed most of
   the time; a hook runs every time and costs no context.
3. **Instructions load by scope.** Only `CLAUDE.md` and the plugin's style
   rules load in every session; the rest load when a matching file is
   touched. Context is the scarce resource, and a long always-loaded file
   gets skimmed.
4. **The writer never grades its own work.** Review runs in cold agents that
   never saw how the code was written, one dispatch per source of evidence.
5. **Measure before adding.** A new reviewer, rule or hook comes with the
   signal that shows whether it helped and a baseline to compare against.
   Without one, a change to the setup cannot be told apart from noise or a
   model upgrade.
6. **Git history is tool input.** A later session reads `git log` for the
   why, so commit discipline pays even with one author.

## Layout

The plugin, in this repo:

```text
.claude-plugin/marketplace.json  the "sovalift" marketplace, one plugin
plugin/.claude-plugin/plugin.json  sovalift; no version, so installs follow commits
plugin/hooks/hooks.json        registers the Claude hooks
plugin/hooks/*.py, tests/      checks on Claude's edits, commands and commits, in any repo
plugin/rules/*.md              style rules, handed to every session by session_rules.py
plugin/skills/<intent>/        procedure for one intent: review, audit, learn, measure
plugin/skills/review-<type>/   one review type the reviewer agent loads
plugin/skills/ai-setup/, adr/  rules for the instruction files and ADRs, loaded by path
plugin/agents/                 cold workers: reviewer, auditor, test-writer
plugin/bin/                    scripts an agent runs, on PATH: signatures
docs/adr/NNNN-*.md             decisions on the AI setup, with the options rejected
docs/ai-setup-lessons.md       what was tried on the setup and dropped
```

A repo that installs it:

```text
CLAUDE.md                      what every session needs: the repo, pointers, git, done
AGENTS.md -> CLAUDE.md         symlink for other agents, not a copy
docs/adr/[<area>/]NNNN-*.md    the repo's own decisions, numbered from 0001
.claude/settings.json          the sovalift marketplace, the plugin enabled
.claude/settings.local.json    the plugin enabled again, untracked: this installs it
.claude/caps.json              line cap per instruction file
.claude/hooks-off              hook checks this repo turns off, one name per line
.claude/harness-files          which files are the harness; hashed per review record
.claude/rules/<area>.md        rules for one area, path-scoped
.claude/steps/<name>.md        the repo's own steps for a plugin skill or agent
.claude/skills/<intent>/       a procedure only this repo has
.claude/reviews/*.json         one record per review run
```

## Where a line goes

Which kind of line goes to which home is the table in the `ai-setup` skill.

## Commits

- Subject `type(scope): what`, Conventional Commits.
- A body only for the why the diff cannot show: the reason, a behaviour
  change, an effect on data or migrations. Never the diff restated, never a
  list of files.
- `commit_msg.py` denies a `git commit` Claude runs with a bad
  type, a subject past 72 characters or ending in a period, or a body past 8
  lines. Commits typed by hand are not checked. There is no commit skill.
- Pull requests stay, even with one author: a repo's CI runs before `main`, a PR is one
  unit to revert, and it is where a review lands. Self-merged, the
  "Show" mode of [Ship/Show/Ask][ship-show-ask]. Squash merges, with the PR
  title as the commit on `main`: a repo that releases reads its version bump
  from those types, and a `pr-title` workflow checks the title. A stacked PR rebases onto `main` once its parent is squashed.

## Hooks

- Claude hooks in `plugin/hooks/`, registered in `plugin/hooks/hooks.json`.
  None names a repo's paths: a test is known by its name or folder, a
  generated file by `linguist-generated` in `.gitattributes`.

  | Hook | Checks |
  | --- | --- |
  | `session_rules.py` | hands `plugin/rules/` to every session |
  | `git_safety.py` | no `git add -A`, no commit on the default branch, no `gh pr create` without the branch's review record |
  | `wrong_tool.py` | no prettier on instruction files |
  | `commit_msg.py` | commit message shape |
  | `test_writer_sandbox.py` | the `test-writer` agent edits only tests and reads source only as signatures |
  | `caps.py` | line caps from the repo's `caps.json` |
  | `comment_shape.py` | comment and docstring shape from `style-code.md` |
  | `test_drift.py` | warns when a test's assert changes beside its source |
  | `harness_check.py` | after an edit: an instruction file passes `lint_harness.py`; a review record fits its schema and skills |

- `pending.py` logs fires and answers Claude for every hook; `edited.py`
  gives the hooks that judge an edit the file's text before and after it;
  `layout.py` tells a test from source.
- A repo turns a check off by naming it in `.claude/hooks-off`; every message
  carries its check's name.
- Tests in `plugin/hooks/tests/` (unittest, `make test`); `test_speed.py`
  holds each hook under 50 ms on a call it lets through.
- A Claude hook that denies or warns appends one JSON line to
  `review-pending.jsonl` in the git common dir; the review writes the
  branch's fires into its record. Passes are never logged.
- The instruction files and records are checked right after Claude edits
  one, so a break is fixed before the next edit.
- A check blocks only what the style rules rule out whole: a module
  docstring, an `Args:` section. Where judgement can be right, as with a three-line comment
  or docstring, it warns Claude and lets the edit through.
- A check compares the file before and after the edit, so a file that already
  breaks a rule can still be edited; only a new break, or an old one made
  worse, counts. `harness_check.py` is the exception: it reports every break
  in the file.

## Review

- `/sovalift:review` dispatches one cold, read-only agent,
  `reviewer`, once per review type, each a `review-<type>` skill it loads;
  `review/SKILL.md` lists them, and the diff's changed-line count picks
  which run. Two read for bugs and quality, one attacks
  the change, one reads rules, one ADRs, and one the tests. Mutation testing
  runs on demand on the whole repo, with the repo's own tool, never in a
  review.
- A repo adds its own checks to a review type in `.claude/steps/<type>.md`:
  what it must never break, who sends it input.
- The agent and the review skill are generic: the agent owns read-only tools, one
  severity scale (critical, major, minor, nit) and the JSON report; each
  review skill says what to check and how. What counts, and what is
  applied, the session decides at triage.
- Types merge only when the record scorecard shows they duplicate each
  other.
- `test-writer` writes a change's tests from its plan and public interface,
  never the bodies; `test_writer_sandbox.py` keeps its edits in test files.

## Review record

- The session checks each claim at its line, then applies critical and major
  findings and skips minor and nit ones. Refuted claims are skipped too, and
  every skip carries a one-line reason. Applied fixes of one round land in
  one commit; the author reads it in a diff tool and reverts what is wrong.
- Each run commits one JSON file under `.claude/reviews/`, named by its UTC
  timestamp. `plugin/skills/review/SKILL.md` holds the steps;
  `record.schema.json` beside it holds the shape, and `harness_check.py`
  checks every written record against it. `check_record.py`
  beside it checks the record against the skills: each reviewer's `checked`
  lines name its sections in order, worded as the skill words them, and
  every applied minor or nit has its reason.
- The record also holds human findings: what the author corrected during the
  build (a plan decision overruled, code that was wrong, a review fix
  rewritten), listed in the report and written without a stop; the author
  corrects them, and anything after the round, in a follow-up record with
  no reviewers.

## Compound step

- `/learn` turns one lesson into one line in its one home. Typed with a
  lesson, it places that; with no argument, at the end of every review, it
  gathers candidates from the records: a human finding seen before, a review
  fix the author reverted, a rule broken again across records. It also reads
  auto-memory for a convention the repo should hold, and moves it.
- A candidate passes only when it repeated, cost real time, is not already
  held by code, tests, docs or a rule, and applies to a kind of code. A
  lesson about one place stays a comment there. Most runs report "none".
- The author approves each line before it is written, picking it from a
  question that previews the exact line, an alternative, and skip.
- Each written line lands in the review record, marked automatic or typed.

## Measurement

Three layers, all read from real work. `/measure` gathers the built ones in
a script, then reports how each reviewer is working, with suggestions only
where the data carries them.

| Layer | Measures | Source | Status |
| --- | --- | --- | --- |
| Record | findings per run, applied and skipped, overlap between reviewers, survival, unique catches, cost, hook fires, lines learned | `.claude/reviews/` | built |
| Escaped bugs | what review missed on real work | `fix:` commits traced to the commit that introduced the bug | planned |
| Code health | whether the code gets better at all | `/audit` counts, hotspots, the repo's mutation score | planned |

[ship-show-ask]: https://martinfowler.com/articles/ship-show-ask.html
