#!/usr/bin/env python3
"""Shared by the hooks: logs a fire for the branch's next review record and answers
Claude (block, deny, warn). /learn runs it: pending.py learn <trigger> <change> <home>."""

import json
import os
import sys


def git(directory: str, *args: str) -> str:
    # imported here: hooks import this module on every call, and most never fire
    import subprocess

    done = subprocess.run(["git", "-C", directory, *args], capture_output=True, text=True)
    return done.stdout.strip()


def branch_base(directory: str) -> str:
    """The ref a branch is compared with; a clone may hold the default branch only as origin's."""
    branch = default_branch(directory)
    return branch if git(directory, "rev-parse", "--verify", "--quiet", branch) else f"origin/{branch}"


def default_branch(directory: str) -> str:
    # a clone knows origin's default; a repo that was never cloned may not
    origin_head = git(directory, "symbolic-ref", "--short", "refs/remotes/origin/HEAD")
    if origin_head:
        return origin_head.removeprefix("origin/")
    has_only_master = not git(directory, "branch", "--list", "main") and git(directory, "branch", "--list", "master")
    return "master" if has_only_master else "main"


def folder_of(path: str) -> str:
    while not os.path.isdir(path):
        path = os.path.dirname(path) or "."
    return path


def in_repo(path: str) -> str:
    """The path from its repo's root: a folder above the repo named `test` makes no file a test."""
    if not os.path.isabs(path):
        return path
    root = git(folder_of(path), "rev-parse", "--show-toplevel")
    inside = os.path.relpath(os.path.realpath(path), os.path.realpath(root)) if root else ".."
    return path if inside.startswith("..") else inside


def is_off(check: str, path: str) -> bool:
    """A repo turns a check off by naming it in `.claude/hooks-off`, one a line."""
    listed = os.path.join(git(folder_of(path), "rev-parse", "--show-toplevel"), ".claude/hooks-off")
    if not os.path.isfile(listed):
        return False
    with open(listed) as names:
        return check in [name.strip() for name in names]


def source_of(hook: str, check: str) -> str:
    return f"sovalift hooks/{hook} ({check}): "


def log(event: dict, path: str = ".") -> None:
    """Appends one event for the branch's next review record; the review skill's
    fold_pending.py reads it. REVIEW_PENDING_LOG keeps a hand-run hook out of a real record."""
    directory = folder_of(path)
    branch = git(directory, "branch", "--show-current")
    if not branch:
        return
    # the common git dir: one file for every worktree, never tracked
    common = git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir")
    target = os.environ.get("REVIEW_PENDING_LOG") or f"{common}/review-pending.jsonl"
    with open(target, "a") as pending:
        pending.write(json.dumps({"kind": event.pop("kind"), "branch": branch, **event}) + "\n")


def fired(hook: str, check: str, action: str, path: str = ".", detail: str = "") -> None:
    event = {"kind": "hook", "hook": hook, "check": check, "action": action}
    log(event | ({"detail": detail} if detail else {}), path)


def block(hook: str, check: str, message: str, path: str = ".") -> None:
    if is_off(check, path):
        return
    fired(hook, check, "deny", path)
    print(f"Blocked by {source_of(hook, check)}{message}", file=sys.stderr)
    sys.exit(2)


def deny(hook: str, check: str, reason: str, path: str = ".") -> None:
    if is_off(check, path):
        return
    fired(hook, check, "deny", path)
    message = f"Blocked by {source_of(hook, check)}{reason}"
    decision = {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": message}
    print(json.dumps({"hookSpecificOutput": decision}))
    sys.exit(0)


def warn(hook: str, check: str, context: str, path: str = ".", detail: str = "") -> None:
    if is_off(check, path):
        return
    fired(hook, check, "warn", path, detail)
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": source_of(hook, check) + context}}))
    sys.exit(0)


def main() -> None:
    kind, trigger, change, home = sys.argv[1:5]
    if kind == "learn":
        log({"kind": "learn", "trigger": trigger, "change": change, "home": home})


if __name__ == "__main__":
    main()
