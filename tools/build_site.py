"""Assemble the static site (landing + /technical/ + /fundamental/) into ./site.
Used by GitHub Actions and by run_local.bat. Stdlib only (icons need cairosvg, optional)."""
from __future__ import annotations
import base64, csv, gzip, hashlib, json, lzma, re, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"


def copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def safe(sym: str) -> str:
    return sym.replace("/", "_").replace("\\", "_")


_TK = ("close", "market_cap_crore", "priority_score", "score", "rsi14", "adx14",
       "relative_strength_ratio_63", "volume_ratio_20", "distance_ema50_pct")
_FM = ("pe", "pb", "roe_pct", "roic_pct", "rev_growth_pct", "op_margin_pct", "debt_to_equity", "dcf_upside_pct")
_FS = ("composite", "compounders", "deep_value", "garp_leaders")
_FP = ("ret_1y_pct", "alpha_1y_pct")


def _pick(d: dict | None, keys) -> dict:
    out = {}
    for k in keys:
        v = (d or {}).get(k)
        if isinstance(v, bool) or v is None:
            continue
        if isinstance(v, float):
            if v != v or v in (float("inf"), float("-inf")):
                continue
            v = round(v, 4)
        out[k] = v
    return out


def build_peers(tech_rows: dict, stocks: dict, index: dict) -> None:
    """assets/peers.json: slim technical+fundamental snapshot of every stock, grouped by sector in the browser.
    Same field names as the per-stock files, so compare.html reads both with one code path."""
    rows = []
    for sym in sorted(set(tech_rows) | set(stocks)):
        t, f = tech_rows.get(sym), stocks.get(sym)
        sec = (f or {}).get("sector") or (t or {}).get("sector") or (index.get(sym) or [0, 0, ""])[2] or ""
        if sec == "Unclassified":
            sec = ""
        tt = _pick(t, _TK) if t else None
        ff = None
        if f:
            ff = _pick(f, ("price", "market_cap_cr", "red_flag_count"))
            ff["metrics"] = _pick(f.get("metrics"), _FM)
            ff["scores"] = _pick(f.get("scores"), _FS)
            ff["performance"] = _pick(f.get("performance"), _FP)
        if not (tt or ff):
            continue
        rows.append({"s": sym, "n": (f or {}).get("name") or (t or {}).get("name") or (index.get(sym) or ["", ""])[1] or "",
                     "sec": sec, "i": (f or {}).get("industry") or "", "t": tt, "f": ff})
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "assets" / "peers.json").write_text(json.dumps({"rows": rows}, separators=(",", ":")), encoding="utf-8")
    print("peer dataset:", len(rows), "stocks")


def _merge_sector_metadata(tech_rows: dict[str, dict], stocks: dict[str, dict]) -> int:
    """Fill missing technical sector/industry fields from matching fundamental records."""
    def key(symbol: str) -> str:
        return str(symbol or "").strip().upper().removesuffix(".NS")

    lookup = {key(sym): row for sym, row in stocks.items()}
    merged = 0
    for symbol, technical in tech_rows.items():
        fundamental = lookup.get(key(symbol))
        if not fundamental:
            continue
        changed = False
        for field in ("sector", "industry"):
            current = technical.get(field)
            incoming = fundamental.get(field)
            if incoming and str(incoming).strip() and (
                not current or str(current).strip().lower() in ("unclassified", "unknown", "n/a")
            ):
                technical[field] = incoming
                changed = True
        if changed:
            merged += 1
    return merged


