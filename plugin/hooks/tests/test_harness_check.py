import json
import os
from pathlib import Path
from unittest.mock import patch

from support import HookCase, edit

HOOK = "harness_check.py"
RULES = "---\npaths:\n  - 'x/**'\n---\n\n# X\n\n## Rules\n\n- Do it.\n\n## Examples\n\nnone\n"
RECORD = ".claude/reviews/2026-01-01T0000-feat-x.json"


class HarnessCheck(HookCase):
    def setUp(self) -> None:
        super().setUp()
        self.write(".claude/harness-files", ".claude\n")
        self.git("add", ".")

    def written(self, name: str, text: str) -> str:
        path = self.write(name, text)
        return self.run_hook(HOOK, edit(path, "", ""))

    def test_an_edited_rules_file_that_fails_the_lint_is_reported(self):
        self.assertEqual(self.written(".claude/rules/x.md", "# X\n\n- Do it.\n"), "block")
        self.assertEqual(self.fired(), ["lint"])

    def test_a_well_shaped_rules_file_passes(self):
        self.assertEqual(self.written(".claude/rules/x.md", RULES), "allow")

    def test_a_markdown_file_outside_the_harness_is_never_linted(self):
        self.assertEqual(self.written("notes/x.md", "# X\n\nSee [ADR-0009].\n"), "allow")

    def test_a_record_whose_checked_lines_miss_the_skill_is_reported(self):
        record = '{"checked": {"review-adr": ["1. Wrong section: nothing"]}, "findings": []}\n'
        self.assertEqual(self.written(RECORD, record), "block")
        self.assertEqual(self.fired(), ["record"])

    def test_a_record_that_is_no_record_is_reported(self):
        self.assertEqual(self.written(RECORD, '{"findings": []}\n'), "block")

    def test_other_json_passes(self):
        self.assertEqual(self.written("x.json", "{}\n"), "allow")

    def test_a_missing_or_spaced_file_does_not_stop_the_lint(self):
        # Arrange
        self.write(".claude/rules/my file.md", RULES)
        self.write(".claude/rules/gone.md", RULES.replace("Do it", "Do that"))
        self.git("add", ".")
        (self.repo / ".claude/rules/gone.md").unlink()

        # Act
        outcome = self.written(".claude/rules/x.md", "# X\n\n- Do it.\n")

        # Assert
        self.assertEqual(outcome, "block")
        self.assertEqual(self.fired(), ["lint"])

    def example_record(self) -> str:
        text = (Path(__file__).resolve().parents[2] / "skills/review/record.md").read_text()
        return text.split("```json\n")[1].split("```")[0]

    def test_the_documented_record_passes(self):
        self.assertEqual(self.written(RECORD, self.example_record()), "allow")

    def test_a_validator_that_cannot_be_fetched_blocks_nothing(self):
        # Arrange: a uvx that fails as it does with no network
        uvx = self.write("bin/uvx", "#!/bin/sh\necho 'No solution found' >&2\nexit 1\n")
        uvx.chmod(0o755)

        # Act
        with patch.dict(os.environ, {"PATH": f"{uvx.parent}:{os.environ['PATH']}"}):
            outcome = self.written(RECORD, self.example_record())

        # Assert
        self.assertEqual(outcome, "allow")

    def test_a_record_with_a_checked_line_missing_is_reported(self):
        record = json.loads(self.example_record())
        record["checked"]["review-break-it"].pop()
        self.assertEqual(self.written(RECORD, json.dumps(record)), "block")

    def test_a_harness_list_with_only_comments_lints_nothing(self):
        self.write(".claude/harness-files", "# nothing yet\n")
        self.assertEqual(self.written("notes/x.md", "# X\n\nSee [ADR-0009].\n"), "allow")

    def test_what_the_schema_rejects_is_reported(self):
        # Arrange: a uvx whose validator finds one error
        errors = '{"status": "fail", "errors": [{"path": "$", "message": "date is required"}]}'
        uvx = self.write("bin/uvx", f"#!/bin/sh\necho '{errors}'\nexit 1\n")
        uvx.chmod(0o755)

        # Act
        with patch.dict(os.environ, {"PATH": f"{uvx.parent}:{os.environ['PATH']}"}):
            outcome = self.written(RECORD, self.example_record())

        # Assert
        self.assertEqual(outcome, "block")

    def test_a_finding_under_an_unknown_section_or_applied_with_no_reason_is_reported(self):
        for change in [{"section": "9. Elsewhere"}, {"severity": "minor"}]:
            with self.subTest(change):
                record = json.loads(self.example_record())
                record["findings"][0] |= change
                self.assertEqual(self.written(RECORD, json.dumps(record)), "block")

    def test_a_repos_own_review_sections_come_first(self):
        # Arrange
        self.write(".claude/steps/review-rules.md", "1. **Migrations.** Each can be undone.\n")
        record = json.loads(self.example_record()) | {"findings": []}
        own = ["1. Migrations: nothing", "2. Instruction files: nothing", "3. Every other rules file: nothing"]

        for lines, expected in [(own, "allow"), (["1. The repo's own checks: nothing", *own[1:]], "block")]:
            with self.subTest(lines[0]):
                # Act / Assert
                self.assertEqual(self.written(RECORD, json.dumps(record | {"checked": {"review-rules": lines}})), expected)
