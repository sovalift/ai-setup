from support import HookCase, bash, edit

HOOK = "test_writer_sandbox.py"
WRITER = "test-writer"


def read(path: str, agent: str = WRITER) -> dict:
    return {"tool_name": "Read", "tool_input": {"file_path": path}, "agent_type": agent}


def grep(path: str, mode: str, agent: str = WRITER) -> dict:
    return {"tool_name": "Grep", "tool_input": {"pattern": "x", "path": path, "output_mode": mode}, "agent_type": agent}


class TestWriterSandbox(HookCase):
    def test_editing_source_is_blocked(self):
        payload = {**edit("/r/src/shop/x.py", "a", "b"), "agent_type": WRITER}
        self.assertEqual(self.run_hook(HOOK, payload), "block")

    def test_editing_tests_passes(self):
        payload = {**edit("/r/tests/unit/test_x.py", "a", "b"), "agent_type": WRITER}
        self.assertEqual(self.run_hook(HOOK, payload), "allow")

    def test_the_session_itself_is_never_limited(self):
        self.assertEqual(self.run_hook(HOOK, edit("/r/src/shop/x.py", "a", "b")), "allow")
        self.assertEqual(self.run_hook(HOOK, read("/r/src/shop/x.py", agent="")), "allow")

    def test_reading_source_is_blocked(self):
        self.assertEqual(self.run_hook(HOOK, read("/r/src/shop/x.py")), "block")

    def test_reading_tests_passes(self):
        self.assertEqual(self.run_hook(HOOK, read("/r/tests/test_x.py")), "allow")

    def test_printing_source_from_the_shell_is_blocked(self):
        for command in ["cat src/shop/x.py", "sed -n 1,9p src/shop/x.py"]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "block")

    def test_signatures_and_checkout_pass(self):
        for command in [
            "signatures src/shop/x.py",
            "git checkout abc123 -- src/shop/x.py",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "allow")

    def test_grep_lines_out_of_source_is_blocked(self):
        self.write("src/shop/x.py", "a = 1\n")
        self.assertEqual(self.run_hook(HOOK, grep("src", "content")), "block")
        self.assertEqual(self.run_hook(HOOK, grep("src/shop/x.py", "content")), "block")
        self.assertEqual(self.run_hook(HOOK, grep("", "content")), "block")

    def test_grep_for_file_names_or_in_tests_passes(self):
        self.assertEqual(self.run_hook(HOOK, grep("src", "files_with_matches")), "allow")
        self.assertEqual(self.run_hook(HOOK, grep("tests", "content")), "allow")

    def test_grep_that_reaches_no_python_source_passes(self):
        # Arrange
        self.write("src/shop/x.py", "a = 1\n")
        self.write("pkg/client.go", "func a() {}\n")
        self.write("pkg/client_test.go", "func b() {}\n")

        for given in [{"path": "pkg/client.go"}, {"path": "pkg/client_test.go"}, {"path": "pkg"}, {"glob": "*.go"}, {"type": "go"}]:
            with self.subTest(given):
                # Act
                payload = grep("", "content")
                payload["tool_input"] |= given

                # Assert
                self.assertEqual(self.run_hook(HOOK, payload), "allow")

    def test_the_red_check_and_the_runner_pass(self):
        for command in ["rm src/new.py", "git rm src/new.py", "python manage.py test shop", "./manage.py test", "pytest tests/test_x.py"]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "allow")

    def test_a_read_beside_an_allowed_command_is_blocked(self):
        for command in [
            "git checkout HEAD && cat src/p.py",
            "git show HEAD:src/p.py",
            "python -c \"print(open('src/p.py').read())\"",
            "python - <<'EOF'\nprint(open('src/p.py').read())\nEOF",
            "cat < src/p.py",
        ]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "block")

    def test_a_search_or_diff_that_prints_source_is_blocked(self):
        # Arrange
        self.write("src/shop/x.py", "a = 1\n")

        for command in [
            "grep -rn return src/", "grep -rn a", "rg a", "rg a src", "git grep a", "grep -rn a --include=*.py src",
            "git show HEAD", "git diff main...HEAD", "git log -p", "cat src/shop/*", "find src -name '*.py' -exec cat {} +",
            "find src -name '*.py' | xargs cat", "find src | xargs -n 1 grep a", "echo \"$(cat src/shop/x.py)\"", "echo \"$(<src/shop/x.py)\"",
            "git diff src", "git blame src/shop/x.py", "rg a -g '*.py'", "grep a src/shop/*",
        ]:  # fmt: skip
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "block")

    def test_a_search_or_diff_that_prints_no_source_passes(self):
        # Arrange
        self.write("src/shop/x.py", "a = 1\n")
        self.write("tests/test_x.py", "a = 1\n")

        for command in [
            "find . -name '*.py'", "grep -rl a --include='*.py' src", "grep -rn a tests", "rg -l a", "git grep -l a", "wc -l src/shop/x.py",
            "git diff --stat", "git show --name-only HEAD", "git log --oneline", "git diff -- tests", "git show HEAD:tests/test_x.py",
            "ls src | grep x", "grep -rn a --include=*.md .", "cat tests/*",
            "git diff tests/test_x.py", "git diff HEAD tests", "pytest -q | rg FAILED", "signatures src/shop/x.py | rg 'def f'",
            "rg -g '*.md' a", "grep -rn a --include '*.md' .", "rg -t go a", "find tests -name '*.py' | xargs cat", "find src | xargs wc -l",
            "find src -name '*.py' -exec grep -l a {} +", "echo \"$(signatures src/shop/x.py)\"", "git checkout $(git merge-base main HEAD) -- src/shop/x.py",
        ]:  # fmt: skip
            with self.subTest(command):
                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "allow")

    def test_writing_source_from_the_shell_is_blocked(self):
        for command in ["echo 'x = 1' > src/a.py", "printf x >> src/a.py", "signatures src/b.py >src/a.py"]:
            with self.subTest(command):
                self.assertEqual(self.run_hook(HOOK, bash(command, agent=WRITER)), "block")
        self.assertEqual(self.run_hook(HOOK, bash("echo 'x = 1' > tests/test_a.py", agent=WRITER)), "allow")

    def test_a_folder_above_the_repo_named_test_hides_no_source(self):
        # Arrange
        below = self.repo / "test/app"
        below.mkdir(parents=True)
        self.git("init", "-q", cwd=below)
        source = self.write("test/app/src/x.py", "a = 1\n")

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, read(str(source))), "block")
        self.assertEqual(self.run_hook(HOOK, {**edit(source, "a", "b"), "agent_type": WRITER}), "block")

    def test_a_root_conftest_is_a_test_file(self):
        payload = {**edit("/r/conftest.py", "a", "b"), "agent_type": WRITER}
        self.assertEqual(self.run_hook(HOOK, payload), "allow")

    def test_the_plugin_agent_name_is_limited_too(self):
        payload = {**edit("/r/src/shop/x.py", "a", "b"), "agent_type": "sovalift:test-writer"}
        self.assertEqual(self.run_hook(HOOK, payload), "block")

    def test_tests_are_known_in_other_languages(self):
        for path in [
            "/r/pkg/client_test.go", "/r/spec/order_spec.rb", "/r/Tests/AppTests/OrderTests.swift", "/r/tests/cli.rs",
            "/r/app/src/androidTest/java/OrderTest.kt", "/r/src/test/java/OrderTest.java", "/r/src/parser/tests.rs",
        ]:  # fmt: skip
            with self.subTest(path):
                self.assertEqual(self.run_hook(HOOK, {**edit(path, "a", "b"), "agent_type": WRITER}), "allow")

    def test_source_in_other_languages_is_not_a_test(self):
        for path in ["/r/src/lib.rs", "/r/pkg/client.go", "/r/src/Contest.java", "/r/src/latest/x.kt"]:
            with self.subTest(path):
                self.assertEqual(self.run_hook(HOOK, {**edit(path, "a", "b"), "agent_type": WRITER}), "block")

    def test_source_in_any_layout_is_blocked(self):
        self.assertEqual(self.run_hook(HOOK, read("/r/lib/pkg/core.py")), "block")
        self.assertEqual(self.run_hook(HOOK, read("/r/lib/pkg/test_core.py")), "allow")
