"""Combine technical + fundamental outputs into Buy/Sell/Hold signals (trades.json)."""
from __future__ import annotations
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _f(v, d=0.0):
    try:
        x = float(v)
        return x if x == x and abs(x) != float("inf") else d
    except (TypeError, ValueError):
        return d


def signal(r: dict, s: dict) -> dict:
    F = _f((s.get("scores") or {}).get("composite"))
    flags = int(s.get("red_flag_count") or 0)
    P = _f(r.get("priority_score"))
    comb = (F + P) / 2
    close, ema50 = _f(r.get("close")), _f(r.get("ema50"))
    down = close < ema50 and _f(r.get("minus_di14")) > _f(r.get("plus_di14")) and _f(r.get("adx14")) >= 20
    sig = "hold"
    if F >= 65 and flags == 0 and r.get("priority_eligible") and comb >= 75:
        sig = "buy"
    elif (down and (F < 60 or flags > 0)) or flags >= 3 or (F < 40 and close < ema50):
        sig = "sell"
    why = []
    if sig == "buy":
        why = [f"Fund {F:.0f}", f"Tech {P:.0f}", str(r.get("setup")), "Clean"]
        if _f(r.get("relative_strength_ratio_63")) > 1:
            why.append(f"RS {_f(r.get('relative_strength_ratio_63')):.2f}x")
    elif sig == "sell":
        if down: why.append("Trend broken")
        if flags: why.append(f"{flags} red flags")
        if F < 60: why.append(f"Fund {F:.0f}")
    else:
        if F < 65: why.append(f"Fund {F:.0f}")
        if flags: why.append(f"{flags} red flags")
        if not r.get("priority_eligible"): why.append("Tech gates")
        if F >= 65 and not flags and r.get("priority_eligible") and comb < 75: why.append(f"Score {comb:.0f}")
    stop = _f(r.get("atr_stop_estimate")); risk = close - stop
    return {"sym": s.get("symbol"), "name": s.get("name"), "sector": s.get("sector") or "", "sig": sig,
            "comb": round(comb, 1), "F": round(F, 1), "P": round(P, 1), "setup": r.get("setup"),
            "entry": round(close, 2), "stop": round(stop, 2), "risk": round(risk, 2),
            "target": round(close + 2 * risk, 2) if risk > 0 else None, "why": why,
            "strong": sig == "buy" and comb >= 85}


def build(tech: dict, fund: dict) -> dict:
    fm = {s["symbol"]: s for s in fund.get("stocks", [])}
    items = []
    for r in tech.get("ranked", []):
        s = fm.get(str(r.get("symbol", "")).removesuffix(".NS"))
        if s:
            items.append(signal(r, s))
    return {"technical_date": (tech.get("metadata") or {}).get("market_data_date"),
            "fundamental_date": ((fund.get("meta") or {}).get("generated_at_ist") or "")[:10], "items": items}


def main(out: Path) -> None:
    t, f = ROOT / "outputs" / "latest.json", ROOT / "docs" / "fundamental" / "data" / "screener_results.json"
    if not (t.exists() and f.exists()):
        print("trades.json skipped (missing data)"); return
    data = build(json.loads(t.read_text(encoding="utf-8")), json.loads(f.read_text(encoding="utf-8")))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    print("trades.json:", len(data["items"]), "items")
