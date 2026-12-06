# StockLens daily workspace

The default frontend is replaced by a lightweight, responsive light-themed workspace.
Legacy scanner source is preserved but not loaded by the default interface.

1. Launch with Start_StockLens.bat (or --offline for isolated testing).
2. Today or Watchlist > Add stocks > paste symbols separated by commas or newlines.
   Example: RELIANCE, TCS, NSE:INFY, BSE:500325. Use exact symbols/codes, not company names.
3. Enable monitoring to prioritize public watchlist symbols and retrieve cached news.
   The worker runs only while the normal backend is open; it checks in bounded hourly batches.
   News and price checks may be delayed or fail. No brokerage connection or cloud upload.
4. Review swing and long-term labels, then open a stock for the supporting metrics.
5. Trade planner: check matched historical setups and size a cash-only position;
   optionally save entry/stop/target reference levels for daily close-based review.
   Saved plans do not represent executed or paper fills. No intraday alerts or automatic orders.
6. Portfolio is local; use dummy holdings until end-to-end security validation.
7. Data & settings shows coverage, dates and errors.

Watchlist supports up to 500 unique ticker strings; syntax validation is not a proof of
listing identity. Monitoring is opt-in. Public provider receives individual symbols.
Price/session freshness blocks watchlist swing labels when the expected session is unknown
or missing. Quality data are secondary-source snapshots, not point-in-time statements.
Research thresholds are provisional and not calibrated to make a profit. No verified
earnings-calendar or regulatory disclosure feed, no independent notification when the
laptop is off, no direct Groww watchlist sync and no actual order execution.

Test_StockLens.bat runs focused offline checks and a build. Full live testing requires
provider access and local data; do not assume implementation equals verified readiness.

Branch CI is configured in .github/workflows/delivery-validation.yml for Windows focused tests and protected frontend build, plus the repository's complete pytest suite using synthetic fixtures. It requires GitHub Actions to be enabled on the fork and does not verify live market providers or the user's laptop. Today and Watchlist refresh their local view every five minutes; saved plans add their ticker to the watchlist automatically.

Named lists: see [StockLens watchlists](STOCKLENS_WATCHLISTS.md).
