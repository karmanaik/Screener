# Independent Fundamental Screener

The fundamental screener is kept in the compressed Python payload under `payload/` and expanded by `runner.py`. Its calculation methodology and outputs remain separate from the technical screener.

## Run

```bash
python fundamental/runner.py screener --min-mcap-cr 5000 --workers 6 --output-dir docs/fundamental/data
```

The minimum market-cap threshold remains **₹5,000 crore**. The primary universe is obtained from Yahoo Finance's NSE India equity queries filtered by market capitalisation. The previous fallback that switched to the full NSE list merely because fewer than 300 symbols were returned has been removed. A failed or empty Yahoo query now stops the run rather than publishing a misleading partial scan.

Every symbol returned by the market-cap query is retained as a company record, including when detailed quote or fundamental data is incomplete. Missing values are `null`, never fabricated. Market-cap disagreements between the universe query and the company detail quote are marked `review_required`. Query pagination stops with an error if its safety ceiling is reached before the query is demonstrably finished.

Each company record carries `data_status`, `score_status`, `pillar_coverage`, `pillar_coverage_pct`, `data_issues`, and `analysis_complete`. A numeric score is labelled provisional when one or more of the six existing scoring pillars has no observable input. Provisional and unscored records remain in the full company database but do not enter ranking-oriented summaries, movers, or sector aggregates.

The JSON metadata reports query-universe size, records retained, missing records, coverage against the Yahoo query result, complete pillar analyses, provisional/unscored records, and market-cap conflicts requiring review. This is **not an independent reconciliation against the official NSE equity list**; the run must not be described as complete NSE-wide coverage until that separate reconciliation is performed.

The original methodology does not specify a pass/fail threshold for any strategy. Strategy scores are rankings, not proof that a company qualifies; `screening_qualified` therefore remains `null` instead of treating every analysed company as a pass.

The fundamental dashboard shows the full company database by default, labels partial/unscored rows, and exports their data-quality status. The technical and fundamental screeners remain separate.
