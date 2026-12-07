# Vantage — Release 2 consolidated preview

## Run and test
Use Test_Vantage.bat, then Start_Vantage.bat. Older StockLens and MYRA launcher names remain aliases. No database reset or reimport. The launcher opens Today; click the Vantage logo to see the editorial welcome page. The current local application is not internet-safe.

## Research workflow
Research > Overview, Financials, Filings & news, AI thesis, Quant model. Real cached source dates appear in the evidence register. Financials can be fetched on demand. The style uses a warm paper palette, bronze prism V icon, editorial typography and responsive controls. No externally fetched fonts or fictitious sign-in.

## Quant
Trade planner supports single-stock Time Machine, outcome distribution, recent holdout log, portfolio holdout and rolling walk-forward selection. Walk-forward: 252 sessions training, 63 forward, four predeclared configurations, at least ten training trades, positive training mean, no trade spanning fold boundaries. The portfolio test remains a fixed-rule 70/30 test, not a rolling optimized portfolio. A missing benchmark or missing/invalid candle blocks or limits evidence; survivor bias, incomplete windows, adjusted historical prices, execution assumptions and lack of point-in-time universe remain. Fee and slippage are estimates, not an exact Indian broker tax calculator.

## Paper
Initial virtual cash ₹100,000; queue a future-session entry, cancel pending, automatically process stop/target/time exits, or queue a future-session manual exit. Active paper tickers are prioritized for price updates even if removed from watchlists. Open position marks require latest expected session and processed session, same price source and unchanged entry anchor; missing marks withhold total equity. A revised/missing history may pause a position. No actual brokerage integration. No intraday execution.

## Cloud research
Optional VANTAGE_AI_PROVIDER (groq, xai, gemini), VANTAGE_AI_MODEL, VANTAGE_AI_KEY in server environment. Legacy STOCKLENS_AI_* still supported. Launcher strips both prefixes from frontend environment. Credentials are not editable in browser. Quick mode consumes one request; deep mode atomically reserves six (five independent specialist calls, maximum two concurrent, then synthesis), from ten requests per IST day. Unused reserved attempts after failures are not refunded; no automatic retry or fallback. Explicit consent required; no holdings/watchlist/virtual ledger sent. Partial failures and specialist drafts displayed separately. Actual API access, pricing, model availability and provider privacy terms must be checked before supplying a key.

## Consolidated test checklist
1. Test_Vantage.bat; confirm exit status.
2. Today, all named watchlists, Discover, Research tabs, Portfolio, Data settings; compare preserved data.
3. Trade planner: RELIANCE.NS, 5 sessions, stop 3%, target 6%, fee 0.2%, slippage 0.1%. Run historical outcomes, walk-forward and portfolio backtest. No result due to missing evidence is a valid outcome, not a profitable strategy.
4. Paper: queue ₹10,000 allocation for one verified current ticker; verify ₹90,000 available, cancel, verify restored availability. Test automatic entry/exit on future completed sessions with virtual money; verify realized and marked equity.
5. Cloud: after configuring provider, verify quick and deep calls, remaining quota, specialist failures, no key in UI. Mock tests do not prove live provider compatibility.
6. Resize browser to mobile width; check navigation, forms and horizontally scrollable tables.

Release 1 BSE price coverage, ownership/pledging coverage, licensed feed availability, full prospective testing and hosted deployment are outstanding. Do not expose the development server or assume strategy profitability.

The mocked cloud orchestration test exercises six-call deep research, a specialist HTTP 429, partial synthesis, quick research and rejection of a second over-budget batch without network calls. Live provider testing is still necessary.

## Readability and interactive chart follow-up

INR statement and monetary display values use Cr (10,000,000 rupees) and Lakh (100,000 rupees) automatically; statement cells retain exact raw values in hover titles. No change to database units, prices or quantitative rules. Currency-unknown or non-INR statements are not relabeled INR. Charts support 1D, 1W, 1M, 3M, 6M, 1Y and ALL available history, hover/tap/keyboard crosshair, OHLC readout and line/candle switching. For 1D, explicit selection requests actual latest available completed 5-minute candles from Yahoo, cached for five minutes; not live, not guaranteed coverage, no use in trading rules. Equity curves are daily line charts only. Ranges end at latest available data. Heavy research requests report bounded in-process progress by completed stages/items, not estimated time. Other requests show an indeterminate animation. Request progress is temporary and single-process only; hosted deployment will require coordinated durable state if scaled. The activity indicator is nonblocking. Local and live provider testing remain necessary.

### Chart interaction refinement

Finance-style anchored price/date tooltip, selected-point readout, date-axis badge, pointer/keyboard/touch inspection, drag-to-compare two observations, previous available session reference for 1D, optional volume and OHLC strip. Native modal expansion with escape, zoom and earlier/later controls; chart range/style retained on closing. 1D and 5D request actual recent five-minute candles. 1W/1M/3M/6M/YTD/1Y/5Y/MAX use one stored series; up to 20,000 daily bars requested, and histories above 1,500 bars aggregated to actual weekly OHLC. Short history is disclosed. Not a Google/Groww data feed or guaranteed real-time prices. Virtual equity remains daily line-only. New pure chart math tests included in pnpm test. Live UI testing remains required.

### AI research presentation
Native Vantage-themed consent modal; cancellation makes no request. Reports use the exact public evidence packet returned with the AI response for rule checks, financial bars, historical performance and metrics. Model Markdown is rendered as escaped text with headings, bold and bullets, without executable HTML or model-generated active links. Entry/stop/target references withheld from the evidence when setup does not qualify. Reports remain session UI state, not saved permanent notes. AI outputs remain unverified. No increase in API call budget.

### Data refresh and provider stability follow-up
Online stock charts default to 1D and check for completed five-minute candles every minute while displayed. Offline automatic chart retrieval is blocked; explicit range selection can request public prices. Cached intraday data may be delayed or incomplete. Watchlist display checks cached data every 30 seconds without overlapping its own poll; priority sync attempts run two minutes after the preceding batch finishes, broader discovery batches remain hourly. Prices/news use waves of three workers; statement refresh uses two. SQLite price/news writes remain serial; statement workers use independent connections. Explicit provider throttling stops further waves for 15 minutes. Missing rule evidence is explained separately from failed filters. No full data coverage guarantee. Groq GPT-OSS requests use low reasoning effort, larger completion budgets and serialized header-aware pacing; no extra automatic retries or quota increases. Deep research may still be partial when provider limits or errors occur. Live validation remains required.
