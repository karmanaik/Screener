"""Create synthetic technical-screener outputs in ./outputs so the UI can be tested offline."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.config import load_config  # noqa: E402
from src.indicators import analyze_symbol  # noqa: E402
from src.priority import rank_candidates  # noqa: E402
from src.report import write_outputs  # noqa: E402

cfg = load_config(ROOT / "config.yaml")
cfg["output"]["directory"] = str(ROOT / "outputs")
cfg["output"]["keep_daily_archive"] = False
rng = np.random.default_rng(7)
idx = pd.bdate_range(end=pd.Timestamp.today().normalize(), periods=520)
bench = pd.Series(18000 * np.exp(np.cumsum(rng.normal(.0004, .008, len(idx)))), index=idx)
bdf = pd.DataFrame({"Open": bench, "High": bench * 1.005, "Low": bench * .995, "Close": bench, "Volume": 1e8})
names = ["RELIANCE", "TCS", "HDFCBANK", "INFY", "M&M", "ITC", "LT", "SBIN", "BAJFINANCE", "SUNPHARMA", "TITAN", "NTPC",
         "TATASTEEL", "HAL", "ZOMATO", "DMART", "POLYCAB", "TRENT", "CIPLA", "DLF", "BEL", "ABB", "PIDILITIND", "J&KBANK"]
sectors = ["Energy", "Technology", "Financial Services", "Consumer Defensive", "Industrials", "Healthcare", "Consumer Cyclical", "Utilities"]
rows, hist = [], {}
for i, n in enumerate(names):
    drift = rng.normal(.0006, .0005)
    close = pd.Series(500 * np.exp(np.cumsum(rng.normal(drift, .015, len(idx)))), index=idx)
    f = pd.DataFrame({"Open": close * .998, "High": close * 1.012, "Low": close * .988, "Close": close,
                      "Volume": rng.integers(2_000_000, 9_000_000, len(idx)).astype(float)}, index=idx)
    sym = n + ".NS"
    r = analyze_symbol(sym, f, bdf, int(rng.integers(60, 900)) * 10**10, n.title() + " Ltd", cfg)
    r.update(benchmark="^NSEI", currency="INR", sector=sectors[i % len(sectors)], industry="Demo")
    rows.append(r); hist[sym] = f
rows = rank_candidates(rows, cfg)
meta = {"run_date_ist": str(idx[-1].date()), "market_data_date": str(idx[-1].date()), "benchmark": "^NSEI (demo)",
        "universe_eligible": len(rows), "ranked_rows": len(rows), "history_failed": 0, "priority_threshold": 82,
        "priority_count": sum(r["priority_status"] == "Priority" for r in rows)}
write_outputs(rows, [], meta, cfg, chart_histories=hist)
print("Demo data written to", ROOT / "outputs")
