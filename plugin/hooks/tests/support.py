import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

HOOKS = Path(__file__).resolve().parent.parent


def hook_path(name: str) -> Path:
    return HOOKS / name


class HookCase(unittest.TestCase):
    """Each test gets a scratch git repo on branch feat/x and its own pending log."""

    def setUp(self) -> None:
        self.scratch = tempfile.TemporaryDirectory()
        self.repo = Path(self.scratch.name)
        self.log = self.repo / "pending.jsonl"
        self.git("init", "-q", "-b", "feat/x")
        self.git("commit", "-q", "--allow-empty", "-m", "start")

    def tearDown(self) -> None:
        self.scratch.cleanup()

    def git(self, *args: str, cwd: Path | None = None) -> None:
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],
            cwd=cwd or self.repo,
            check=True,
            capture_output=True,
        )

    def write_caps(self) -> None:
        self.write(".claude/caps.json", '{"caps": [{"pattern": "/CLAUDE\\\\.md$", "max": 80}]}\n')

    def write(self, name: str, text: str) -> Path:
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_hook(self, name: str, payload: dict, *args: str) -> str:
        """block (exit 2), deny, warn or allow."""
        env = {**os.environ, "REVIEW_PENDING_LOG": str(self.log), "CLAUDE_PROJECT_DIR": str(self.repo)}
        done = subprocess.run(
            [str(hook_path(name)), *args],
            input=json.dumps(payload),
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
        )
        if done.returncode == 2:
            return "block"
        self.assertEqual(done.returncode, 0, done.stderr)
        if not done.stdout.strip():
            return "allow"
        output = json.loads(done.stdout)["hookSpecificOutput"]
        return "deny" if output.get("permissionDecision") == "deny" else "warn"

    def fired(self) -> list[str]:
        if not self.log.exists():
            return []
        return [json.loads(line)["check"] for line in self.log.read_text().splitlines()]


def bash(command: str, agent: str | None = None) -> dict:
    payload: dict = {"tool_name": "Bash", "tool_input": {"command": command}}
    if agent:
        payload["agent_type"] = agent
    return payload


def edit(path: Path | str, old: str, new: str) -> dict:
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path), "old_string": old, "new_string": new}}


def write(path: Path | str, content: str) -> dict:
    return {"tool_name": "Write", "tool_input": {"file_path": str(path), "content": content}}
