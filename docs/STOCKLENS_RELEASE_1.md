# StockLens Release 1 — Market Intelligence preview

Pull the feature/local-data-setup branch, stop older processes, run Test_StockLens.bat, then Start_StockLens.bat --offline for UI checks. Run normally to enable public-provider refresh. No data reimport or LLM installation needed. Existing data and watchlists stay in their original databases.

## What changed

- Identity: exchange catalog match / inactive / local history only / unverified, plus local company-name and ticker search. No silent symbol replacement.
- Watchlist and Discover use shared completed-session swing rules: 20/50-day trend, positive returns, volume/liquidity/volatility, 20-session excess return vs date-aligned NIFTY 50, nearby prior high and technically valid reference stop. Sector comparison is a sample of current NIFTY 500 peers, not a sector index. Delivery change is contextual, not mandatory. Reference targets use 2R before costs; not predictions.
- Market benchmark downloaded into the separate Yahoo cache, never merged with EOD2. Missing benchmark blocks swing matches.
- Long-term filters require cached multi-year annual statements, CAGR, operating and free cash flow, and approximate ROCE. Financial-sector firms require separate analysis and are not classified as long-term quality matches yet.
- Annual and quarterly statements, estimated earnings dates, dividends/splits and deduplicated news are retrieved from Yahoo on demand or in bounded batches for monitored names. Period ends and retrieval dates differ from filing release dates. Not audited statement verification.
- NSE public web filing checks include recent announcements, corporate actions and matched promoter/public filings, with attempted-check status. Existing institutional and pledge sidecar data are displayed if present, not newly sourced. BSE official filing ingestion is not implemented. Web endpoints can fail or change; no guarantee of coverage or redistribution rights.
- New UI fields and provider diagnostics, no extra navigation.

## Validation and limitations

Regression tests cover date alignment, stale/missing benchmark, technical references, annual trends, matching exchange filings and safe links. A synthetic SQLite integration checks that watchlist and Discover use the same session and swing rules. Annual cash-flow periods must end on the latest income-statement period and statement currency must be INR. The branch-level Windows workflow builds/tests the app if enabled. The full local installation and real feeds still require validation. A new shortlisting rule is not evidence of profitable performance. The existing Trade planner replays the earlier baseline momentum strategy, not this new strategy; Release 2 will implement versioned out-of-sample portfolio backtesting before performance claims.

## Future hosted deployment

Keep all provider calls server-side. The current launcher remains loopback-only, not internet-safe. Before any public hosting: create an authenticated HTTPS deployment, restrict routes, use a single background worker with durable job coordination, persistent storage/backups, secret management, access controls and dependency audit. Consider private VPN access for a single user. Do not expose the current dev server. Check provider licenses/usage limits before server deployment. Cloud LLM support belongs to Release 2: configurable provider/model, server-held API key, budget/rate limits, evidence-only requests and no broker or holdings data sent by default. Do not assume any free API tier will remain available. No cloud key is required by Release 1.

## Release 1.1 reliability fixes

Statement parsing now accepts raw and formatted financial field names, discards empty periods, and queues re-fetches using a new versioned attempt key. Four monitored and two broader preliminary quality names may be checked per cycle. Exact duplicate normalized headlines are removed at retrieval. BSE code 540693 uses its Yahoo vendor alias SHISHIND.BO while preserving canonical database identity. Trade reference levels are shown only for qualifying setups. The optional repair_watchlist.py command accepts explicit OLD=NEW pairs, previews by default and checks the target against the local exchange catalog before applying. It does not rewrite trade plans, prices, portfolio holdings or unrelated watchlist entries. Real financial data and provider coverage remain subject to local validation.

### BSE provider mapping follow-up

Ten verified BSE security codes are mapped to their Yahoo company quote tickers at the provider boundary. A versioned per-alias marker requeues those price and statement attempts once, retaining stored prices, headlines and memberships. Watchlist displays BSE company names where known, provider tickers and failed-check hints. Stock research refreshes both the brief and the watchlist assessment after requesting evidence. Mapping a vendor ticker does not guarantee the provider returns enough history, current prices or usable statements. Seacoast is not automatically remapped or classified as tradable: its BSE security 542753 was subject to suspension, and no verified active listing is present in the user's catalog. See https://exchangecirculars.com/circulars/bse/2025/bse-2025-12-12-4bc5616a8361ef03-discontinuation-of-weekly-trading-in-securities-of-companies-suspended-for-non-c/ .
