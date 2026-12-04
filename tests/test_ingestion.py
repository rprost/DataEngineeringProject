"""Run against an isolated warehouse, never the sample or full-data database."""
import json
import os
import tempfile
import unittest
from pathlib import Path

import psycopg
from load import historical_rows, metadata_rows, load


class IngestionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "metadata.json"
        self.path.write_text(json.dumps({"730": {"appid": 730, "name": "Example"}}))

    def connect(self):
        return psycopg.connect(host=os.environ["WAREHOUSE_HOST"], dbname="steam",
                              user="steam", password="steam_dev")

    def test_timezone_required(self):
        with self.assertRaises(ValueError):
            metadata_rows(self.path, "2026-12-04T10:00:00")

    def test_duplicate_metadata_rejected(self):
        self.path.write_text(json.dumps([{"appid": 730}, {"appid": 730}]))
        with self.assertRaises(ValueError):
            metadata_rows(self.path, "2026-12-04T10:00:00Z")

    def test_replay_and_new_snapshot(self):
        history = historical_rows("/data/historical_sample.csv")
        metadata = metadata_rows(self.path, "2026-12-04T10:00:00Z")
        with self.connect() as conn:
            conn.execute("TRUNCATE bronze.historical_players, bronze.steam_metadata")
            self.assertEqual(load(conn, "historical", history), 10)
            self.assertEqual(load(conn, "metadata", metadata), 1)
        # A fresh connection proves the first load committed, then replays it.
        with self.connect() as conn:
            self.assertEqual(load(conn, "historical", history), 0)
            self.assertEqual(load(conn, "metadata", metadata), 0)
            self.assertEqual(load(conn, "metadata", metadata_rows(
                self.path, "2026-12-05T10:00:00Z")), 1)
            self.assertEqual(conn.execute("SELECT count(*) FROM bronze.steam_metadata").fetchone()[0], 2)

    def test_failed_load_rolls_back(self):
        with self.connect() as conn:
            conn.execute("TRUNCATE bronze.steam_metadata")
        rows = metadata_rows(self.path, "2026-12-04T10:00:00Z")
        invalid = (-1, rows[0][1], rows[0][2])
        with self.assertRaises(psycopg.errors.CheckViolation):
            with self.connect() as conn:
                load(conn, "metadata", rows + [invalid])
        with self.connect() as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM bronze.steam_metadata").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
