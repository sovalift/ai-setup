import json
import re
import unittest

from support import HOOKS

BASH = {"git_safety.py", "wrong_tool.py", "commit_msg.py", "test_writer_sandbox.py"}
EDITS = {"caps.py", "comment_shape.py", "test_drift.py", "test_writer_sandbox.py"}
RUNS_BEFORE = {"Bash": BASH, "Edit": EDITS, "Write": EDITS, "MultiEdit": EDITS, "Read": {"test_writer_sandbox.py"}, "Grep": {"test_writer_sandbox.py"}}
RUNS_AFTER = {"Bash": set(), "Edit": {"harness_check.py"}, "Write": {"harness_check.py"}, "MultiEdit": {"harness_check.py"}}


class Registration(unittest.TestCase):
    """A hook missing from hooks.json never runs, and its own tests still pass."""

    def hooks_for(self, event: str, tool: str) -> set[str]:
        entries = json.loads((HOOKS / "hooks.json").read_text())["hooks"][event]
        matching = [entry for entry in entries if re.fullmatch(entry.get("matcher", ".*"), tool)]
        return {hook["command"].rsplit("/", 1)[1] for entry in matching for hook in entry["hooks"]}

    def test_each_tool_runs_its_hooks(self):
        for event, expected in {"PreToolUse": RUNS_BEFORE, "PostToolUse": RUNS_AFTER}.items():
            for tool, hooks in expected.items():
                with self.subTest(event=event, tool=tool):
                    self.assertEqual(self.hooks_for(event, tool), hooks)

    def test_a_session_starts_with_the_style_rules(self):
        self.assertEqual(self.hooks_for("SessionStart", "startup"), {"session_rules.py"})

    def test_each_registered_hook_can_run(self):
        for name in {*BASH, *EDITS, "harness_check.py", "session_rules.py"}:
            with self.subTest(name):
                self.assertTrue((HOOKS / name).stat().st_mode & 0o100)
