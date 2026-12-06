# Consolidated delivery preview

Stop previous frontend and backend. Run Start_MYRA.bat. It starts a loopback
proxy and API with a random per-launch token and a bounded public market
refresh worker. Start_MYRA.bat --offline disables the new worker.
No changes to the existing EOD2 files or original DB price rows. The older
scheduler stays off. The new independent daily cache stores one-year Yahoo
daily series (never merges price vendors), current exchange catalog and
fundamental snapshots. Discovery deduplicates by ISIN, preferring NSE.
Catalog responses are validated; coverage and errors are shown on Home.
Hourly batches of up to 80 public securities do not guarantee complete daily
coverage. BSE codes and provider availability need live verification. No delivery quantities are fabricated. An independent official NSE report
reader checks the last 46 calendar days in bounded batches, verifies report
dates and delivery ratios, and joins ratios (not raw share counts) to newer
Yahoo daily series. Original EOD2 data must still be refreshed separately
for legacy scanners/charts. The exchange endpoint has not been live-tested.
No real-time feed, broker, leverage, intraday, F&O or order execution.

Swing and long-term screens have provisional stricter rules. Stock research
uses local data and optionally sends only public stock evidence to a local
Ollama model selected by the user. No cloud AI fallback or formal multi-agent system yet. Public news and
annual income, balance sheet, cash flow evidence may be fetched on demand;
provider dates, currency, sources and missing fields are disclosed. Financial
snapshots and annual statements are not independently audited by MYRA.
Historical replay is next-open, setup-conditioned, non-overlapping per
symbol; bootstrap means and 10,000 empirical path-outcome resamples only
when at least 20 windows. Not a calibrated Monte Carlo path forecast or
point-in-time portfolio backtest.

Security: proxy token is not sent to frontend JS; direct backend access is
blocked during protected launch. Cross-site origin and host restrictions
apply. Explicit portfolio live refresh is disabled in protected mode;
cached holdings remain usable, and automatic industry lookup is disabled.
Other same-user processes remain trusted. Legacy routes remain; this is
not a full audit, encrypted database, or multi-user authorization system.
Use dummy holdings until portfolio and dependency audits are complete.

Run offline regression tests:
    .venv\Scripts\python.exe -m unittest discover -s tests -p "test_delivery*.py" -v
    .venv\Scripts\python.exe -m unittest discover -s tests -p test_cached_delivery_fundamentals.py -v
    .venv\Scripts\python.exe -m unittest discover -s tests -p test_local_data_sync.py -v
    .venv\Scripts\python.exe -m unittest discover -s tests -p test_multibagger_route_contract.py -v

Use pnpm.cmd build in myra_web to check frontend compilation. Run the
protected launcher and verify Home coverage, screens, stock brief, replay,
position sizing and dummy portfolio. Ollama is optional; install a model
separately if desired. No automatic dependency installs.

Remaining: live NSE report verification and corporate-action
reconciliation, source-verified financial statements/news/promoter data,
complete BSE/NSE coverage, validated portfolio backtest and calibrated
models, security/dependency and end-to-end validation.

Focused portfolio uses the existing holdings store, reads only local prices, prefers the latest official NSE closing report when available, and withholds totals when any quote is absent. Legacy portfolio analytics remain available by direct route but are not validated. Edit/remove actions change the tracker only, not broker orders.

For the consolidated Windows test pass, run Test_MYRA.bat from PowerShell. It runs focused offline tests and builds using the protected Vite configuration. It does not contact data providers or run a live database migration. Use Start_MYRA.bat --offline first for isolated UI checks, or Start_MYRA.bat for public-market synchronization.
