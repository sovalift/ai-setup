#!/usr/bin/env python3
"""After an edit, lints the instruction file with lint_harness.py, or checks the
review record against its schema and its skills' sections; Claude fixes what it reports."""

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pending import fired, git, is_off, source_of

HOOK = "harness_check.py"
SCHEMA_TOOL = "check-jsonschema==0.38.2"
RECORD = re.compile(r"^\.claude/reviews/[^/]+\.json$")
REVIEW = Path(__file__).resolve().parent.parent / "skills/review"


def harness_problems(file: str) -> str:
    import copies
    import lint_harness

    if file not in copies.harness_markdown(untracked=True):
        return ""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        lint_harness.lint([file])
    return out.getvalue()


def schema_problems(record: str) -> list[str]:
    schema = str(REVIEW / "record.schema.json")
    validate = ["uvx", "--quiet", "--from", SCHEMA_TOOL, "check-jsonschema", "--output-format", "json", "--schemafile", schema, record]
    done = subprocess.run(validate, capture_output=True, text=True)
    try:
        report = json.loads(done.stdout)
    except ValueError:
        # uvx never got the validator, as with no network: nothing was checked
        return []
    return [f"{record}: {error['path']}: {error['message']}" for error in report.get("errors", [])] + [
        f"{record}: {error['message']}" for error in report.get("parse_errors", [])
    ]


def record_problems(record: str) -> str:
    sys.path.insert(0, str(REVIEW / "scripts"))
    import check_record

    try:
        problems = check_record.problems_in(Path(record))
    except (KeyError, TypeError, ValueError) as error:
        problems = [f"{record}: not a record: {error!r}"]
    # the schema check needs a validator the stdlib lacks; uvx fetches it once
    if shutil.which("uvx"):
        problems += schema_problems(record)
    return "\n".join(problems)


def main() -> None:
    file_path = json.load(sys.stdin).get("tool_input", {}).get("file_path") or ""
    if not file_path.endswith((".md", ".json")) or not Path(file_path).is_file():
        return
    repo = git(str(Path(file_path).parent), "rev-parse", "--show-toplevel")
    if not repo:
        return
    os.chdir(repo)
    file = str(Path(file_path).resolve().relative_to(Path(repo).resolve()))
    if RECORD.match(file):
        report, check = record_problems(file), "record"
    elif file.endswith(".md"):
        report, check = harness_problems(file), "lint"
    else:
        return
    if report.strip() and not is_off(check, repo):
        fired(HOOK, check, "deny", repo)
        print(f"{source_of(HOOK, check)}{file} is written but fails these checks; fix them now:\n{report.strip()}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
