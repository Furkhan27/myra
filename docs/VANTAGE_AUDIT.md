# Vantage active-workspace audit (Release 3 hardening)

Scope: active Vantage frontend, delivery APIs, local data selection and refresh, watchlists, cloud evidence, paper simulation, risk sizing, historical strategy validation, protected launcher. Legacy scanner and ML code is still in the repository and was not exhaustively audited.

Changes:
- Five-strategy common-window comparison with fixed shared inputs, persisted latest run. Complete-history sample introduces retrospective selection bias, disclosed. No automated promotion. Prior marked equity risk basis for comparison and experimental standalone simulation; old baseline standalone retains initial-cash basis.
- Risk calculator includes slippage, stop fills still not guaranteed. Missing future candles after a known exit no longer exclude that exit.
- Local EOD2 recent-history importer: whole adjusted series up to 1,260 bars kept separately, no source checkout modification. Initial unchanged last OHLCV can skip already imported legacy file; this is not proof that every older row is identical. Later changed files are fully parsed; MAX range for revised cache is limited to stored recent history. Upstream local data still must be updated separately.
- Provider scheduler prioritizes tracked/paper securities and NIFTY 500, avoids redundant Yahoo fetch for current local price series, full batches at 15-minute cadence when feasible. Rate limits and missing data remain.
- Research priorities, deduplicated headlines, prefilled illustrative reference plans, invalidated sizing after inputs change, stored private notes and manual cloud reports. Reports kept at most ten per ticker and 500 total. Daily AI store unchanged. Notes never included in external evidence.
- Protected launcher restricts API to delivery routes and local holding mutations. Legacy app remains available outside protected mode. No comprehensive security or dependency audit; local OS processes trusted.
- CI offline synthetic tests do not prove live market-data coverage, UI browser behavior, provider reliability or profitability. No real order functionality. Historical catalyst archive, official bank-specific metrics, verified filings extraction, licensed real-time feeds, long-term delisted data, and prospective profitability still unresolved.

Same-session official close divergence above 1% blocks current scanner references until investigated. No official quote does not imply verification. Simulations track changed inputs per result. Added common-window synthetic DB integration coverage.
