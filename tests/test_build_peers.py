import json, sys, tempfile, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import build_site


class PeersTest(unittest.TestCase):
    def test_peers_grouped_and_slim(self):
        with tempfile.TemporaryDirectory() as d:
            build_site.SITE = Path(d)
            tech = {"AAA": {"name": "A Ltd", "sector": "Tech", "close": 10.123456789, "score": 7, "bad": float("nan")}}
            funds = {"AAA": {"symbol": "AAA", "sector": "Tech", "price": 10, "metrics": {"pe": 12.5, "junk": 1}, "scores": {"composite": 80}},
                     "BBB": {"symbol": "BBB", "name": "B Ltd", "sector": "Unclassified", "metrics": {}, "scores": {}}}
            build_site.build_peers(tech, funds, {})
            rows = json.loads((Path(d) / "assets" / "peers.json").read_text())["rows"]
        by = {r["s"]: r for r in rows}
        self.assertEqual(by["AAA"]["sec"], "Tech")
        self.assertEqual(by["AAA"]["t"]["close"], 10.1235)
        self.assertNotIn("bad", by["AAA"]["t"])
        self.assertNotIn("junk", by["AAA"]["f"]["metrics"])
        self.assertEqual(by["BBB"]["sec"], "")  # unclassified stocks never form a peer group


if __name__ == "__main__":
    unittest.main()
