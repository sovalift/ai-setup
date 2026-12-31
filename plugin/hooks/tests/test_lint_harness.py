import subprocess

from support import HookCase, hook_path

HOOK = "lint_harness.py"
RULES = "---\npaths:\n  - 'x/**'\n---\n\n# X\n\n## Rules\n\n- Do it.\n\n## Examples\n\nnone\n"
ADR = "# Title\n\n## Status\n\nAccepted\n\n## Context\n\n## Decision\n\n## Alternatives considered\n\n## Consequences\n"


class LintHarness(HookCase):
    def setUp(self) -> None:
        super().setUp()
        self.write(".claude/harness-files", ".claude\ndocs\n")
        self.write_caps()

    def lint(self, *files: str) -> subprocess.CompletedProcess:
        return subprocess.run([str(hook_path(HOOK)), *files], cwd=self.repo, capture_output=True, text=True)

    def test_a_well_shaped_rules_file_and_adr_pass(self):
        self.write(".claude/rules/x.md", RULES)
        self.write("docs/adr/storage/0001-a-thing.md", ADR)
        done = self.lint(".claude/rules/x.md", "docs/adr/storage/0001-a-thing.md")
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_a_rules_file_without_paths_or_sections_is_reported(self):
        self.write(".claude/rules/x.md", "# X\n\n- Do it.\n")
        done = self.lint(".claude/rules/x.md")
        self.assertEqual(done.returncode, 1)
        for message in ["no paths: header", "no '## Rules' section", "no '## Examples' section"]:
            self.assertIn(message, done.stdout)

    def test_a_three_line_rule_is_reported(self):
        self.write(".claude/rules/x.md", RULES.replace("- Do it.\n", "- Do it\n  and this\n  and that.\n"))
        self.assertIn("x.md:10: rules: bullet longer than 2 lines", self.lint(".claude/rules/x.md").stdout)

    def test_an_undefined_or_broken_adr_link_is_reported(self):
        self.write(".claude/rules/x.md", RULES.replace("- Do it.", "- Do it [ADR-0002].\n\n[ADR-0003]: nowhere.md"))
        done = self.lint(".claude/rules/x.md")
        self.assertIn("[ADR-0002] used but not defined", done.stdout)
        self.assertIn("target nowhere.md does not exist", done.stdout)

    def test_an_adr_with_a_bad_name_or_status_is_reported(self):
        self.write("docs/adr/storage/thing.md", ADR.replace("Accepted", "Proposed"))
        done = self.lint("docs/adr/storage/thing.md")
        self.assertIn("name → NNNN-<plain-english-title>.md", done.stdout)
        self.assertIn("status 'Proposed' → Accepted or Superseded by", done.stdout)

    def test_a_superseded_adr_passes(self):
        superseded = ADR.replace("Accepted", "Superseded by [ADR-0002](0002-a-thing.md)")
        self.write("docs/adr/storage/0001-a-thing.md", superseded)
        done = self.lint("docs/adr/storage/0001-a-thing.md")
        self.assertEqual((done.returncode, done.stdout), (0, ""))

    def test_a_missing_path_in_architecture_docs_is_reported(self):
        self.write("src/kept.py", "")
        self.write("docs/architecture/x.md", "Lives in `src/gone.py`, not `src/kept.py`.\n")
        out = self.lint("docs/architecture/x.md").stdout
        self.assertIn("src/gone.py does not exist", out)
        self.assertEqual(out.count("does not exist"), 1)

    def test_a_path_outside_the_repo_folders_is_not_checked(self):
        self.write("docs/architecture/x.md", "Calls `fastapi/routing.py` upstream.\n")
        self.assertEqual(self.lint("docs/architecture/x.md").stdout, "")

    def test_a_flat_adr_folder_is_linted(self):
        self.write("docs/adr/0001-a-thing.md", "# Title\n")
        self.assertIn("no '## Status' section", self.lint("docs/adr/0001-a-thing.md").stdout)

    def test_a_file_over_its_cap_is_reported(self):
        self.write("CLAUDE.md", "x\n" * 81)
        self.assertIn("cap: 81 lines, max 80", self.lint("CLAUDE.md").stdout)

    def test_a_superseded_adr_is_left_out_of_the_copy_check(self):
        # Arrange
        decision = "\n1. **We decided reviews run cold in fresh agents**, because a writer finds what it meant.\n"
        superseded = ADR.replace("Accepted", "Superseded by [ADR-0002](0002-b.md)").replace("## Decision\n", "## Decision\n" + decision)
        self.write("docs/adr/0001-a.md", superseded)
        self.write("docs/adr/0002-b.md", ADR.replace("## Decision\n", "## Decision\n" + decision))
        self.write("docs/adr/0003-c.md", ADR.replace("## Decision\n", "## Decision\n" + decision))
        self.git("add", "docs")
        # Act
        done = self.lint("docs/adr/0001-a.md", "docs/adr/0002-b.md", "docs/adr/0003-c.md")
        # Assert
        self.assertNotIn("0001-a.md", done.stdout)
        self.assertIn("docs/adr/0002-b.md:11: copies: also at docs/adr/0003-c.md", done.stdout)

    def test_pages_about_the_adrs_are_no_adrs(self):
        for name in ["README.md", "index.md", "template.md"]:
            with self.subTest(name):
                self.write(f"docs/adr/{name}", "# Decisions\n")
                self.assertEqual(self.lint(f"docs/adr/{name}").stdout, "")

    def test_a_symlink_to_an_instruction_file_is_no_copy(self):
        # Arrange
        self.write(".claude/harness-files", "CLAUDE.md\nAGENTS.md\n")
        self.write("CLAUDE.md", "Every change to the public interface is written down before the next release goes out.\n")
        (self.repo / "AGENTS.md").symlink_to("CLAUDE.md")
        self.git("add", "CLAUDE.md", "AGENTS.md")

        # Act / Assert
        self.assertEqual(self.lint("CLAUDE.md").stdout, "")