def _refresh_technical_sector_outputs(tech: Path, tech_rows: dict[str, dict]) -> None:
    """Keep technical JSON, per-stock records and sector aggregates in sync."""
    for symbol, row in tech_rows.items():
        path = tech / "stock" / (safe(symbol) + ".json")
        if path.exists():
            path.write_text(json.dumps(row, separators=(",", ":")), encoding="utf-8")

    latest_path = tech / "latest.json"
    if not latest_path.exists():
        return
    payload = json.loads(latest_path.read_text(encoding="utf-8"))
    for collection in ("ranked", "highlighted"):
        for row in payload.get(collection, []):
            source = tech_rows.get(str(row.get("symbol", "")).removesuffix(".NS"))
            if source:
                for field in ("sector", "industry"):
                    if source.get(field) and (
                        not row.get(field) or str(row.get(field)).strip().lower() in ("unclassified", "unknown", "n/a")
                    ):
                        row[field] = source[field]
    groups: dict[str, list[dict]] = {}
    for row in payload.get("ranked", []):
        sector = row.get("sector") or "Unclassified"
        if str(sector).strip().lower() in ("unclassified", "unknown", "n/a"):
            continue
        groups.setdefault(sector, []).append(row)
    payload["sectors"] = [{
        "sector": sector,
        "stocks": len(members),
        "average_score": round(sum(float(x.get("score") or 0) for x in members) / len(members), 2),
        "above_ema50": sum(1 for x in members if float(x.get("close") or 0) > float(x.get("ema50") or 0)),
        "breakouts": sum(1 for x in members if x.get("setup") == "Breakout"),
        "pullbacks": sum(1 for x in members if x.get("setup") == "Trend pullback"),
        "strong_rs": sum(1 for x in members if float(x.get("relative_strength_ratio_63") or 0) > 1),
    } for sector, members in groups.items()]
    payload["sectors"].sort(key=lambda x: (x["average_score"], x["strong_rs"], x["stocks"]), reverse=True)
    payload.setdefault("metadata", {})["sector_metadata_source"] = "Fundamental screener; symbol-matched fallback"
    payload["metadata"]["technical_sector_classified"] = sum(
        1 for row in payload.get("ranked", [])
        if row.get("sector") and str(row["sector"]).strip().lower() not in ("unclassified", "unknown", "n/a")
    )
    latest_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def build_stock_data(tech: Path, fund: Path) -> None:
    """Per-symbol fundamental files + the NSE-wide search index (assets/symbols.json)."""
    index: dict[str, list] = {}
    tech_rows: dict[str, dict] = {}
    for f in (tech / "stock").glob("*.json") if (tech / "stock").is_dir() else []:
        r = json.loads(f.read_text(encoding="utf-8"))
        tech_rows[f.stem] = r
        index[f.stem] = [f.stem, r.get("name") or "", r.get("sector") or "", 1, 0]
    audit = ROOT / "outputs" / "universe_audit.csv"
    if audit.exists():
        with audit.open(encoding="utf-8", newline="") as fh:
            for row in csv.DictReader(fh):
                sym = str(row.get("symbol", "")).removesuffix(".NS")
                if sym and sym not in index:
                    index[sym] = [sym, row.get("name") or row.get("shortName") or "", row.get("sector") or "", 0, 0]
    stocks: dict[str, dict] = {}
    ext = ROOT / "docs" / "fundamental" / "data" / "extended.json.gz"
    if ext.exists():
        for s in json.loads(gzip.open(ext, "rt", encoding="utf-8").read()):
            stocks[s["symbol"]] = s
    main_f = ROOT / "docs" / "fundamental" / "data" / "screener_results.json"
    if main_f.exists():
        for s in json.loads(main_f.read_text(encoding="utf-8")).get("stocks", []):
            s.pop("monthly_prices", None)
            stocks[s["symbol"]] = s
    (fund / "stock").mkdir(parents=True, exist_ok=True)
    merged = _merge_sector_metadata(tech_rows, stocks)
    if merged:
        print("technical sector metadata merged:", merged, "stocks")
        _refresh_technical_sector_outputs(tech, tech_rows)
    for sym, s in stocks.items():
        (fund / "stock" / f"{safe(sym)}.json").write_text(json.dumps(s, separators=(",", ":")), encoding="utf-8")
        e = index.setdefault(sym, [sym, s.get("name") or "", s.get("sector") or "", 0, 0])
        e[4] = 1
        e[1] = e[1] or s.get("name") or ""
        e[2] = e[2] or s.get("sector") or ""
    out = sorted(index.values(), key=lambda e: e[0])
    (SITE / "assets").mkdir(parents=True, exist_ok=True)
    (SITE / "assets" / "symbols.json").write_text(json.dumps(out, separators=(",", ":")), encoding="utf-8")
    print("search index:", len(out), "symbols")
    build_peers(tech_rows, stocks, index)


