import json
import unittest
from unittest.mock import patch

import fetch_bornes as fetch


class Collecte(unittest.TestCase):
    @patch.object(fetch.time, "sleep")
    @patch.object(fetch, "http")
    def test_reprise(self, http, sleep):
        ok = {"elements": [{"id": 1}]}
        http.side_effect = [TimeoutError(), {"elements": []}, dict(ok, remark="timeout"), ok]
        self.assertEqual(fetch.overpass("test"), ok)
        self.assertIn("?data=test", http.call_args.args[0])

    @patch.object(fetch.time, "sleep")
    @patch.object(fetch, "http", side_effect=TimeoutError())
    def test_panne(self, http, sleep):
        with self.assertRaises(RuntimeError):
            fetch.overpass("test")
        self.assertEqual(http.call_count, 2 * len(fetch.OVERPASS_URLS))

    def test_regions(self):
        features = json.loads((fetch.OUT_DIR / "bornes.geojson").read_text(encoding="utf-8"))["features"]
        fetch.verifier_regions(features)
        with self.assertRaises(RuntimeError):
            fetch.verifier_regions([f for f in features if f["properties"]["region"] != "Wallonie"])
