import base64
import lzma
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PAYLOAD = ROOT / "fundamental" / "payload"
parts = sorted(PAYLOAD.glob("screener.py.xz.b64.part-*"))
if not parts:
    raise RuntimeError("Fundamental screener payload is missing")
encoded = "".join(part.read_text(encoding="ascii").strip() for part in parts)
source = lzma.decompress(base64.b64decode(encoded, validate=True)).decode("utf-8")

# Inject a no-network yfinance stub before loading the production payload.
yf_stub = types.ModuleType("yfinance")
yf_stub.Ticker = lambda symbol: None
sys.modules.setdefault("yfinance", yf_stub)
module = types.ModuleType("fundamental_screener_under_test")
module.__file__ = str(PAYLOAD / "screener.py")
exec(compile(source, module.__file__, "exec"), module.__dict__)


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

    def test_universe_market_cap_is_used_when_detail_quote_omits_it(self):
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

    def test_full_scan_does_not_retain_company_below_threshold(self):
        module.yf.Ticker = lambda symbol: FakeTicker({"marketCap": 40_000_000_000})
        with patch.object(module.time, "sleep", return_value=None):
            row = module.fetch_and_score_symbol("ABC", 5000, {})
        self.assertIsNone(row)


if __name__ == "__main__":
    unittest.main()