def main() -> int:
    if SITE.exists():
        shutil.rmtree(SITE)
    web, out = ROOT / "web", ROOT / "outputs"
    # technical
    tech = SITE / "technical"
    copy(web / "technical.html", tech / "index.html")
    for name in ("chart-app.js", "ui.css"):
        copy(web / name, tech / "assets" / name)
    for name in ("latest.json", "latest_ranked.csv", "latest_candidates.csv", "universe_audit.csv",
                 "latest_run_metadata.json", "chart_manifest.json"):
        if (out / name).exists():
            copy(out / name, tech / name)
    if (out / "chart_data").is_dir():
        shutil.copytree(out / "chart_data", tech / "chart_data")
    if not (tech / "latest.json").exists():
        print("NOTE: outputs/latest.json missing - technical page will show a 'no data' message "
              "(run the screener or tools/make_demo_data.py).")
    # fundamental
    fund = SITE / "fundamental"
    copy(web / "fundamental.html", fund / "index.html")
    copy(web / "ui.css", fund / "assets" / "ui.css")
    data = ROOT / "docs" / "fundamental" / "data"
    if data.is_dir():
        shutil.copytree(data, fund / "data")
    parts = sorted((ROOT / "fundamental" / "payload").glob("METHODOLOGY.md.xz.b64.part-*"))
    if parts:
        enc = "".join(p.read_text(encoding="ascii").strip() for p in parts)
        (fund / "METHODOLOGY.md").write_bytes(lzma.decompress(base64.b64decode(enc)))
    # shared pages
    copy(web / "common.js", SITE / "assets" / "common.js")
    copy(web / "compare.html", SITE / "compare" / "index.html")
    copy(web / "reports.html", SITE / "reports" / "index.html")
    if (out / "stock").is_dir():
        shutil.copytree(out / "stock", tech / "stock")
    build_stock_data(tech, fund)
    copy(web / "stock.html", SITE / "stock" / "index.html")
    copy(web / "settings.html", SITE / "settings" / "index.html")
    # trades
    copy(web / "trades.html", SITE / "trades" / "index.html")
    copy(web / "ui.css", SITE / "trades" / "assets" / "ui.css")
    sys.path.insert(0, str(ROOT / "tools"))
    import signals
    signals.main(SITE / "trades" / "trades.json")
    # root
    copy(web / "landing.html", SITE / "index.html")
    for name in ("ui.css", "manifest.webmanifest", "service-worker.js", "app-icon.svg", "app-icon-maskable.svg"):
        copy(web / name, SITE / name)
    try:
        import cairosvg
        for src, dst, size in (("app-icon.svg", "app-icon-192.png", 192), ("app-icon.svg", "app-icon-512.png", 512),
                               ("app-icon-maskable.svg", "app-icon-maskable.png", 512)):
            cairosvg.svg2png(url=str(web / src), write_to=str(SITE / dst), output_width=size, output_height=size)
    except Exception as exc:  # icons are optional locally
        print("NOTE: PNG icons skipped:", exc)
    # Fresh cache name per build, so installed apps can never keep serving an older page/script mix.
    sw = SITE / "service-worker.js"
    h = hashlib.sha1()
    for p in sorted(SITE.rglob("*")):
        if p.is_file() and p.suffix in (".html", ".js", ".css") and p != sw:
            h.update(p.read_bytes())
    sw.write_text(re.sub(r'CACHE_VERSION = "[^"]*"', f'CACHE_VERSION = "{h.hexdigest()[:10]}"', sw.read_text(encoding="utf-8")), encoding="utf-8")
    print("Site built at", SITE)
    return 0


if __name__ == "__main__":
    sys.exit(main())
