# ai-setup

`sovalift`, a Claude Code plugin that adds guard hooks, a cold code review
and shared style rules to any repo.

## What you get

| Piece | What it does |
| --- | --- |
| Hooks | Block `git add -A`, commits on the default branch, badly shaped commit messages, and `gh pr create` before a review. Warn on long comments and on asserts changed beside their source. |
| `/sovalift:review` | Sends the branch diff to reviewers that never saw it being written, applies what matters, and commits a record of the run. |
| `/sovalift:learn` | Turns a repeated mistake into one rule, hook or test. |
| `/sovalift:measure` | Reports from the review records how each reviewer is doing. |
| `/sovalift:audit` | Reads the whole repo for complexity that keeps coming back. |
| `test-writer` agent | Writes tests from the plan and the interface, never from the code. |
| Style rules | Loaded into every session: [`plugin/rules/`](plugin/rules/). |

The hooks are strict on purpose, and the style rules are opinionated. Read
both before you install, and [turn off](#turn-a-check-off) what does not fit.

Any language works, with these limits:

- Comment checks and the changed-assert warning cover Python, JavaScript,
  TypeScript and Vue.
- A hook stops the `test-writer`'s usual ways of reading code, in Python only.
  Elsewhere it is told not to. It writes no tests inside source files, as
  Rust unit tests are.

## Requirements

- Claude Code, `git` and Python 3.10 or newer. No Python packages.
- `gh`, to open pull requests.
- Optional: `uvx`, to check review records against their schema. It downloads
  `check-jsonschema` from PyPI the first time.
- On macOS, the review needs bash 4 or newer and `sha1sum` (coreutils).
- Windows is untested.

## Before you install

- **It acts in every repo you open.** An install for yourself is user-wide,
  so the hooks and style rules apply in other people's repos too. To keep it
  to one repo, add `--scope local` to the install command in a terminal:
  `claude plugin install sovalift@sovalift --scope local`.
- **To stop it,** run `/plugin disable sovalift@sovalift`. Single checks are
  [turned off per repo](#turn-a-check-off).
- **The hooks are reminders for Claude, not a security boundary.** A command
  written another way can get past them, and a hook that crashes, as on
  Python 3.8, lets the command through.
- **They keep a log.** Each block or warning adds a line to
  `.git/review-pending.jsonl` in that repo. Nothing is sent anywhere.

## Install

For yourself, inside Claude Code:

```text
/plugin marketplace add sovalift/ai-setup
/plugin install sovalift@sovalift
```

For everyone who works in a repo, commit this to `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "sovalift": {
      "source": { "source": "github", "repo": "sovalift/ai-setup" }
    }
  },
  "enabledPlugins": { "sovalift@sovalift": true }
}
```

Each person then runs the two commands above once, or repeats the
`enabledPlugins` entry in an untracked `.claude/settings.local.json`.

Hooks run on your machine and there are no
versioned releases, so `"autoUpdate": true` beside `source` runs every new
commit here unseen. Leave it out unless you trust that, or use a fork.

## Set up a repo

All optional. A repo adds only what is its own:

| File | What it holds |
| --- | --- |
| `.claude/harness-files` | Git pathspecs of the instruction files, one per line. Turns on their linting. |
| `.claude/caps.json` | Line cap per instruction file. [This repo's](.claude/caps.json) is an example. |
| `.claude/rules/<area>.md` | Rules for one area of the code. |
| `.claude/steps/<skill or agent>.md` | The repo's own steps for a plugin skill or agent, such as extra review checks. In `review-rules.md`, number them `1. **Title.** what to check`. |
| `docs/adr/` | The repo's decisions, which the review checks a diff against. |

Listing `docs` or `docs/adr` in `harness-files` holds every ADR to this
plugin's shape: a `NNNN-title.md` name, the status `Accepted` or `Superseded
by`, and the sections Status, Context, Decision, Alternatives considered and
Consequences. Leave the folder out if yours look different.

Review records land in `.claude/reviews/`; commit them. The hook that guards
`gh pr create` looks for a tracked record, so a repo that ignores `.claude/` has to un-ignore
`.claude/reviews/`.

### Turn a check off

Every hook message names its check in brackets. List the ones a repo does not
want in `.claude/hooks-off`, one per line:

```text
message-shape
module-docstring
```

| Check | What it stops |
| --- | --- |
| `add-all` | `git add -A`, `--all`, `.`, `*` |
| `commit-on-main` | A commit on the default branch |
| `pr-without-review` | `gh pr create` without a review record |
| `message-shape` | A commit message that is not `type(scope): what`, such as `PROJ-12: add retry`; a subject past 72 characters or ending in a period; a body past 8 lines |
| `module-docstring` | A new docstring at the top of a Python file |
| `docstring-sections` | `Args:`, `Returns:` and the like in a Python docstring |
| `long-comment` | Warns on a comment past two lines |
| `assert-changed` | Warns when an assert changes beside its source |
| `prettier-on-instructions` | `prettier --write` run on instruction files by path |
| `over-cap` | An instruction file past its line cap |
| `lint`, `record` | An instruction file or review record that fails its checks |
| `test-writer-outside-tests`, `test-writer-reads-source` | The `test-writer` leaving its tests |

The style rules cannot be turned off one by one; a line in the repo's
`CLAUDE.md` that says otherwise wins.

## Read more

- [What each piece is](docs/standard.md)
- [Why it is built this way](docs/adr/)
- [What was tried and dropped](docs/ai-setup-lessons.md)

## Work on the plugin

`make test` runs the hook tests and `make lint` checks the instruction files.
To try a local copy in another repo:

```sh
claude --plugin-dir /path/to/ai-setup/plugin
```

## License

[MIT](LICENSE)
