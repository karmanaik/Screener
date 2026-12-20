# India Equity Screener

Two independent NSE research workspaces are published from this repository. The website opens with a choice:

- **Technical Screener:** [open technical workspace](https://karmanaik.github.io/books-based-india-stock-screener/technical/). Uses the existing Murphy/Elder/Pring-inspired technical methodology, its original score out of 10 and a separate 0–100 review-priority queue.
- **Fundamental Screener:** [open fundamental workspace](https://karmanaik.github.io/books-based-india-stock-screener/fundamental/). Preserves the supplied fundamental engine, its strategy modes, quality/value/growth/moat/forensic analysis, sector and historical tools, and its own portfolio/watchlist features.

The two workspaces are deliberately separate. They do not combine scores, candidate lists, data outputs, alerts, browser storage, or saved screens. The only shared elements are the public website landing page and GitHub Pages hosting.

## Deployment and schedules

GitHub Actions runs the technical screener every 30 minutes during the NSE session (weekday schedule slots from 09:15 through 15:15 Asia/Kolkata) and once more at 18:30. The fundamental screener runs on weekdays at 16:00 Asia/Kolkata. Both can also be run by manually dispatching the workflow. The generated dashboards are deployed to GitHub Pages.

- Landing page: `https://karmanaik.github.io/books-based-india-stock-screener/`
- Technical data and dashboard: `/technical/` (generated from `outputs/`)
- Fundamental data and dashboard: `/fundamental/` (generated from `docs/fundamental/data/`)

## Technical screener

The technical engine remains in `src/`. It computes EMA 20/50/200, weekly EMA 13/26, RSI 14, MACD histogram, Pring-style KST, OBV, ATR 14, ADX/DMI, average traded value, volume expansion, 63-session relative strength versus NIFTY 50, breakout and pullback structures. The original rule-based score out of 10 is unchanged. The separate review-priority rules are in `src/priority.py` and are configurable in `config.yaml`.

The priority model is a research queue, not an estimate of future return. Its first calibration used a single market snapshot and was not backtested. Yahoo Finance universe coverage is not an exchange-certified complete NSE security master, and the current source did not provide sector/industry classifications for the technical universe.

## Fundamental screener

The supplied fundamental application and screening engine are retained separately under `fundamental/`. The engine is run through `fundamental/runner.py`, and the published data is kept in `docs/fundamental/data/`. See [the fundamental methodology](https://karmanaik.github.io/books-based-india-stock-screener/fundamental/METHODOLOGY.md) for the source methodology and workspace-specific features.

Run locally (after installing the dependencies in `requirements.txt`):

```bash
python fundamental/runner.py screener --min-mcap-cr 5000 --workers 6 --output-dir docs/fundamental/data
```

## Data coverage

Both screeners cover NSE stocks with market cap ≥ ₹5,000 Cr, queried from Yahoo's screener in market-cap bands (the fundamental run falls back to NSE's symbol list). Every covered stock is searchable and has its own page. Scheduled runs skip NSE holidays.

## Test the UI locally (Windows)

Double-click `run_local.bat`, pick **1** (demo data) and your browser opens `http://localhost:8000`. On Linux/macOS: `./run_local.sh` (or `./run_local.sh live`). Use dev-tools device mode, or open `http://<your-PC-IP>:8000` on your phone. The UI is plain HTML/CSS/JS in `web/` (`ui.css`, `technical.html`, `fundamental.html`, `trades.html`, `landing.html`); `tools/build_site.py` assembles the site exactly as GitHub Actions does.

## Local technical development

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
python -m src.main --config config.yaml
python -m unittest discover -s tests -v
```

## GitHub Pages setup

In **Settings → Pages**, select **GitHub Actions** as the deployment source. The workflow builds separate `/technical/` and `/fundamental/` subdirectories under the Pages artifact. Generated outputs are public because this is a public repository.

## Data and use limitations

Yahoo Finance data availability, completeness, and classification coverage are not guaranteed. Each screen is a rule-based research tool, not a buy/sell recommendation. Verify financial statements, company disclosures, price data and assumptions independently before making decisions. Outputs on GitHub Pages are public; do not commit secrets, API keys, private account details or personal data.
