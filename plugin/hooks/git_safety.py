#!/usr/bin/env python3
"""Blocks git moves that skip a safeguard: staging everything, committing on
the default branch, opening a PR the branch's review record does not cover."""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from pending import block, default_branch, git
from shell import commands_by_folder, git_call, resolved, without_heredocs

HOOK = "git_safety.py"
EVERYTHING = re.compile(r"(?:^|\s)(?:-[a-zA-Z]*A[a-zA-Z]*|--all|\.\.?/?|(?:\./)?\*|:/)(?:\s|$)")
CREATES_BRANCH = {"-c", "-C", "--create", "--force-create", "-b", "-B", "--orphan"}


def branch_of(directory: str) -> str:
    return git(directory, "branch", "--show-current")


def checkout_of(directory: str) -> str:
    # a detached worktree falls back to the project, which is on a branch
    return directory if branch_of(directory) else os.environ.get("CLAUDE_PROJECT_DIR", ".")


def flag_value(words: list[str], *names: str) -> str | None:
    for index, word in enumerate(words):
        for name in names:
            if word == name and index + 1 < len(words):
                return words[index + 1]
            if name.startswith("--") and word.startswith(f"{name}="):
                return word.split("=", 1)[1]
    return None


def main_checkout(directory: str) -> Path:
    """The checkout a worktree belongs to: siblings sit beside it, not beside
    `.claude/worktrees/<name>`."""
    common = git(directory, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return Path(common).parent if common else Path(directory).resolve()


def repo_name(checkout: Path) -> str:
    origin = git(str(checkout), "remote", "get-url", "origin")
    return origin.rstrip("/").split("/")[-1].removesuffix(".git") if origin else checkout.name


def repo_checkout(directory: str, repo: str) -> str | None:
    """Where `-R owner/name`'s branches and records live: this checkout when it
    is that repo, else the checkout by that name beside it. None: no such one."""
    name = repo.rstrip("/").split("/")[-1].removesuffix(".git")
    main = main_checkout(directory)
    if repo_name(main) == name:
        return directory
    sibling = main.parent / name
    return str(sibling) if (sibling / ".git").exists() else None


def check_add(directory: str, paths: list[str]) -> None:
    if EVERYTHING.search(" " + " ".join(paths) + " "):
        block(HOOK, "add-all", "stage explicit paths, never 'git add -A', '--all', '.', '*' or ':/'", directory)


def top_level(directory: str) -> str:
    return git(directory, "rev-parse", "--show-toplevel") or directory


def created_branch(args: list[str]) -> str | None:
    for index, word in enumerate(args[:-1]):
        # `-b`, or the last of joined letters as in `-qb`
        if word in CREATES_BRANCH or re.fullmatch(r"-[a-zA-Z]*[cCbB]", word):
            return args[index + 1]
    return flag_value(args, *CREATES_BRANCH)


def branch_after(directory: str, args: list[str]) -> str | None:
    """Where `git switch` or `git checkout` leaves the checkout; None when it
    moves to no branch, as a file checkout does."""
    created = created_branch(args)
    if created:
        return created
    if "--detach" in args or "-d" in args:
        return "HEAD"
    names = [word for word in args[1:] if word == "-" or not word.startswith("-")]
    if len(names) != 1 or "--" in args:
        return None
    if names[0] == "-":
        return git(directory, "rev-parse", "--abbrev-ref", "@{-1}") or "-"
    is_file = args[0] == "checkout" and not git(directory, "branch", "--list", names[0]) and git(directory, "ls-files", names[0])
    # a name git does not know yet may be a branch the same command creates
    return None if is_file else names[0]


def check_commit(directory: str, switched_to: str | None) -> None:
    # no branch: detached, or a folder the same command creates; neither is the default branch
    branch = switched_to or branch_of(directory)
    # a repo's first commit has no branch to come from
    has_commits = git(directory, "rev-parse", "--verify", "--quiet", "HEAD")
    if has_commits and branch == default_branch(directory):
        block(HOOK, "commit-on-main", f"never commit to {branch}; create a branch first", directory)


def check_pr_has_record(directory: str, words: list[str], switched: dict[str, str]) -> None:
    repo = flag_value(words, "-R", "--repo")
    if repo:
        target = repo_checkout(directory, repo)
        if target is None:
            block(HOOK, "pr-without-review", f"no checkout of {repo} beside this one; open the PR from inside it", directory)
        directory = target or directory
    directory = checkout_of(directory)
    head = flag_value(words, "-H", "--head") or switched.get(top_level(directory)) or branch_of(directory)
    # a fork's head is `owner:branch`
    branch = head.split(":")[-1].replace("/", "-")
    # anchored on the timestamp, so `login` never takes `feat-login`'s record
    record = f":/.claude/reviews/[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]T[0-9][0-9][0-9][0-9]-{branch}.json"
    if not git(directory, "ls-files", record):
        block(HOOK, "pr-without-review", f"run /sovalift:review before opening a PR; no record for {branch}", directory)


def check_git(directory: str, words: list[str], switched: dict[str, str]) -> None:
    folders, args = git_call(words)
    for folder in folders:
        directory = resolved(directory, folder)
    subcommand = args[0] if args else ""
    if subcommand in ("add", "stage"):
        check_add(directory, args[1:])
    elif subcommand == "commit":
        check_commit(directory, switched.get(top_level(directory)))
    elif subcommand in ("switch", "checkout"):
        branch = branch_after(directory, args)
        if branch:
            switched[top_level(directory)] = branch


def main() -> None:
    command = json.load(sys.stdin).get("tool_input", {}).get("command", "")
    if "git" not in command and "gh" not in command:
        return
    # the hook runs before the command: a branch it switches to is not checked out yet
    switched: dict[str, str] = {}
    for directory, words in commands_by_folder(without_heredocs(command)[0], "."):
        if words[0] == "git":
            check_git(directory, words, switched)
        elif words[:2] == ["gh", "pr"] and words[2:3] in (["create"], ["new"]):
            check_pr_has_record(directory, words, switched)


if __name__ == "__main__":
    main()
