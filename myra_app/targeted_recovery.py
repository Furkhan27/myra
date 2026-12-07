"""Explicit public ticker retry; respect worker lock and provider cooldown."""
from contextlib import closing
from myra_app import delivery_market as market,delivery_research as core,release1_data as data
from myra_app.provider_batch import cooling
from myra_app.delivery_evidence import refresh
DB=core.DB
def recover(ticker,db=DB):
    if not market.LOCK.acquire(blocking=False):raise ValueError("Market refresh already running. Retry after current batch.")
    try:
        if cooling():raise ValueError("Provider cooldown active; cached data retained.")
        with closing(market.connect(db)) as c:
            data.init(c)
            if not c.execute("SELECT 1 FROM securities WHERE ticker=? AND active=1",(ticker,)).fetchone():
                raise ValueError("Verify the ticker in the exchange catalog first.")
            if not data.due(c,"manual_recovery:"+ticker,.25):
                raise ValueError("This ticker was retried within 15 minutes.")
            data.attempt(c,"manual_recovery:"+ticker)
            prices=market.refresh_batch(c,limit=1,only_ticker=ticker)
            evidence=None
            if not cooling():
                try:
                    evidence=refresh(ticker,db)
                    err="; ".join(str(x) for x in evidence.get("errors",{}).values())[:240] or None
                    if not any(evidence.get("statements",{}).values()):err=err or "No annual statement rows returned"
                    data.attempt(c,"statements_v2:"+ticker,err)
                except Exception as exc:
                    err=str(exc)[:240]
                    data.attempt(c,"statements_v2:"+ticker,err)
            else:err="Provider cooldown; financial retry skipped"
            return {"prices":prices,"statement_error":err,"statement_periods":len((evidence or {}).get("statements",{}).get("income",[])),"note":"Provider checks completed; missing inputs may remain."}
    finally:market.LOCK.release()
