"""Shared by the hooks that tell a test from the code it covers, by file name and
folder alone, so they work in any repo."""

import re

TEST_FILE = re.compile(
    r"""
      (?:^|/)(?:tests?|specs?|__tests__|androidTest|[A-Za-z]*Tests?)/
    | (?:^|/)(?:
          test_[^/]+\.py
        | conftest\.py
        | tests\.rs
        | [^/]+_(?:test|spec)\.\w+
        | [^/]+\.(?:test|spec)\.\w+
        | [^/]*Tests?\.(?:java|kt|kts|swift|cs|scala|groovy|php)
      )$
    """,
    re.VERBOSE,
)
SCRIPT = (".ts", ".tsx", ".js", ".jsx", ".vue")
CODE = (".py", *SCRIPT)


def is_test(path: str) -> bool:
    return bool(TEST_FILE.search(path))
