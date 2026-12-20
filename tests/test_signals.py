import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from signals import signal


def tech(**o):
    r = {"close": 120, "ema50": 110, "priority_score": 90, "priority_eligible": True, "setup": "Breakout",
         "adx14": 30, "plus_di14": 30, "minus_di14": 10, "atr_stop_estimate": 110, "relative_strength_ratio_63": 1.2}
    r.update(o); return r


def fund(c=80, flags=0):
    return {"symbol": "X", "name": "X", "scores": {"composite": c}, "red_flag_count": flags}


class SignalTests(unittest.TestCase):
    def test_buy(self):
        s = signal(tech(), fund()); self.assertEqual(s["sig"], "buy"); self.assertEqual(s["target"], 140)

    def test_sell_on_broken_trend_and_weak_fundamentals(self):
        s = signal(tech(close=100, minus_di14=35, priority_eligible=False), fund(50)); self.assertEqual(s["sig"], "sell")

    def test_red_flag_blocks_buy(self):
        self.assertEqual(signal(tech(), fund(80, 1))["sig"], "hold")


if __name__ == "__main__":
    unittest.main()
