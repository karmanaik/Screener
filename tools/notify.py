"""Telegram alert for NEW Buy/Sell signals. Needs repo secrets TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID."""
import json, os, sys
from pathlib import Path
import requests

tok, chat = os.getenv("TELEGRAM_BOT_TOKEN"), os.getenv("TELEGRAM_CHAT_ID")
cur_path = Path("site/trades/trades.json")
if not (tok and chat and cur_path.exists()):
    sys.exit(0)
cur = json.loads(cur_path.read_text(encoding="utf-8"))["items"]
prev = {}
try:
    import yaml
    base = yaml.safe_load(open("config.yaml"))["output"]["site_url"].rsplit("technical", 1)[0]
    r = requests.get(base + "trades/trades.json", timeout=15)
    if r.ok:
        prev = {i["sym"]: i["sig"] for i in r.json()["items"]}
except Exception as exc:
    print("previous snapshot unavailable:", exc)
if not prev:
    sys.exit(0)  # first run: avoid a flood
new = [i for i in cur if i["sig"] in ("buy", "sell") and prev.get(i["sym"]) != i["sig"]]
if not new:
    sys.exit(0)
lines = [f"{'BUY' if i['sig']=='buy' else 'SELL'} {i['sym']}  score {i['comb']}  entry {i['entry']}  stop {i['stop']}" for i in new[:25]]
requests.post(f"https://api.telegram.org/bot{tok}/sendMessage", data={"chat_id": chat, "text": "\n".join(lines)}, timeout=20)
print("sent", len(lines))
