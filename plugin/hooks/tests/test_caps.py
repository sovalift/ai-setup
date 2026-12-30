import subprocess

from support import HookCase, edit, hook_path, write

HOOK = "caps.py"
CAP = 80  # /CLAUDE.md in the caps HookCase writes


def lines(count: int) -> str:
    return "".join(f"line {number}\n" for number in range(count))


class Caps(HookCase):
    def setUp(self) -> None:
        super().setUp()
        self.write_caps()

    def test_a_write_past_the_cap_is_denied_and_logged(self):
        # Act
        outcome = self.run_hook(HOOK, write(self.repo / "CLAUDE.md", lines(CAP + 1)))

        # Assert
        self.assertEqual(outcome, "deny")
        self.assertEqual(self.fired(), ["over-cap"])

    def test_a_write_at_the_cap_passes(self):
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "CLAUDE.md", lines(CAP))), "allow")

    def test_an_edit_adding_lines_past_the_cap_is_denied(self):
        path = self.write("CLAUDE.md", lines(CAP))
        self.assertEqual(self.run_hook(HOOK, edit(path, "line 0\n", "line 0\nmore\n")), "deny")

    def test_a_file_over_its_cap_may_still_shrink(self):
        path = self.write("CLAUDE.md", lines(CAP + 5))
        self.assertEqual(self.run_hook(HOOK, edit(path, "line 0\nline 1\n", "line 0\n")), "allow")

    def test_a_file_with_no_cap_passes(self):
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "notes.md", lines(500))), "allow")

    def test_check_reports_a_file_over_its_cap(self):
        # Arrange
        path = self.write("CLAUDE.md", lines(CAP + 1))

        # Act
        done = subprocess.run([str(hook_path(HOOK)), "--check", str(path)], cwd=self.repo, capture_output=True, text=True)

        # Assert
        self.assertEqual(done.returncode, 1)
        self.assertIn(f"cap: {CAP + 1} lines, max {CAP}", done.stdout)

    def test_a_repo_without_caps_passes(self):
        (self.repo / ".claude/caps.json").unlink()
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "CLAUDE.md", lines(CAP + 1))), "allow")

    def test_a_file_in_another_repo_meets_that_repo_caps(self):
        # Arrange
        self.write("sibling/.claude/caps.json", '{"caps": [{"pattern": "/CLAUDE\\\\.md$", "max": 3}]}\n')

        # Act
        outcome = self.run_hook(HOOK, write(self.repo / "sibling/CLAUDE.md", lines(4)))

        # Assert
        self.assertEqual(outcome, "deny")
