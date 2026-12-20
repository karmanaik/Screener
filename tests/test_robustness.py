import json
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from src.priority import rank_candidates
from src.report import _sanitize, _write_chart_data


class RobustnessTests(unittest.TestCase):
    def test_nan_volume_ratio_does_not_inflate_priority(self):
        row = {"symbol": "X.NS", "score": 9, "setup": "Trend pullback", "weekly_bull": True,
               "close": 120.0, "ema50": 110.0, "ema200": 100.0, "adx14": 35.0, "plus_di14": 30.0,
               "minus_di14": 15.0, "relative_strength_ratio_63": 1.2,
               "average_daily_traded_value_20_inr": 1e9, "volume_ratio_20": float("nan"),
               "rsi14": 60.0, "distance_ema20_pct": float("nan"), "market_cap_inr": 1}
        out = rank_candidates([row], {})[0]
        self.assertFalse(out["priority_eligible"])
        self.assertLess(out["priority_score"], 100)

    def test_sanitize_makes_strict_json(self):
        data = _sanitize({"a": float("nan"), "b": [float("inf"), 1.5]})
        self.assertEqual(json.loads(json.dumps(data, allow_nan=False)), {"a": None, "b": [None, 1.5]})

    def test_chart_file_matches_url_for_ampersand_symbols(self):
        idx = pd.bdate_range("2024-01-01", periods=3)
        frame = pd.DataFrame({"Open": 1.0, "High": 2.0, "Low": 1.0, "Close": 1.5, "Volume": 10}, index=idx)
        with tempfile.TemporaryDirectory() as tmp:
            _write_chart_data(Path(tmp), {"M&M.NS": frame})
            self.assertTrue((Path(tmp) / "chart_data" / "M&M.NS.json").exists())
            manifest = json.loads((Path(tmp) / "chart_manifest.json").read_text())
            self.assertEqual(manifest["symbols"]["M&M.NS"], "chart_data/M%26M.NS.json")


if __name__ == "__main__":
    unittest.main()
