from support import HookCase, edit, write

HOOK = "comment_shape.py"


class CommentShape(HookCase):
    def test_a_new_module_docstring_is_denied(self):
        payload = write(self.repo / "x.py", '"""Module."""\nimport os\n')
        self.assertEqual(self.run_hook(HOOK, payload), "deny")
        self.assertEqual(self.fired(), ["module-docstring"])

    def test_an_old_module_docstring_does_not_block_an_edit(self):
        path = self.write("x.py", '"""Module."""\nimport os\n')
        self.assertEqual(self.run_hook(HOOK, edit(path, "import os", "import sys")), "allow")

    def test_a_hook_may_open_with_a_docstring_but_not_gain_sections(self):
        hook = self.repo / ".claude/hooks/x.py"
        self.assertEqual(self.run_hook(HOOK, write(hook, '"""Checks x."""\nimport os\n')), "allow")
        sections = '"""Checks x."""\ndef f(a):\n    """Do.\n\n    Args:\n        a: thing\n    """\n'
        self.assertEqual(self.run_hook(HOOK, write(hook, sections)), "deny")

    def test_a_docstring_section_header_is_denied(self):
        text = 'def f(a):\n    """Do.\n\n    Args:\n        a: thing\n    """\n'
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "x.py", text)), "deny")

    def test_a_third_comment_line_warns(self):
        payload = write(self.repo / "x.py", "# one\n# two\n# three\nx = 1\n")
        self.assertEqual(self.run_hook(HOOK, payload), "warn")
        self.assertEqual(self.fired(), ["long-comment"])

    def test_two_comment_lines_pass(self):
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "x.py", "# one\n# two\nx = 1\n")), "allow")

    def test_a_third_docstring_line_warns(self):
        text = 'def f():\n    """One.\n    Two.\n    Three.\n    """\n'
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "x.py", text)), "warn")

    def test_typescript_line_and_block_comments_count(self):
        for text in ["// a\n// b\n// c\nconst x = 1\n", "/*\n a\n b\n*/\nconst x = 1\n"]:
            with self.subTest(text):
                self.assertEqual(self.run_hook(HOOK, write(self.repo / "x.ts", text)), "warn")

    def test_generated_files_and_other_files_are_skipped(self):
        text = "// a\n// b\n// c\n"
        self.write(".gitattributes", "api/generated.ts linguist-generated\n")
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "api/generated.ts", text)), "allow")
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "notes.md", text)), "allow")

    def test_an_alembic_migration_may_open_with_its_docstring(self):
        text = '"""add a table\n\nRevision ID: abc\nRevises: def\nCreate Date: 2026-01-01\n"""\nrevision = "abc"\ndown_revision = "def"\n'
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "migrations/versions/abc.py", text)), "allow")

    def test_a_component_file_is_checked(self):
        path = self.write("Button.tsx", "const a = 1\n")
        self.assertEqual(self.run_hook(HOOK, write(path, "// one\n// two\n// three\nconst a = 1\n")), "warn")

    def test_a_file_marked_generated_with_a_value_is_skipped(self):
        self.write(".gitattributes", "api/client.py linguist-generated=true\n")
        self.assertEqual(self.run_hook(HOOK, write(self.repo / "api/client.py", '"""Module."""\n')), "allow")

    def test_every_other_checked_file_type_warns(self):
        script = "// a\n// b\n// c\n"
        for name, text in {"x.js": script, "x.vue": "<!--\n a\n b\n-->\n", "x.css": "/*\n a\n b\n*/\n", "x.scss": script}.items():
            with self.subTest(name):
                self.assertEqual(self.run_hook(HOOK, write(self.repo / name, text)), "warn")

    def test_every_edit_of_a_call_counts(self):
        # Arrange
        path = self.write("x.py", "a = 1\nb = 1\n")
        edits = [{"old_string": "a = 1", "new_string": "a = 2"}, {"old_string": "b = 1", "new_string": "# 1\n# 2\n# 3\nb = 1"}]
        several = {"tool_name": "MultiEdit", "tool_input": {"file_path": str(path), "edits": edits}}

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, several), "warn")

    def test_replace_all_changes_every_place(self):
        # Arrange: one comment of two lines becomes too long only at its second place
        path = self.write("x.py", "x = 1  # tag\ny = 1\n# one\n# tag\n")
        payload = edit(path, "# tag", "# a\n# b")
        payload["tool_input"]["replace_all"] = True

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, payload), "warn")
