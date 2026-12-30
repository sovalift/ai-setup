import tempfile
from pathlib import Path

from support import HookCase, bash

HOOK = "git_safety.py"


class GitSafety(HookCase):
    def test_add_everything_is_blocked(self):
        for command in [
            "git add -A",
            "git add .",
            "git add --all",
            "git -C x add -A",
            "ls && git add :/",
            "(git add -A)",
            "GIT_TRACE=1 git add -A",
            "sleep 1 & git add -A",
            "for f in a; do git add -A; done",
            "time git add -A",
            "timeout 60 git add -A",
            "timeout -k 5 1m git add -A",
            "/usr/bin/git add -A",
            "git stage -A",
            "git add *",
            "git add ..",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_add_named_paths_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("git add src/a.py .gitignore")), "allow")

    def test_a_later_line_is_not_part_of_the_add(self):
        self.assertEqual(self.run_hook(HOOK, bash("git add src/a.py\nls .")), "allow")

    def test_commit_on_main_is_blocked_and_logged(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")

        # Act
        outcome = self.run_hook(HOOK, bash("git commit -m 'fix: x'"))

        # Assert
        self.assertEqual(outcome, "block")
        self.assertEqual(self.fired(), ["commit-on-main"])

    def test_commit_on_master_is_blocked_where_that_is_the_default(self):
        # Arrange
        self.git("switch", "-q", "-c", "master")

        # Act
        outcome = self.run_hook(HOOK, bash("git commit -m 'fix: x'"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_commit_on_origins_default_branch_is_blocked(self):
        # Arrange
        self.git("switch", "-q", "-c", "trunk")
        self.git("symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")

        # Act
        outcome = self.run_hook(HOOK, bash("git commit -m 'fix: x'"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_commit_on_main_behind_a_shell_prefix_is_blocked(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")

        for command in [
            "if true; then git commit -m x; fi",
            "env FOO=1 git commit -m x",
            "sudo git commit -m x",
            "! git commit -m x",
        ]:
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_the_first_commit_of_a_repo_passes(self):
        # Arrange
        empty = self.repo / "empty"
        empty.mkdir()
        self.git("init", "-q", "-b", "main", cwd=empty)

        # Act
        outcome = self.run_hook(HOOK, bash(f"cd {empty} && git commit -m x"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_git_options_before_the_subcommand_hide_nothing(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")

        for command in ["git -c user.name=a commit -m x", "git --no-pager commit -m x", "git -c a.b=1 add -A"]:
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_a_branch_created_in_the_same_command_is_the_one_committed_to(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")

        for command in ["git switch -c feat/z && git commit -m x", "git checkout -b feat/z && git commit -m x"]:
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), "allow")

    def test_a_commit_that_does_not_land_on_main_passes(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")

        for command in [
            "git worktree add ../new-tree -b feat/a && cd ../new-tree && git commit -m x",
            "git branch feat/n && git switch feat/n && git commit -m x",
            "git branch feat/n && git checkout feat/n && git commit -m x",
            "git checkout -qb feat/q && git commit -m x",
            "git switch - && git commit -m x",
            "git switch --detach && git commit -m x",
            "cd $(mktemp -d) && git init -q && git commit -m x",
        ]:
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), "allow")

    def test_a_folder_only_the_shell_knows_is_judged_by_where_it_starts(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")
        (self.repo / "docs").mkdir()

        for command in [
            'cd "$(git rev-parse --show-toplevel)" && git commit -m x',
            'cd "$CLAUDE_PROJECT_DIR" && git commit -m x',
            'git -C "$REPO" commit -m x',
            "cd docs && cd - && git commit -m x",
            "git checkout HEAD; git commit -m x",
        ]:
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_a_switch_back_after_one_in_the_same_command_is_followed(self):
        # Arrange: git's own `-` is main until the command has run
        self.git("switch", "-q", "-c", "main")
        self.git("switch", "-q", "feat/x")

        # Act
        outcome = self.run_hook(HOOK, bash("git switch main && git pull && git switch - && git commit -m x"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_a_commit_in_a_detached_worktree_passes(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")
        self.git("worktree", "add", "-q", "--detach", "tree")

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, bash("cd tree && git commit -m x")), "allow")

    def test_a_switch_back_to_main_is_blocked(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")
        self.git("switch", "-q", "feat/x")

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, bash("git switch - && git commit -m x")), "block")

    def test_a_switch_to_main_in_the_same_command_is_blocked(self):
        # Arrange
        self.git("branch", "main")

        for command in ["git checkout main && git commit -m x", "git switch main; git commit -m x"]:
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_a_file_checkout_moves_to_no_branch(self):
        # Arrange
        self.git("switch", "-q", "-c", "main")
        self.write("notes.md", "a\n")
        self.git("add", "notes.md")

        # Act
        outcome = self.run_hook(HOOK, bash("git checkout notes.md && git commit -m x"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_a_command_named_inside_quotes_or_a_comment_is_no_command(self):
        for command in [
            'git commit -m "docs: x; git add -A is blocked"',
            "git commit -m 'docs: x\n\ngit add -A is blocked'",
            'git commit -m "docs: a \\"quoted; git add -A\\" word"',
            "ls # it's not run; git add -A",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "allow")

    def test_an_add_after_an_unbalanced_quote_is_still_seen(self):
        self.assertEqual(self.run_hook(HOOK, bash("echo it's; git add -A")), "block")

    def test_commit_on_a_branch_passes(self):
        self.assertEqual(self.run_hook(HOOK, bash("git commit -m 'fix: x'")), "allow")

    def test_pr_without_a_review_record_is_blocked(self):
        for command in ["gh pr create --fill", "gh pr new --fill"]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command)), "block")

    def test_pr_with_a_review_record_passes(self):
        # Arrange
        self.write(".claude/reviews/2026-01-01T0000-feat-x.json", "{}")
        self.git("add", ".claude/reviews")

        # Act
        outcome = self.run_hook(HOOK, bash("gh pr create --fill"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_pr_from_a_fork_names_its_owner(self):
        # Arrange
        self.write(".claude/reviews/2026-01-01T0000-feat-x.json", "{}")
        self.git("add", ".claude/reviews")

        # Act
        outcome = self.run_hook(HOOK, bash("gh pr create --head me:feat/x --fill"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_pr_from_a_subfolder_finds_the_record(self):
        # Arrange
        self.write(".claude/reviews/2026-01-01T0000-feat-x.json", "{}")
        self.write("src/a.py", "a = 1\n")
        self.git("add", ".claude/reviews")

        # Act
        outcome = self.run_hook(HOOK, bash("cd src && gh pr create --fill"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_another_branchs_record_does_not_count(self):
        # Arrange
        self.write(".claude/reviews/2026-01-01T0000-top-feat-x.json", "{}")
        self.git("add", ".claude/reviews")

        # Act
        outcome = self.run_hook(HOOK, bash("gh pr create --fill"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_pr_create_written_inside_a_heredoc_is_no_pr(self):
        # Arrange: a test file that mentions the command, being written
        command = "cat > t.py <<'EOF'\nrun('cd x && gh pr create --fill')\nEOF"

        # Act
        outcome = self.run_hook(HOOK, bash(command))

        # Assert
        self.assertEqual(outcome, "allow")


class GitSafetyOtherRepo(HookCase):
    """A command that cd's into, or names, another checkout is judged there,
    never by the branch the session's own checkout happens to be on."""

    def setUp(self) -> None:
        super().setUp()
        self.other_scratch = tempfile.TemporaryDirectory(dir=self.repo.parent)
        self.other = Path(self.other_scratch.name)
        self.git("init", "-q", "-b", "feat/y", cwd=self.other)
        self.git("commit", "-q", "--allow-empty", "-m", "start", cwd=self.other)

    def tearDown(self) -> None:
        self.other_scratch.cleanup()
        super().tearDown()

    def record(self, checkout: Path, branch: str) -> None:
        reviews = checkout / ".claude" / "reviews"
        reviews.mkdir(parents=True, exist_ok=True)
        (reviews / f"2026-01-01T0000-{branch}.json").write_text("{}")
        self.git("add", ".claude/reviews", cwd=checkout)

    def test_commit_after_cd_into_a_checkout_on_main_is_blocked(self):
        # Arrange: the session's checkout is on feat/x, the other one on main
        self.git("switch", "-q", "-c", "main", cwd=self.other)

        # Act
        outcome = self.run_hook(HOOK, bash(f"cd {self.other} && git commit -m 'fix: x'"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_commit_under_git_c_on_main_is_blocked(self):
        # Arrange
        self.git("switch", "-q", "-c", "main", cwd=self.other)

        # Act
        outcome = self.run_hook(HOOK, bash(f"git -C {self.other} commit -m 'fix: x'"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_a_cd_inside_a_subshell_ends_with_it(self):
        # Arrange: the session's checkout is on main, the other one on a branch
        self.git("switch", "-q", "-c", "main")

        # Act
        outcome = self.run_hook(HOOK, bash(f"(cd {self.other} && git status); git commit -m x"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_pr_after_cd_is_judged_by_that_checkouts_record(self):
        # Arrange: only the other checkout's branch has a record
        self.record(self.other, "feat-y")

        # Act
        outcome = self.run_hook(HOOK, bash(f"cd {self.other} && gh pr create --fill"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_pr_after_cd_ignores_the_sessions_record(self):
        # Arrange: the session's branch has a record, the other checkout's not
        self.record(self.repo, "feat-x")

        # Act
        outcome = self.run_hook(HOOK, bash(f"cd {self.other} && gh pr create --fill"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_pr_for_a_sibling_repo_is_judged_by_its_head_branchs_record(self):
        # Arrange: -R names the sibling checkout; --head names the PR's branch
        self.record(self.other, "docs-z")
        command = f"gh pr create -R owner/{self.other.name} --head docs/z --fill"

        # Act
        outcome = self.run_hook(HOOK, bash(command))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_pr_for_a_sibling_repo_is_not_judged_by_the_sessions_record(self):
        # Arrange: the same branch has a record here, none in the sibling
        self.record(self.repo, "docs-z")
        command = f"gh pr create --repo owner/{self.other.name} --head docs/z --fill"

        # Act
        outcome = self.run_hook(HOOK, bash(command))

        # Assert
        self.assertEqual(outcome, "block")

    def test_pr_flags_after_a_heredoc_body_still_count(self):
        # Arrange: the body comes from `$(cat <<'EOF' ... EOF` and `)` before -R
        self.record(self.other, "docs-z")
        body = "\"$(cat <<'EOF'\nbody\nEOF\n)\""
        command = f"gh pr create --title t --body {body} -R owner/{self.other.name} --head docs/z"

        # Act
        outcome = self.run_hook(HOOK, bash(command))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_pr_for_a_repo_with_no_checkout_beside_is_blocked(self):
        # Arrange: a record exists here, but -R names a repo not checked out
        self.record(self.repo, "docs-z")

        # Act
        outcome = self.run_hook(HOOK, bash("gh pr create -R owner/absent --head docs/z --fill"))

        # Assert
        self.assertEqual(outcome, "block")

    def test_pr_naming_its_own_repo_from_a_worktree_is_judged_there(self):
        # Arrange: worktree on feat/w with no record; the main checkout's
        # branch has one, which must not count
        self.record(self.repo, "feat-x")
        worktree = self.other / "wt"
        self.git("worktree", "add", "-q", "-b", "feat/w", str(worktree))
        command = f"cd {worktree} && gh pr create -R owner/{self.repo.name} --fill"

        # Act
        outcome = self.run_hook(HOOK, bash(command))

        # Assert
        self.assertEqual(outcome, "block")
