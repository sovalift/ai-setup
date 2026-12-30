"""Shared by the hooks that judge an edit: a file's text before and after an Edit,
MultiEdit or Write, read before the tool runs."""

from pathlib import Path


def before(file_path: str) -> str:
    return Path(file_path).read_text(errors="replace") if Path(file_path).is_file() else ""


def after(current: str, given: dict) -> str:
    if given.get("content") is not None:
        return given["content"]
    text = current
    for edit in given.get("edits") or [given]:
        old, new = edit.get("old_string") or "", edit.get("new_string") or ""
        if not old:
            text = new
        else:
            text = text.replace(old, new) if edit.get("replace_all") else text.replace(old, new, 1)
    return text
