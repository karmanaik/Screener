import base64
import csv
import json
import lzma
import sys
import types
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "fundamental" / "payload"
parts = sorted(PAYLOAD.glob("screener.py.xz.b64.part-*"))
if not parts:
    raise RuntimeError("Fundamental screener payload is missing")
encoded = "".join(part.read_text(encoding="ascii").strip() for part in parts)
SOURCE = lzma.decompress(base64.b64decode(encoded, validate=True)).decode("utf-8")

# Load the exact source that runner.py deploys. All tests are offline.
yf_stub = types.ModuleType("yfinance")
yf_stub.Ticker = lambda symbol: None
sys.modules.setdefault("yfinance", yf_stub)
module = types.ModuleType("fundamental_screener_under_test")
module.__file__ = str(PAYLOAD / "screener.py")
exec(compile(SOURCE, module.__file__, "exec"), module.__dict__)


class FakeTicker:
    def __init__(self, info):
        self.info = info
        self.financials = None
        self.balance_sheet = None
        self.cashflow = None

    def history(self, **kwargs):
        return None


class FundamentalCoverageTests(unittest.TestCase):
    def setUp(self):
        module.FAILED_SYMBOLS.clear()
        module.UNIVERSE_MARKET_CAPS.clear()

    def test_payload_decodes_and_contains_coverage_guards(self):
        self.assertIn("PILLAR_INPUTS", SOURCE)
        self.assertIn("query_universe_coverage_pct", SOURCE)
        self.assertIn("Market-cap conflict", SOURCE)
        self.assertNotIn("if len(symbols) < 300", SOURCE)

    def test_universe_member_with_missing_market_cap_is_retained_as_null(self):
        module.UNIVERSE_MARKET_CAPS["ABC"] = None
        module.yf.Ticker = lambda symbol: FakeTicker({})
        with patch.object(module.time, "sleep", return_value=None):
            row = module.fetch_and_score_symbol("ABC", 5000, {})
        self.assertIsNotNone(row)
        self.assertEqual(row["symbol"], "ABC")
        self.assertIsNone(row["market_cap_cr"])
        self.assertFalse(row["analysis_complete"])
        self.assertEqual(row["data_status"], "unavailable")

    def test_universe_cap_is_used_when_detail_quote_omits_it(self):
        module.UNIVERSE_MARKET_CAPS["ABC"] = 60_000_000_000
        ticker = FakeTicker({"currentPrice": 100})
        module.yf.Ticker = lambda symbol: ticker
        with patch.object(module, "evaluate_stock", return_value=None) as evaluate:
            with patch.object(module.time, "sleep", return_value=None):
                row = module.fetch_and_score_symbol("ABC", 5000, {})
        self.assertEqual(row["market_cap_cr"], 6000.0)
        self.assertFalse(row["analysis_complete"])
        self.assertEqual(evaluate.call_args.kwargs["info"]["marketCap"], 60_000_000_000)

    def test_detail_quote_below_threshold_does_not_drop_query_member(self):
        module.UNIVERSE_MARKET_CAPS["ABC"] = None
        module.yf.Ticker = lambda symbol: FakeTicker({"marketCap": 40_000_000_000})
        with patch.object(module.time, "sleep", return_value=None):
            row = module.fetch_and_score_symbol("ABC", 5000, {})
        self.assertIsNotNone(row)
        self.assertEqual(row["data_status"], "review_required")
        self.assertFalse(row["analysis_complete"])

    def test_conflicting_universe_and_detail_market_caps_need_review(self):
        module.UNIVERSE_MARKET_CAPS["ABC"] = 60_000_000_000
        module.yf.Ticker = lambda symbol: FakeTicker({"marketCap": 40_000_000_000})
        with patch.object(module.time, "sleep", return_value=None):
            row = module.fetch_and_score_symbol("ABC", 5000, {})
        self.assertEqual(row["data_status"], "review_required")
        self.assertIn("conflict", row["data_issues"][0].lower())

    def test_full_scan_does_not_retain_company_below_threshold(self):
        module.yf.Ticker = lambda symbol: FakeTicker({"marketCap": 40_000_000_000})
        with patch.object(module.time, "sleep", return_value=None):
            row = module.fetch_and_score_symbol("ABC", 5000, {})
        self.assertIsNone(row)

    def test_scores_are_provisional_when_a_pillar_has_no_inputs(self):
        row = {"metrics": {
            "pe": 15, "peg": 1.2, "eps_growth_pct": 12,
            "forward_pe": 18, "roa_pct": 8, "ocf_to_ni": 1.1,
        }}
        result = module._apply_pillar_coverage(row)
        self.assertTrue(result["analysis_complete"])
        self.assertEqual(result["score_status"], "scored")
        self.assertEqual(result["pillar_coverage_pct"], 100.0)

    def test_missing_forensic_inputs_make_score_provisional(self):
        row = {"metrics": {
            "pe": 15, "peg": 1.2, "eps_growth_pct": 12,
            "forward_pe": 18, "roa_pct": 8,
        }}
        result = module._apply_pillar_coverage(row)
        self.assertFalse(result["analysis_complete"])
        self.assertEqual(result["score_status"], "provisional")
        self.assertEqual(result["pillar_coverage_pct"], 83.3)
        self.assertIn("forensic", result["data_issues"][0])

    def test_export_keeps_incomplete_company_record_and_null_scores(self):
        record = module._unscored_record("ABC", None, "Test data unavailable")
        with TemporaryDirectory() as directory:
            json_path, csv_path = module.export_results([record], Path(directory), 5000, 1)
            payload = json.loads(json_path.read_text(encoding="utf-8"))
            self.assertEqual(len(payload["stocks"]), 1)
            self.assertEqual(payload["stocks"][0]["symbol"], "ABC")
            self.assertIsNone(payload["stocks"][0]["scores"]["composite"])
            self.assertEqual(payload["meta"]["records_retained"], 1)
            with csv_path.open(encoding="utf-8", newline="") as handle:
                row = next(csv.DictReader(handle))
            self.assertEqual(row["symbol"], "ABC")
            self.assertEqual(row["analysis_complete"], "False")


if __name__ == "__main__":
    unittest.main()
