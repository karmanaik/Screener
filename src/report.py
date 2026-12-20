from __future__ import annotations

import csv
import html
import json
import math
import shutil
from pathlib import Path
from urllib.parse import quote
from typing import Any


def _sanitize(value: Any) -> Any:
    """Recursively replace NaN/inf with None so every JSON output is strictly valid.

    Python's json module emits bare NaN/Infinity, which JSON.parse() in the browser
    rejects, blanking the whole dashboard."""
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {k: _sanitize(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_sanitize(v) for v in value]
    return value


def write_outputs(
    rows: list[dict[str, Any]],
    audit_rows: list[dict[str, Any]],
    metadata: dict[str, Any],
    config: dict[str, Any],
    chart_histories: dict[str, Any] | None = None,
    previous_snapshot: dict[str, Any] | None = None,
    extra_rows: list[dict[str, Any]] | None = None,
) -> Path:
    out_dir = Path(config["output"].get("directory", "outputs"))
    out_dir.mkdir(parents=True, exist_ok=True)
    threshold = int(config["screen"].get("min_score_to_highlight", 5))
    highlighted = [row for row in rows if row["score"] >= threshold]

    def write_csv(path: Path, data: list[dict[str, Any]]) -> None:
        if not data:
            path.write_text("", encoding="utf-8")
            return
        keys = list(dict.fromkeys(k for item in data for k in item.keys()))
        with path.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.DictWriter(handle, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            writer.writerows(data)

    write_csv(out_dir / "latest_ranked.csv", rows)
    write_csv(out_dir / "latest_candidates.csv", highlighted)
    write_csv(out_dir / "universe_audit.csv", audit_rows)

    chart_count = _write_chart_data(out_dir, chart_histories or {})
    _write_stock_files(out_dir, list(rows) + list(extra_rows or []))
    changes = _build_changes(rows, previous_snapshot)
    sectors = _build_sector_summary(rows)

    payload = {
        "metadata": metadata,
        "screen_definition": {
            "min_market_cap_inr": _floor(config),
            "min_market_cap_crore": _floor(config) / 10_000_000,
            "minimum_score_to_highlight": threshold,
        },
        "ranked": rows,
        "highlighted": highlighted,
        "changes": changes,
        "sectors": sectors,
        "chart_data_count": chart_count,
    }
    payload = _sanitize(payload)
    (out_dir / "latest.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str, allow_nan=False),
        encoding="utf-8",
    )
    _write_dashboard(out_dir / "latest_dashboard.html", payload, threshold)
    _write_simple_report(out_dir / "latest.html", rows, highlighted, metadata, threshold)

    if config["output"].get("keep_daily_archive", True):
        date_tag = metadata["run_date_ist"]
        archive = out_dir / "archive" / date_tag
        archive.mkdir(parents=True, exist_ok=True)
        for name in (
            "latest_ranked.csv", "latest_candidates.csv", "universe_audit.csv",
            "latest.json", "latest.html", "latest_dashboard.html",
        ):
            source = out_dir / name
            if source.exists():
                (archive / name.replace("latest", date_tag)).write_bytes(source.read_bytes())
    return out_dir



def _floor(config: dict[str, Any]) -> int:
    u = config["universe"]
    return int(u.get("screen_min_market_cap_inr", u["min_market_cap_inr"]))


def _write_stock_files(out_dir: Path, all_rows: list[dict[str, Any]]) -> None:
    """One small JSON per symbol so any NSE stock can be opened, screened or not."""
    d = out_dir / "stock"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    for row in all_rows:
        base = str(row.get("symbol", "")).removesuffix(".NS").replace("/", "_").replace("\\", "_")
        if base:
            (d / f"{base}.json").write_text(
                json.dumps(_sanitize(row), separators=(",", ":"), default=str, allow_nan=False), encoding="utf-8")


def _write_chart_data(out_dir: Path, histories: dict[str, Any]) -> int:
    """Write compact, per-symbol OHLCV files for lazy chart loading on GitHub Pages."""
    chart_dir = out_dir / "chart_data"
    if chart_dir.exists():
        shutil.rmtree(chart_dir)
    chart_dir.mkdir(parents=True, exist_ok=True)

    manifest: dict[str, str] = {}
    for symbol, frame in histories.items():
        if frame is None or frame.empty:
            continue
        bars = []
        tail = frame.tail(520)
        for timestamp, row in tail.iterrows():
            values = [row.get("Open"), row.get("High"), row.get("Low"), row.get("Close"), row.get("Volume")]
            try:
                o, h, low, close, volume = [float(v) for v in values]
            except (TypeError, ValueError):
                continue
            if not all(math.isfinite(v) for v in (o, h, low, close, volume)):
                continue
            bars.append([
                timestamp.date().isoformat(),
                round(o, 4), round(h, 4), round(low, 4), round(close, 4),
                int(max(0, volume)),
            ])
        if not bars:
            continue
        # Disk name is the raw symbol (e.g. "M&M.NS.json"); the manifest/URL form is
        # percent-encoded so the browser request decodes back to this exact file name.
        # (Previously the file itself was written as "M%26M.NS.json" and 404'd.)
        disk_name = symbol.replace("/", "_").replace("\\", "_") + ".json"
        filename = quote(disk_name, safe="")
        (chart_dir / disk_name).write_text(
            json.dumps({"symbol": symbol, "bars": bars}, separators=(",", ":")),
            encoding="utf-8",
        )
        manifest[symbol] = "chart_data/" + filename

    (out_dir / "chart_manifest.json").write_text(
        json.dumps({"symbols": manifest, "bar_limit": 520}, separators=(",", ":")),
        encoding="utf-8",
    )
    return len(manifest)


def _build_changes(
    rows: list[dict[str, Any]],
    previous_snapshot: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    previous_rows = (previous_snapshot or {}).get("ranked") or []
    old_by_symbol = {row.get("symbol"): row for row in previous_rows}
    previous_has_priority = any("priority_status" in row for row in previous_rows)
    changes: list[dict[str, Any]] = []
    for rank, row in enumerate(rows, start=1):
        symbol = row.get("symbol")
        old = old_by_symbol.get(symbol)
        current_priority_rank = row.get("priority_rank")
        if old is None:
            if row.get("priority_status") == "Priority":
                changes.append({
                    "symbol": symbol, "name": row.get("name"), "rank": rank,
                    "type": "New priority candidate",
                    "detail": f"Newly tracked and entered priority band · {row.get('priority_score', 0)}/100",
                    "score_change": None, "rank_change": None,
                })
            continue

        score_change = int(row.get("score", 0)) - int(old.get("score", 0))
        setup_changed = row.get("setup") != old.get("setup")
        old_status = old.get("priority_status")
        new_status = row.get("priority_status")
        priority_changed = previous_has_priority and old_status != new_status
        prior_rank = old.get("priority_rank") if previous_has_priority else None
        rank_change = (
            int(prior_rank) - int(current_priority_rank)
            if prior_rank is not None and current_priority_rank is not None
            and old_status == "Priority" and new_status == "Priority"
            else None
        )

        if priority_changed:
            if new_status == "Priority":
                kind = "Entered priority band"
                detail = f"Priority score {row.get('priority_score')} · book score {row.get('score')}/10"
            elif old_status == "Priority":
                kind = "Left priority band"
                detail = f"Priority score {old.get('priority_score')} → {row.get('priority_score')} · now {new_status}"
            else:
                kind = "Priority band changed"
                detail = f"{old_status} → {new_status}"
        elif setup_changed:
            kind = "Setup changed"
            detail = f"{old.get('setup', 'Unknown')} → {row.get('setup', 'Unknown')}"
        elif score_change:
            kind = "Score improved" if score_change > 0 else "Score weakened"
            detail = f"Book score {old.get('score')} → {row.get('score')}"
        elif rank_change is not None and abs(rank_change) >= 5:
            kind = "Priority rank moved"
            detail = f"Priority rank {prior_rank} → {current_priority_rank}"
        else:
            continue

        changes.append({
            "symbol": symbol, "name": row.get("name"), "rank": rank,
            "type": kind, "detail": detail,
            "score_change": score_change, "rank_change": rank_change,
        })
    order = {
        "Entered priority band": 0, "New priority candidate": 1,
        "Left priority band": 2, "Priority band changed": 3,
        "Setup changed": 4, "Score improved": 5,
        "Score weakened": 6, "Priority rank moved": 7,
    }
    changes.sort(key=lambda x: (order.get(x["type"], 9), -(x.get("score_change") or 0), x["rank"]))
    return changes[:80]


def _build_sector_summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        sector = row.get("sector") or "Unclassified"
        if sector == "Unclassified":
            continue
        groups.setdefault(sector, []).append(row)
    result = []
    for sector, members in groups.items():
        result.append({
            "sector": sector,
            "stocks": len(members),
            "average_score": round(sum(float(x.get("score", 0)) for x in members) / len(members), 2),
            "above_ema50": sum(1 for x in members if float(x.get("close") or 0) > float(x.get("ema50") or 0)),
            "breakouts": sum(1 for x in members if x.get("setup") == "Breakout"),
            "pullbacks": sum(1 for x in members if x.get("setup") == "Trend pullback"),
            "strong_rs": sum(1 for x in members if (x.get("relative_strength_ratio_63") or 0) > 1),
        })
    return sorted(result, key=lambda x: (x["average_score"], x["strong_rs"], x["stocks"]), reverse=True)

def _write_simple_report(
    path: Path,
    rows: list[dict[str, Any]],
    highlighted: list[dict[str, Any]],
    metadata: dict[str, Any],
    threshold: int,
) -> None:
    def table(data: list[dict[str, Any]]) -> str:
        cols = [
            ("symbol", "Symbol"), ("market_cap_crore", "Mcap ₹Cr"), ("close", "Close"),
            ("score", "Score"), ("setup", "Setup"), ("rsi14", "RSI"),
            ("volume_ratio_20", "Vol ×"), ("relative_strength_ratio_63", "RS 63d"),
            ("atr14", "ATR"), ("atr_stop_estimate", "ATR stop"),
        ]
        result = "<table><thead><tr>" + "".join(f"<th>{label}</th>" for _, label in cols) + "</tr></thead><tbody>"
        for item in data:
            result += "<tr>" + "".join(
                f"<td>{html.escape(str(item.get(key, '')))}</td>" for key, _ in cols
            ) + "</tr>"
        return result + "</tbody></table>"

    body = (
        "<!doctype html><html><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        "<title>Books-based India Technical Screener</title>"
        "<style>body{font:14px/1.5 system-ui;margin:28px;color:#202b32;background:#f5f7f8}"
        "main{max-width:1200px;margin:auto}section{background:#fff;border:1px solid #e1e7ea;border-radius:12px;padding:18px;margin:14px 0}"
        "table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:left;padding:8px;border-bottom:1px solid #edf0f2}th{background:#f5f7f8}</style>"
        "</head><body><main><h1>Books-based India Technical Screener</h1>"
        f"<p>Run {html.escape(metadata['run_date_ist'])} · Market data {html.escape(str(metadata.get('market_data_date')))} · "
        f"Yahoo NSE equities ≥ ₹5,000 crore · {len(rows)} ranked · {len(highlighted)} highlighted (score ≥ {threshold})</p>"
        "<section><h2>Highlighted candidates</h2>"
        + (table(highlighted) if highlighted else "<p>No candidates met the score threshold.</p>")
        + "</section><section><h2>All ranked candidates</h2>" + table(rows)
        + "</section><p>Research shortlist only. Not a buy/sell instruction. Yahoo screener coverage is not an exchange-certified full NSE security master.</p>"
        "</main></body></html>"
    )
    path.write_text(body, encoding="utf-8")


def _write_dashboard(path: Path, payload: dict[str, Any], threshold: int) -> None:
    """The dashboard is a static page (web/technical.html) that fetches latest.json."""
    template = Path(__file__).resolve().parent.parent / "web" / "technical.html"
    shutil.copyfile(template, path)
