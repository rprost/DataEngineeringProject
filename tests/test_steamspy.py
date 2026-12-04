import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from steamspy import Client, collect


class SteamSpyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)

    def test_details_override_bulk_and_replay_uses_cache(self):
        responses = [{"730": {"appid": 730, "name": "Old", "price": "0"}},
                     {"appid": 730, "name": "New", "genre": "Action"},
                     {"appid": 999999}]
        with patch("steamspy.Client.get", side_effect=responses) as fetch:
            path, timestamp = collect(self.directory, [730, 999])
            self.assertEqual(fetch.call_count, 3)
        data = json.loads(path.read_text())
        self.assertEqual(data["730"]["name"], "New")
        self.assertEqual(data["730"]["price"], "0")
        self.assertNotIn("999999", data)
        with patch("steamspy.Client.get", side_effect=AssertionError("Unexpected API call")):
            self.assertEqual(collect(self.directory, [730, 999]), (path, timestamp))
        manifest = json.loads((self.directory / "manifest.json").read_text())
        self.assertEqual(manifest["unavailable_details"], [999])
        with self.assertRaises(ValueError):
            collect(self.directory, [730])

    def test_resume_after_failure_keeps_timestamp_and_saved_details(self):
        responses = [{"1": {"appid": 1}}, {"appid": 1}, RuntimeError("network")]
        with patch("steamspy.Client.get", side_effect=responses):
            with self.assertRaises(RuntimeError):
                collect(self.directory, [1, 2])
        timestamp = json.loads((self.directory / "manifest.json").read_text())["collected_at"]
        self.assertFalse((self.directory / "steamspy.json").exists())
        with patch("steamspy.Client.get", return_value={"appid": 2}) as fetch:
            _, resumed_timestamp = collect(self.directory, [1, 2])
            fetch.assert_called_once_with({"request": "appdetails", "appid": 2})
        self.assertEqual(timestamp, resumed_timestamp)

    def test_wrong_app_is_not_cached(self):
        with patch("steamspy.Client.get", side_effect=[{"1": {"appid": 1}}, {"appid": 2}]):
            with self.assertRaises(ValueError):
                collect(self.directory, [1])
        self.assertFalse((self.directory / "details/1.json").exists())

    def test_retries_obey_retry_after_and_bulk_rate_limit(self):
        error = HTTPError("https://steamspy.com", 429, "rate limit", {"Retry-After": "12"}, None)
        with patch("steamspy.urlopen", side_effect=error) as request, patch("steamspy.pause") as pause:
            with self.assertRaises(RuntimeError):
                Client(self.directory).get({"request": "all", "page": 0})
        self.assertEqual(request.call_count, 4)
        waits = [call.args[0] for call in pause.call_args_list]
        self.assertIn(12, waits)
        self.assertTrue(any(wait >= 59 for wait in waits))


if __name__ == "__main__":
    unittest.main()
