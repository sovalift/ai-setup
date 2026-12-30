from support import HookCase, bash

HOOK = "commit_msg.py"


class CommitMessage(HookCase):
    def test_a_bad_subject_is_denied_and_logged(self):
        self.assertEqual(self.run_hook(HOOK, bash("git commit -m 'did stuff'")), "deny")
        self.assertEqual(self.fired(), ["message-shape"])

    def test_a_long_or_dotted_subject_is_denied(self):
        for subject in ["fix: " + "x" * 70, "fix: thing."]:
            with self.subTest(subject):
                self.assertEqual(self.run_hook(HOOK, bash(f"git commit -m '{subject}'")), "deny")

    def test_a_good_message_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("git commit -m 'fix(api): thing'")), "allow")

    def test_a_heredoc_message_is_read(self):
        command = "git commit -F - <<'EOF'\nnot a subject\nEOF"
        self.assertEqual(self.run_hook(HOOK, bash(command)), "deny")

    def test_other_commands_pass(self):
        self.assertEqual(self.run_hook(HOOK, bash("git status")), "allow")

    def test_every_way_to_pass_a_message_is_read(self):
        self.write("message.txt", "not a subject\n")
        for command in [
            "git commit -am 'did stuff'",
            "git commit -m'did stuff'",
            "git commit --message='did stuff'",
            "git commit --file=message.txt",
            "git commit -F message.txt",
            "git -c user.name=a commit -m 'did stuff'",
            'git commit -F - <<"EOF"\nnot a subject\nEOF',
            "git commit -m \"$(cat <<'EOF'\nnot a subject\nEOF\n)\"",
            "git commit -m 'fix: x' && git commit -m 'did stuff'",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, {**bash(command), "cwd": str(self.repo)}), "deny")

    def test_another_commands_flags_are_no_message(self):
        for command in [
            "python3 -m unittest && git commit -m 'fix: x'",
            "git commit -m 'fix: x' && gh pr create --title t -F body.md",
            "git log | grep -m 1 commit",
            "git log --grep commit -m 1",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "allow")

    def test_a_body_past_the_cap_is_denied_and_trailers_do_not_count(self):
        body = "\n".join(f"line {number}" for number in range(8))
        trailer = "\n\nCo-Authored-By: A <a@example.com>"
        self.assertEqual(self.run_hook(HOOK, bash(f"git commit -m 'fix: x\n\n{body}{trailer}'")), "allow")
        self.assertEqual(self.run_hook(HOOK, bash(f"git commit -m 'fix: x\n\n{body}\none more'")), "deny")

    def test_an_autosquash_subject_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("git commit -m 'fixup! feat: x'")), "allow")

    def test_a_message_the_shell_fills_in_is_not_judged(self):
        for command in ['git commit -m "$(cat m.txt)"', 'git commit -m "$MSG"']:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "allow")

    def test_a_commit_in_another_repo_follows_that_repos_switches(self):
        # Arrange
        other = self.repo / "other"
        other.mkdir()
        self.git("init", "-q", cwd=other)
        self.write("other/.claude/hooks-off", "message-shape\n")

        for command, expected in {
            f"cd {other} && git commit -m 'add retry'": "allow",
            f"git -C {other} commit -m 'add retry'": "allow",
            "git commit -m 'add retry'": "deny",
        }.items():
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), expected)

    def test_a_message_file_is_read_behind_a_folder_only_the_shell_knows(self):
        self.write("message.txt", "add retry\n")
        command = 'cd "$(git rev-parse --show-toplevel)" && git commit -F message.txt'
        self.assertEqual(self.run_hook(HOOK, bash(command)), "deny")
