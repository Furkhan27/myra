# Local data setup (development preview)

Run from the MYRA repository root with Python 3.12 in the existing virtual
environment. Stop the backend before initial database changes. No personal
portfolio data, brokerage credentials, API keys or database files belong in Git.

    python -m myra_app.local_data_sync --init --indices --fundamentals --limit 50

This creates missing database tables and indexes without dropping existing data,
loads the three official NSE index membership lists (validated counts), and
retrieves a first batch of public NIFTY 500 fundamentals from Yahoo Finance.
The next run skips recently refreshed Yahoo-owned rows. Missing values remain
NULL. Currency must be INR; market cap is in rupees; float, ROE and growth
are percentages; debt/equity is a ratio. Yahoo float is a vendor estimate,
not verified promoter shareholding. The service does not update other providers'
rows or promise complete financial statement coverage.

    python -m myra_app.local_data_sync --fundamentals --limit 500

For opt-in repeated refresh while this process is running:

    python -m myra_app.local_data_sync --indices --fundamentals --limit 500 --watch

Stop with Ctrl+C. This process does not run when the computer is off.
It does not claim to be a licensed real-time feed; yfinance can be rate-limited.
Do not run competing valuation writers. Keep MYRA's original scheduler disabled
during initial testing.

Offline checks:

    python -m unittest discover -s tests -p test_local_data_sync.py

Keep your existing EOD2 dataset and SQLite databases. This branch does not fetch
new daily market prices, repair historical split restatements, or change the
advanced ranking engine. EOD2's public dataset is updated weekly; a separate
validated daily NSE ingestion and corporate-action reconciliation is needed
before enabling automatic price updates. No synthetic financial inputs are added.

The missing optional config/myra_sources.json is reported explicitly; feeds
that depend on it remain unavailable. The three configured index URLs do not
depend on that registry. Local security edits already made by the user are
not included in this branch; retain them when merging. Authentication and
dependency auditing remain separate work.
