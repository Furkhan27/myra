"""Private SQLite research journal and report history. No network calls."""
import json
from contextlib import closing
from myra_app import delivery_research as core,delivery_market as market
from myra_app.watchlist_store import write
from myra_app.delivery_evidence import TICKER
DB=core.DB
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS research_notes(ticker TEXT PRIMARY KEY,note TEXT NOT NULL,updated TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS research_reports(ticker TEXT NOT NULL,generated TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(ticker,generated));
    """)
def require(ticker):
    if not isinstance(ticker,str) or not TICKER.fullmatch(ticker):raise ValueError("Invalid research ticker")
def save_note(ticker,note,db=DB):
    require(ticker)
    if not isinstance(note,str) or len(note)>10000:raise ValueError("Notes must be at most 10,000 characters")
    with closing(market.connect(db)) as c:
        init(c)
        with write(c):
            if not note.strip():c.execute("DELETE FROM research_notes WHERE ticker=?",(ticker,))
            else:c.execute("INSERT OR REPLACE INTO research_notes VALUES (?,?,?)",(ticker,note,market.now().isoformat()))
    return {"status":"saved"}
def save_report(result,db=DB):
    ticker=result["ticker"];require(ticker)
    stamp=result["generated_at"]
    payload=json.dumps(result,allow_nan=False)
    if len(payload.encode("utf-8"))>1_000_000:raise ValueError("Report exceeds local storage limit")
    with closing(market.connect(db)) as c:
        init(c)
        with write(c):
            c.execute("INSERT OR REPLACE INTO research_reports VALUES (?,?,?)",(ticker,stamp,payload))
            # Keep at most ten versions per company, and 500 total. Notes are never pruned.
            c.execute("DELETE FROM research_reports WHERE ticker=? AND generated NOT IN (SELECT generated FROM research_reports WHERE ticker=? ORDER BY generated DESC LIMIT 10)",(ticker,ticker))
            c.execute("DELETE FROM research_reports WHERE rowid NOT IN (SELECT rowid FROM research_reports ORDER BY generated DESC LIMIT 500)")
def read(ticker,db=DB):
    require(ticker)
    with closing(market.connect(db)) as c:
        init(c)
        note=c.execute("SELECT note,updated FROM research_notes WHERE ticker=?",(ticker,)).fetchone()
        reports=[dict(r) for r in c.execute("SELECT generated,payload FROM research_reports WHERE ticker=? ORDER BY generated DESC LIMIT 10",(ticker,))]
    return {"ticker":ticker,"note":note[0] if note else "","updated":note[1] if note else None,
        "reports":[{"generated":r["generated"],"report":json.loads(r["payload"])} for r in reports]}
def delete_report(ticker,generated,db=DB):
    require(ticker)
    if not isinstance(generated,str) or len(generated)>80:raise ValueError("Invalid report identifier")
    with closing(market.connect(db)) as c:
        init(c)
        with c:c.execute("DELETE FROM research_reports WHERE ticker=? AND generated=?",(ticker,generated))
    return {"status":"deleted"}
