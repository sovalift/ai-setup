# ADR-0002: A check that needs no judgement is a hook, and every line has one home

## Status

Accepted

## Context

The agent follows an instruction most of the time and a hook every time.
Instructions cost context in every session they load in, and a long
always-loaded file gets skimmed. Two copies of one rule drift apart, and the
agent follows whichever it read last.

## Decision

1. **We decided a check that can run without judgement is a hook or a linter,
   never a rule**, because a hook runs every time, costs no context, and
   needs no reminder. A rule is for what only a reader can judge.
2. **We decided a hook's message names the broken rule and the fix, and a
   judgement call warns instead of blocking**, because the agent then
   repairs the break on the spot, and a false block teaches working around
   the hook.
3. **We decided every line has one home, and the others link it**, because a
   copy drifts. The table in the `ai-setup` skill names the homes.
4. **We decided instructions load by scope: `CLAUDE.md` and the plugin's
   style rules every session, a rules file only with the files its paths match, a skill only
   when invoked**, because context is the scarce resource.
5. **We decided each instruction file has a line cap**, because growth is
   then a prompt to look for a second topic, a copy, or a why that belongs
   elsewhere.

## Alternatives considered

- **A rule for a mechanical check.** Rejected: followed most of the time,
  and it costs context every session.
- **One long always-loaded instruction file.** Rejected: it gets skimmed and
  ignored.
- **Blocking every judgement call.** Rejected: false blocks teach
  workarounds.
- **Repeating a key rule where it matters.** Rejected: the copies drift; a
  word-for-word copy fails the harness lint.

## Consequences

- A rule broken twice is first a question of whether a hook can catch it.
- Hooks are code to own: one concern per file, stdlib Python, a test per
  check and a speed budget.
- Old breaks are cleanup, not a gate: a hook checks what an edit touches.
- A cap reached is split by topic, never met by compressing a rule.
