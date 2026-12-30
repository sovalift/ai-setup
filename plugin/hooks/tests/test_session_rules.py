import json
import subprocess

from support import HookCase, hook_path


class SessionRules(HookCase):
    def test_every_plugin_rules_file_reaches_the_session(self):
        # Act
        done = subprocess.run([str(hook_path("session_rules.py"))], cwd=self.repo, capture_output=True, text=True)

        # Assert
        context = json.loads(done.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("# Style\n", context)
        self.assertIn("# Style in code\n", context)
