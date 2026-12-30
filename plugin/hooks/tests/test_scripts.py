import json
import os
import subprocess
from pathlib import Path
from unittest.mock import patch

from support import HOOKS, HookCase

PLUGIN = HOOKS.parent
FOLD = PLUGIN / "skills/review/scripts/fold_pending.py"
SCORES = PLUGIN / "skills/measure/scripts/record_scores.py"
HASH = PLUGIN / "skills/review/scripts/harness-hash.sh"
SIGNATURES = PLUGIN / "bin/signatures"
RECORD = ".claude/reviews/2026-01-01T0000-feat-x.json"
LONG_AGO = {"GIT_AUTHOR_DATE": "2026-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2026-01-01T00:00:00Z"}


class ScriptCase(HookCase):
    def run_script(self, *command: str | Path) -> str:
        done = subprocess.run([str(word) for word in command], cwd=self.repo, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout


class FoldPending(ScriptCase):
    def test_a_branchs_fires_join_the_record_and_other_branches_keep_theirs(self):
        # Arrange
        fire = {"kind": "hook", "hook": "h.py", "check": "c", "action": "deny"}
        learned = {"kind": "learn", "trigger": "auto", "change": "added", "home": "CLAUDE.md"}
        events = [fire | {"branch": "feat/x"}, fire | {"branch": "main"}, learned | {"branch": "feat/x"}, fire | {"branch": "feat/y"}]
        log = self.write(".git/review-pending.jsonl", "".join(json.dumps(event) + "\n" for event in events))
        held = {"hook": "h.py", "check": "c", "action": "deny", "times": 1}
        record = self.write("record.json", json.dumps({"branch": "feat/x", "hooks": [held]}))

        # Act
        self.run_script("python3", FOLD, record)

        # Assert
        folded = json.loads(record.read_text())
        self.assertEqual(folded["hooks"], [held | {"times": 3}])
        self.assertEqual(folded["learn"], [{"trigger": "auto", "change": "added", "home": "CLAUDE.md"}])
        self.assertEqual([json.loads(line)["branch"] for line in log.read_text().splitlines()], ["feat/y"])


class FixFate(ScriptCase):
    """A fix's fate on origin/main, a week after its branch was squashed there."""

    def setUp(self) -> None:
        super().setUp()
        with patch.dict(os.environ, LONG_AGO):
            self.commit("orders.py", "total = sum(prices)\n")
            self.git("branch", "main")
            self.commit("orders.py", "total = sum(prices) - refunds\n")
            self.fix = self.run_script("git", "rev-parse", "HEAD").strip()
            finding = {
                "source": "agent", "reviewer": "review-general", "section": "2. Correctness", "severity": "major",
                "file": "orders.py", "line": 1, "finding": "f", "evidence": "e", "fix": self.fix,
            }  # fmt: skip
            record = {
                "date": "2026-01-01", "branch": "feat/x", "reviewers": ["review-general"],
                "tokens": {}, "checked": {}, "findings": [finding],
            }  # fmt: skip
            self.commit(RECORD, json.dumps(record))

    def commit(self, name: str, text: str) -> None:
        self.write(name, text)
        self.git("add", name)
        self.git("commit", "-q", "-m", "change")

    def squash(self) -> None:
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--squash", "feat/x")
        self.git("commit", "-q", "-m", "squash")

    def publish(self) -> None:
        self.git("update-ref", "refs/remotes/origin/main", "main")

    def scores(self) -> str:
        self.git("switch", "-q", "main")
        self.write(RECORD, self.run_script("git", "show", f"feat/x:{RECORD}"))
        return self.run_script("python3", SCORES)

    def test_a_squashed_fix_still_in_the_file_is_kept(self):
        # Arrange
        with patch.dict(os.environ, LONG_AGO):
            self.squash()
        self.publish()

        # Act / Assert
        self.assertIn("Fixes kept on main after 7 days: 1 (100%)", self.scores())

    def test_a_squashed_fix_taken_out_again_is_undone(self):
        # Arrange
        with patch.dict(os.environ, LONG_AGO):
            self.squash()
            self.commit("orders.py", "total = sum(prices)\n")
        self.publish()

        # Act / Assert
        self.assertIn("Fixes kept on main after 7 days: 0 (0%)", self.scores())

    def test_a_repo_with_no_origin_is_judged_on_its_own_main(self):
        # Arrange
        with patch.dict(os.environ, LONG_AGO):
            self.squash()

        # Act / Assert
        self.assertIn("Fixes kept on main after 7 days: 1 (100%)", self.scores())

    def test_an_unmerged_fix_is_pending(self):
        # Arrange
        self.publish()

        # Act / Assert
        self.assertIn("1 pending", self.scores())


class HarnessHash(ScriptCase):
    def test_a_blank_line_in_harness_files_changes_nothing(self):
        # Arrange
        self.write("CLAUDE.md", "# X\n")
        self.git("add", ".")
        self.write(".claude/harness-files", "# comment\nCLAUDE.md\n")
        without_blank = self.run_script(HASH)

        # Act
        self.write(".claude/harness-files", "# comment\n\nCLAUDE.md\n")

        # Assert
        self.assertEqual(self.run_script(HASH), without_blank)


class Signatures(ScriptCase):
    def test_a_body_is_left_out_and_the_interface_kept(self):
        # Arrange
        source = self.write("orders.py", 'def total(prices: list[int]) -> int:\n    """Net of refunds."""\n    return sum(prices)\n')

        # Act
        printed = self.run_script(SIGNATURES, source)

        # Assert
        self.assertIn("def total(prices: list[int]) -> int:", printed)
        self.assertIn("Net of refunds.", printed)
        self.assertNotIn("sum(prices)", printed)
