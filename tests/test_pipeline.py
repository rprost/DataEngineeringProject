import unittest
from pipeline import batch_directory


class BatchDirectoryTests(unittest.TestCase):
    def test_retry_reuses_directory_but_new_run_gets_new_batch(self):
        first = batch_directory("auto", "manual__first")
        self.assertEqual(first, batch_directory("auto", "manual__first"))
        self.assertNotEqual(first, batch_directory("auto", "manual__second"))

    def test_replay_can_select_existing_batch(self):
        self.assertEqual(str(batch_directory("steamspy-initial", "manual__first")),
                         "/data/raw/steamspy-initial")

    def test_path_traversal_and_shell_input_rejected(self):
        for name in ("../elsewhere", "/tmp/batch", "$(whoami)", "batch;echo bad", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                batch_directory(name, "run")
        with self.assertRaises(ValueError):
            batch_directory("auto", "")


if __name__ == "__main__":
    unittest.main()
