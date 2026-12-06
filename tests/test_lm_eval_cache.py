# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2025-2026  Philipp Emanuel Weidmann <pew@worldwidemann.com> + contributors

"""Guard for the sqlitedict advisory ignored in osv-scanner.toml.

lm-eval depends on sqlitedict 2.1.0 (GHSA-g4r7-86gm-pgqc, no fixed release), which
unpickles values from its SQLite file. lm-eval only opens that file when
simple_evaluate() is given use_cache=. If this test fails, the ignore in
osv-scanner.toml no longer holds: drop the cache or revisit the advisory.
"""

import ast
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
CACHE_KEYWORDS = {"use_cache", "cache_requests"}


def cache_violations(source: str, filename: str) -> list[str]:
    """Return "file:line" for every simple_evaluate() call that may enable the cache."""
    found = []
    for node in ast.walk(ast.parse(source, filename)):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = (
            func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", None)
        )
        if name != "simple_evaluate":
            continue
        for keyword in node.keywords:
            # keyword.arg is None for **kwargs, which could carry use_cache unseen.
            if keyword.arg is None or keyword.arg in CACHE_KEYWORDS:
                found.append(f"{filename}:{node.lineno}")
                break
    return found


class TestLmEvalCacheDisabled(unittest.TestCase):
    def test_source_never_enables_lm_eval_cache(self):
        violations = []
        for path in sorted(SRC.rglob("*.py")):
            violations += cache_violations(path.read_text(encoding="utf-8"), str(path))
        self.assertEqual(violations, [])

    def test_detects_cache_keywords_and_kwargs(self):
        bad = (
            "lm_eval.simple_evaluate(model=m, tasks=t, use_cache='x')\n"
            "simple_evaluate(model=m, cache_requests=True)\n"
            "lm_eval.simple_evaluate(**options)\n"
        )
        self.assertEqual(
            cache_violations(bad, "bad.py"), ["bad.py:1", "bad.py:2", "bad.py:3"]
        )

    def test_allows_plain_call(self):
        ok = "lm_eval.simple_evaluate(model=hflm, tasks=[task])\n"
        self.assertEqual(cache_violations(ok, "ok.py"), [])


if __name__ == "__main__":
    unittest.main()
