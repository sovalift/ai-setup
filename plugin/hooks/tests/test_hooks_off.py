from support import HookCase, bash, edit, write


class HooksOff(HookCase):
    def test_a_named_check_is_off_and_the_others_stay(self):
        # Arrange
        self.write(".claude/hooks-off", "# not our style\nmessage-shape\nadd-all\n\nmodule-docstring\nlong-comment\nlint\n")
        self.write(".claude/harness-files", ".claude\n")
        module = self.repo / "x.py"
        rules = self.write(".claude/rules/x.md", "# X\n")

        # Act / Assert
        self.assertEqual(self.run_hook("commit_msg.py", bash("git commit -m 'did stuff'")), "allow")
        self.assertEqual(self.run_hook("git_safety.py", bash("git add -A")), "allow")
        self.assertEqual(self.run_hook("comment_shape.py", write(module, '"""Module."""\n# a\n# b\n# c\n')), "allow")
        self.assertEqual(self.run_hook("harness_check.py", edit(rules, "", "")), "allow")
        self.assertEqual(self.fired(), [])
        sections = 'def f(a):\n    """Do.\n\n    Args:\n        a: thing\n    """\n'
        self.assertEqual(self.run_hook("comment_shape.py", write(module, sections)), "deny")
        self.assertEqual(self.run_hook("git_safety.py", bash("gh pr create --fill")), "block")
