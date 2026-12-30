import json
import subprocess
import sys
import time

from support import HookCase, bash, edit, hook_path

# a hook runs on every matching tool call; past this the session feels it
BUDGET_MS = 50
RUNS = 5
# run by the interpreter itself: a version manager's python3 shim costs more than a hook


class Speed(HookCase):
    def fastest_ms(self, name: str, payload: dict) -> float:
        timings = []
        for _ in range(RUNS):
            start = time.perf_counter()
            subprocess.run([sys.executable, str(hook_path(name))], input=json.dumps(payload), cwd=self.repo, capture_output=True, text=True)
            timings.append((time.perf_counter() - start) * 1000)
        return min(timings)

    def test_every_hook_answers_a_call_that_is_not_its_concern_within_budget(self):
        # Arrange
        path = self.write("x.py", "x = 1\n")
        calls = {
            "git_safety.py": bash("git status && ls"),
            "wrong_tool.py": bash("ls -la"),
            "commit_msg.py": bash("git commit -m 'fix: x'"),
            "test_writer_sandbox.py": {"tool_name": "Read", "tool_input": {"file_path": str(path)}},
            "caps.py": edit(path, "x = 1", "x = 2"),
            "comment_shape.py": edit(path, "x = 1", "x = 2"),
            "harness_check.py": edit(path, "x = 1", "x = 2"),
            "test_drift.py": edit(self.write("tests/x/test_x.py", "assert 1\n"), "assert 1", "assert 2"),
        }

        for name, payload in calls.items():
            with self.subTest(name):
                # Act
                elapsed = self.fastest_ms(name, payload)

                # Assert
                self.assertLess(elapsed, BUDGET_MS, f"{name} took {elapsed:.0f} ms")

    def test_a_long_command_is_judged_within_a_second(self):
        # Arrange
        commands = {
            "an unclosed heredoc of spaces": "cat <<'EOF'\n" + " " * 50_000,
            "a heredoc full of separators": "cat > x <<'EOF'\n" + "a/b;c/d;" * 15_000 + "\nEOF\ngit commit -m 'fix: x' # prettier",
            "one long word": "git commit -m " + "a" * 200_000 + " # prettier",
            "an unbalanced quote": "git commit -m 'x # prettier\n" + "it's a (b; " * 5_000,
        }

        for name, command in commands.items():
            for hook in ["git_safety.py", "wrong_tool.py", "commit_msg.py", "test_writer_sandbox.py"]:
                with self.subTest(hook, command=name):
                    # Act
                    start = time.perf_counter()
                    self.run_hook(hook, bash(command, agent="test-writer"))

                    # Assert
                    self.assertLess(time.perf_counter() - start, 1)

    def test_a_search_of_a_big_repo_is_judged_within_half_a_second(self):
        # Arrange
        for number in range(1500):
            self.write(f"src/m{number}.py", "")
        given = {"pattern": "x", "path": str(self.repo), "output_mode": "content", "glob": "*.md"}

        # Act
        start = time.perf_counter()
        self.run_hook("test_writer_sandbox.py", {"tool_name": "Grep", "tool_input": given, "agent_type": "test-writer"})

        # Assert
        self.assertLess(time.perf_counter() - start, 0.5)
