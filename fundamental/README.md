# Independent Fundamental Screener

This directory preserves the Fundamental Screener supplied for integration. Its scoring and data pipeline are independent of the technical screener in `src/`.

## Run

The GitHub Actions workflow runs this screen once per weekday at 16:00 Asia/Kolkata and on manual dispatch:

```bash
python fundamental/runner.py screener --min-mcap-cr 5000 --workers 6 --output-dir docs/fundamental/data
```

The minimum market-cap threshold remains **₹5,000 crore**. The screener obtains an NSE equity universe from Yahoo Finance's market-cap-filtered Equity Screener queries, then fetches fundamentals and scores each member. Every symbol returned by the query is retained as a company record, including records with incomplete or unavailable quote/fundamental data. Missing values remain `null`; no market-cap or financial metric is fabricated.

Each record contains `data_status`, `data_issues`, and `analysis_complete`. Metadata distinguishes query-universe size, retained records, fully analysed records, incomplete records, missing records, and query-result coverage. This coverage is measured against Yahoo's query result only; it is **not an independent reconciliation against the official NSE equity list**. A run must not be described as fully NSE-wide until that reconciliation is completed.

The source methodology does not specify a pass/fail cutoff for any strategy. Strategy scores are rankings, not proof that a company qualifies; `screening_qualified` is left `null` rather than treating every evaluated company as a pass.

The existing compressed implementation remains in `payload/` and is expanded by `runner.py`. The static application is deployed at `/fundamental/`. The complete company database includes incomplete records; ranking-oriented views and sector aggregates use fully analysed records only.

No technical indicators or technical priority scores are mixed into the fundamental ranking, and the technical and fundamental workspaces do not share output datasets.
