import json

from support import HookCase, edit, write

HOOK = "test_drift.py"
TEST = "tests/unit/test_discounted.py"
SOURCE = "src/shop/pricing.py"
TEST_TEXT = "from shop.pricing import discounted\n\n\ndef test_discounted():\n    assert discounted(100) == 100\n"


class TestDrift(HookCase):
    def setUp(self) -> None:
        super().setUp()
        self.git("branch", "main")
        self.test = self.write(TEST, TEST_TEXT)
        self.write(SOURCE, "def discounted(price):\n    return price\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "base")
        self.git("branch", "-f", "main")

    def change_source(self, path: str = SOURCE) -> None:
        self.write(path, "def discounted(price):\n    return price * 2\n")
        self.git("add", path)
        self.git("commit", "-q", "-m", "change")

    def test_an_assert_changed_beside_its_source_warns_and_logs_the_pair(self):
        # Arrange
        self.change_source()

        # Act
        outcome = self.run_hook(HOOK, edit(self.test, "== 100", "== 200"))

        # Assert
        self.assertEqual(outcome, "warn")
        event = json.loads(self.log.read_text())
        self.assertEqual((event["check"], event["detail"]), ("assert-changed", f"{TEST}={SOURCE}"))

    def test_an_assert_changed_while_its_source_did_not_passes(self):
        self.assertEqual(self.run_hook(HOOK, edit(self.test, "== 100", "== 200")), "allow")

    def test_an_added_assert_passes(self):
        # Arrange
        self.change_source()

        # Act
        outcome = self.run_hook(HOOK, edit(self.test, "    assert discounted(100) == 100\n", "    assert discounted(100) == 100\n    assert discounted(0) == 0\n"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_an_uncommitted_source_change_counts(self):
        self.write(SOURCE, "def discounted(price):\n    return 0\n")
        self.assertEqual(self.run_hook(HOOK, edit(self.test, "== 100", "== 0")), "warn")

    def test_a_test_without_imports_falls_back_to_its_own_name(self):
        # Arrange
        test = self.write("tests/unit/test_shipping.py", "def test_r():\n    assert 1 == 1\n")
        self.change_source("src/shop/shipping.py")

        # Act
        outcome = self.run_hook(HOOK, write(test, "def test_r():\n    assert 1 == 2\n"))

        # Assert
        self.assertEqual(outcome, "warn")

    def test_a_parenthesized_import_is_followed(self):
        # Arrange
        text = "from shop.pricing import (\n    discounted,\n)\n\n\ndef test_discounted():\n    assert discounted(100) == 100\n"
        test = self.write("tests/unit/test_checkout.py", text)
        self.change_source()

        # Act
        outcome = self.run_hook(HOOK, edit(test, "== 100", "== 200"))

        # Assert
        self.assertEqual(outcome, "warn")

    def test_a_script_spec_follows_its_alias_import(self):
        # Arrange
        spec = self.write("web/tests/labels.spec.ts", 'import { f } from "~/text/money"\nexpect(f(1)).toBe(1)\n')
        self.change_source("web/app/text/money.ts")

        # Act
        outcome = self.run_hook(HOOK, edit(spec, "toBe(1)", "toBe(2)"))

        # Assert
        self.assertEqual(outcome, "warn")

    def test_a_file_named_like_no_test_passes(self):
        # Arrange
        self.change_source()
        path = self.write("scripts/pricing.py", "assert True\n")

        # Act
        outcome = self.run_hook(HOOK, edit(path, "assert True", "assert False"))

        # Assert
        self.assertEqual(outcome, "allow")

    def test_a_relative_import_in_any_layout_is_followed(self):
        # Arrange
        spec = self.write("web/src/__tests__/total.test.ts", 'import { t } from "../lib/sum"\nexpect(t()).toBe(1)\n')
        self.write("web/src/lib/sum.ts", "export const t = () => 1\n")
        self.git("add", ".")
        self.git("commit", "-q", "-m", "add")
        self.git("branch", "-f", "main")
        self.write("web/src/lib/sum.ts", "export const t = () => 2\n")

        # Act
        outcome = self.run_hook(HOOK, edit(spec, "toBe(1)", "toBe(2)"))

        # Assert
        self.assertEqual(outcome, "warn")

    def test_a_component_import_is_followed(self):
        # Arrange: the spec's own name matches no source
        spec = self.write("web/tests/page.test.tsx", 'import { B } from "../src/Button"\nexpect(B()).toBe(1)\n')
        self.change_source("web/src/Button.tsx")

        # Act
        outcome = self.run_hook(HOOK, edit(spec, "toBe(1)", "toBe(2)"))

        # Assert
        self.assertEqual(outcome, "warn")

    def test_other_ways_to_assert_count(self):
        # Arrange
        self.change_source()
        for line in ["        self.assertEqual(discounted(100), 100)", "    await expect(page).toHaveText('100')", "    assert.equal(discounted(100), 100)"]:
            with self.subTest(line):
                text = f"from shop.pricing import discounted\n\n{line}\n"
                test = self.write("tests/unit/test_other.py", text)

                # Act / Assert
                self.assertEqual(self.run_hook(HOOK, edit(test, "100)\n" if "100)\n" in text else "'100'", "200)\n" if "100)\n" in text else "'200'")), "warn")

    def test_a_clone_with_no_local_default_branch_is_compared_with_origins(self):
        # Arrange
        self.change_source()
        self.git("update-ref", "refs/remotes/origin/main", "main")
        self.git("branch", "-D", "main")

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, edit(self.test, "== 100", "== 200")), "warn")

    def test_a_folder_above_the_repo_named_test_makes_no_source_a_test(self):
        # Arrange: source that asserts, in a repo below `test/`
        below = self.repo / "test/app"
        below.mkdir(parents=True)
        self.git("init", "-q", "-b", "main", cwd=below)
        source = self.write("test/app/src/pricing.py", "assert 1\n")
        self.git("add", ".", cwd=below)
        self.git("commit", "-q", "-m", "x", cwd=below)
        source.write_text("assert 1\nx = 1\n")

        # Act / Assert
        self.assertEqual(self.run_hook(HOOK, edit(source, "assert 1", "assert 2")), "allow")
