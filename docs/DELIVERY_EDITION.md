# Focused delivery edition (preview)

Use Start_MYRA.bat after installing dependencies and stopping older instances.
The launcher binds both services to loopback, keeps the original scheduler off,
and starts the existing dashboard with a focused Home, Swing, Long-term,
Research & Risk, Portfolio, and selected chart/scanner/data links. The legacy
routes are retained for compatibility except the fabricated Ghost Simulator
route, which redirects to historical replay.

The new screens read existing SQLite files without network or portfolio access.
They are transparent rules, not trained predictions. Current scope is NIFTY 500.
The quality filter is a preliminary positive-metric screen, not a valuation
recommendation. Market dates and snapshot retrieval dates are displayed.
Historical replay uses non-overlapping observed windows, not Monte Carlo or
setup-conditioned probabilities. Cost inputs are estimates. No brokerage
execution, leverage or intraday functionality is added.

The Day Trader Skill (MIT, https://github.com/Jakeschincariol/day-trader-skill)
inspired replay and risk workflow; this implementation is independently written.

Validation: python -m unittest discover -s tests -p test_delivery_research.py
Frontend: cd myra_web; pnpm.cmd build
The full system, live feeds, BSE-only coverage, point-in-time financials,
automatic price catch-up, AI research and authentication remain unvalidated or
unimplemented. Do not treat preview scores as trading signals.
