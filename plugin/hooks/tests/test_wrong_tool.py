from support import HookCase, bash

HOOK = "wrong_tool.py"


class WrongTool(HookCase):
    def test_prettier_on_instruction_files_is_blocked(self):
        for command in [
            "npx prettier --write .claude/rules/x.md",
            "prettier -w docs/adr/storage/0001-x.md",
            "cd web && pnpm exec prettier --write ../.claude/rules/x.md",
            "npx prettier@3 --write .claude/rules/x.md",
            "web/node_modules/.bin/prettier --write .claude/standard.md",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_prettier_named_in_text_passes(self):
        command = "python3 - <<'EOF'\nprint('no prettier on instruction files, see .claude/rules')\nEOF"
        self.assertEqual(self.run_hook(HOOK, bash(command)), "allow")

    def test_prettier_on_code_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("npx prettier --write web/app/x.ts")), "allow")

    def test_prettier_told_to_skip_an_instruction_file_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("npx prettier --write . '!**/CLAUDE.md'")), "allow")

    def test_prettier_that_only_checks_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("npx prettier --check docs/adr/")), "allow")

    def test_prettier_on_a_root_instruction_file_is_blocked(self):
        for command in ["prettier --write CLAUDE.md", "npx -y prettier -w web/AGENTS.md"]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")
