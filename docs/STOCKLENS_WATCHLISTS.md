# StockLens — named watchlists

Launch StockLens with Start_StockLens.bat or Start_StockLens.bat --offline.
Test with Test_StockLens.bat. Old launcher names remain compatible aliases.
The project directory, GitHub repository, Python package names, environment
variables and SQLite filenames remain unchanged for compatibility.

Watchlist > New watchlist > enter a name > Create. Select the desired list,
then Add stocks to that list and paste comma- or newline-separated tickers.
The default list can be renamed but is protected from deletion. Other lists
can be renamed or deleted. Copy or move a stock using the destination chooser.
Stock research also has a destination list picker. Today includes all unique
watched tickers, not one row per list. Monitoring is global and still deduplicates
tickers. Each list has its own local research summary and cached news.

The additive migration copies existing daily_watchlist rows into My watchlist
once; old membership remains as a migration backup. No prices, portfolio or
news are deleted by this operation. Limit: 50 lists and 500 distinct tickers
across lists. Removing a stock from its final list stops watchlist priority
monitoring for it (the market catalog may still refresh it).
Deleting a list does not delete cached prices or news. No Groww login needed.

Run Test_StockLens.bat and verify multiple-list creation, targeted import,
duplicate membership, transfer, rename, delete, reload and Today deduplication.
