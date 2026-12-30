import json
import os
import subprocess

from support import HookCase, hook_path


class Pending(HookCase):
    def test_learn_logs_a_learned_line(self):
        # Act
        subprocess.run(
            [str(hook_path("pending.py")), "learn", "auto", "added", ".claude/rules/x.md"],
            cwd=self.repo,
            env={**os.environ, "REVIEW_PENDING_LOG": str(self.log)},
            check=True,
        )

        # Assert
        event = json.loads(self.log.read_text())
        self.assertEqual(event, {"kind": "learn", "branch": "feat/x", "trigger": "auto", "change": "added", "home": ".claude/rules/x.md"})
