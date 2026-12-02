# SPDX-License-Identifier: AGPL-3.0-or-later

"""Guards against CVE-2024-35515 (sqlitedict pickle deserialization)."""

import sqlite3
import tempfile
import unittest
from pathlib import Path

from sqlitedict import SqliteDict


class SqliteDictSecurityTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_defaults_to_json_not_pickle(self) -> None:
        db_path = self.tmp_dir / "cache.sqlite"
        value = {"logprob": -1.25, "tokens": [1, 2, 3], "ok": True}

        with SqliteDict(str(db_path), autocommit=True) as cache:
            cache["deadbeef"] = value

        with sqlite3.connect(db_path) as conn:
            row = conn.execute("SELECT value FROM unnamed").fetchone()
            self.assertIsNotNone(row)
            blob = bytes(row[0])
            self.assertFalse(blob.startswith((b"\x80", b"\x80\x04", b"\x80\x05")))
            self.assertTrue(blob.startswith(b"{"))

        with SqliteDict(str(db_path), autocommit=True) as cache:
            self.assertEqual(cache["deadbeef"], value)
