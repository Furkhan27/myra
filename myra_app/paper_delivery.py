"""Persistent single-user virtual cash ledger; no brokerage connections."""
import uuid
from contextlib import closing
from myra_app import delivery_research as core,delivery_market as market
from myra_app import delivery_intelligence as intel,release1_data as data,quant_rules as q
from myra_app.watchlist_rules import parse_symbols
from myra_app.watchlist_store import write

DB=core.DB
CAPITAL=100000.0

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS paper_orders(
      id TEXT PRIMARY KEY,ticker TEXT NOT NULL,created TEXT NOT NULL,after_date TEXT NOT NULL,
      allocation REAL NOT NULL,horizon INTEGER NOT NULL,stop_pct REAL NOT NULL,target_pct REAL NOT NULL,
      fee REAL NOT NULL,slippage REAL NOT NULL,status TEXT NOT NULL,qty INTEGER,
      entry_date TEXT,entry REAL,entry_raw REAL,source TEXT,stop REAL,target REAL,
      cost REAL,exit_date TEXT,exit REAL,proceeds REAL,reason TEXT,note TEXT
    )""")
    # Concurrent startup-safe additive migration.
    with write(c):
        cols={r[1] for r in c.execute("PRAGMA table_info(paper_orders)")}
        for col in ("exit_requested","processed_date"):
            if col not in cols:
                c.execute("ALTER TABLE paper_orders ADD COLUMN "+col+" TEXT")

def balance(rows):
    cash=CAPITAL+sum((p["proceeds"] or 0)-(p["cost"] or 0) for p in rows if p["status"]=="closed")
    cash-=sum(p["cost"] or 0 for p in rows if p["status"]=="open")
    reserved=sum(p["allocation"] for p in rows if p["status"]=="pending")
    return cash,reserved

def queue(payload,db=DB):
    tickers,bad=parse_symbols(str(payload.get("ticker","")))
    if bad or len(tickers)!=1:
        raise ValueError("Enter one valid NSE or BSE ticker.")
    t=tickers[0]
    values=[payload.get(k,d) for k,d in (("allocation",10000),("horizon",5),("stop_pct",3),("target_pct",6),("fee_pct",.2),("slippage_pct",.1))]
    if any(not isinstance(v,(int,float)) or isinstance(v,bool) or q.finite(v) is None for v in values):
        raise ValueError("Enter valid numeric fields.")
    allocation,horizon,stop,target,fee,slippage=values
    q.validate(horizon,stop,target,fee,slippage)
    if not 100<=allocation<=CAPITAL:
        raise ValueError("Allocation must be ₹100–₹100,000.")
    # No backdated entries: the order can only fill on a session after today IST.
    from myra_app.delivery_watchlist import expected_session,add
    rows,source=intel.bars_for(t,db,65)
    expected=expected_session()
    if not expected or not rows or rows[-1][0]!=expected:
        raise ValueError("A completed current-session price is required.")
    with closing(market.connect(db)) as c:
        init(c)
        if data.identity(c,t,True)["status"]=="Inactive in catalog":
            raise ValueError("Inactive security.")
        with write(c):
            existing=[dict(r) for r in c.execute("SELECT * FROM paper_orders")]
            cash,reserved=balance(existing)
            if len(existing)>=1000 or sum(r["status"] in ("pending","open") for r in existing)>=10:
                raise ValueError("Paper ledger limit reached (10 active, 1000 total).")
            if any(r["ticker"]==t and r["status"] in ("pending","open") for r in existing):
                raise ValueError("An active paper trade already exists for this ticker.")
            if allocation>cash-reserved+1e-8:
                raise ValueError("Insufficient unreserved virtual cash.")
            now=market.now()
            ident=uuid.uuid4().hex
            c.execute("""INSERT INTO paper_orders(id,ticker,created,after_date,allocation,horizon,stop_pct,target_pct,fee,slippage,status)
                VALUES(?,?,?,?,?,?,?,?,?,?,'pending')""",(ident,t,now.isoformat(),now.date().isoformat(),allocation,int(horizon),stop,target,fee,slippage))
    # Watchlist addition is optional; no financial/account data is transmitted.
    try:
        add(t,db)
    except ValueError:
        pass
    return {"id":ident,"status":"pending"}

def cancel(ident,db=DB):
    with closing(market.connect(db)) as c:
        init(c)
        with write(c):
            if c.execute("UPDATE paper_orders SET status='cancelled',reason='user_cancelled' WHERE id=? AND status='pending'",(ident,)).rowcount!=1:
                raise ValueError("Only pending paper entries can be cancelled.")

def request_exit(ident,db=DB):
    """Close only at a future open; never retroactively select a favorable price."""
    with closing(market.connect(db)) as c:
        init(c)
        with write(c):
            if c.execute("UPDATE paper_orders SET exit_requested=? WHERE id=? AND status='open' AND exit_requested IS NULL",
                         (market.now().date().isoformat(),ident)).rowcount!=1:
                raise ValueError("Only an open paper position without a queued exit can be closed.")


def active_tickers(c):
    if not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='paper_orders'").fetchone():
        return []
    return [r[0] for r in c.execute("SELECT DISTINCT ticker FROM paper_orders WHERE status IN ('pending','open')")]


def advance(p,lookup,source,days):
    """Pure lifecycle update. Completed market sessions only; no skipped gaps."""
    p=dict(p)
    if p["status"] not in ("pending","open"):
        return p
    if p["status"]=="pending":
        eligible=[d for d in days if d>p["after_date"]]
        if not eligible:
            p["note"]="Waiting for the next completed trading session."
            return p
        first=eligible[0]
        bar=q.candle(lookup.get(first))
        if not bar:
            p["note"]="Missing next-session candle; waiting, not backfilling a different entry."
            return p
        buy,stop,target=q.enter(bar,p["stop_pct"],p["target_pct"],p["slippage"])
        unit=q.cost(buy,p["fee"])
        qty=int(p["allocation"]/unit)
        if not qty:
            p.update(status="cancelled",reason="insufficient_allocation",note="Allocation cannot buy one share.")
            return p
        p.update(status="open",entry_date=first,entry=buy,entry_raw=bar[0],source=source,
                 stop=stop,target=target,qty=qty,cost=qty*unit,note=None)
    anchor=q.candle(lookup.get(p["entry_date"]))
    if p["entry_date"] not in days or p["source"]!=source or anchor is None or abs(anchor[0]-p["entry_raw"])>max(.0001,abs(p["entry_raw"])*1e-6):
        p["note"]="Price source or entry history changed; automatic simulation paused."
        return p
    p["note"]=None
    for i,d in enumerate(d for d in days if d>=p["entry_date"]):
        bar=q.candle(lookup.get(d))
        if not bar:
            p["note"]="Missing candle on "+d+"; simulation paused."
            return p
        p["processed_date"]=d
        # Any already-triggered gap stop/target takes priority. A user exit is otherwise at open.
        if p.get("exit_requested") and d>p["exit_requested"] and p["stop"]<bar[0]<p["target"]:
            outcome=("manual_exit",bar[0])
        else:
            outcome=q.exit_bar(bar,p["stop"],p["target"],i+1>=p["horizon"])
        if outcome:
            reason,raw=outcome
            p.update(status="closed",exit_date=d,exit=raw*(1-p["slippage"]/100),
                     proceeds=p["qty"]*q.sale(raw,p["slippage"],p["fee"]),reason=reason)
            return p
    return p

def refresh(db=DB):
    from myra_app.delivery_watchlist import expected_session
    expected=expected_session()
    if not expected:return
    with closing(market.connect(db)) as c,closing(core.ro("myra_technical.db",db)) as tech:
        init(c)
        days=sorted(d for d in data.benchmark(c) if d<=expected)
        # Do not simulate on an incomplete or stale benchmark calendar.
        if not days or days[-1]!=expected:return
        with write(c):
            for row in c.execute("SELECT * FROM paper_orders WHERE status IN ('pending','open')").fetchall():
                p=dict(row)
                rows,source=intel.bars_for(p["ticker"],db,1260,(tech,c))
                if not days or p["after_date"]<days[0] and p["status"]=="pending":
                    continue
                updated=advance(p,{r[0]:r for r in rows},source,days)
                cols=("status","qty","entry_date","entry","entry_raw","source","stop","target","cost","exit_date","exit","proceeds","reason","note","processed_date")
                c.execute("UPDATE paper_orders SET "+",".join(k+"=?" for k in cols)+" WHERE id=?",
                          (*[updated.get(k) for k in cols],p["id"]))

def dashboard(db=DB):
    with closing(market.connect(db)) as c:
        init(c)
        rows=[dict(r) for r in c.execute("SELECT * FROM paper_orders ORDER BY created DESC")]
    cash,reserved=balance(rows)
    from myra_app.delivery_watchlist import expected_session
    expected=expected_session()
    marks=[]
    for r in rows:
        if r["status"]!="open":
            continue
        candles,source=intel.bars_for(r["ticker"],db,1260)
        last=candles[-1] if candles else None
        anchor=next((x for x in candles if x[0]==r["entry_date"]),None)
        a=q.candle(anchor)
        price=q.candle(last)
        valid=bool(expected and last and last[0]==expected and source==r["source"] and a and price and
                   abs(a[0]-r["entry_raw"])<=max(.0001,abs(r["entry_raw"])*1e-6) and not r["note"] and r.get("processed_date")==expected)
        value=r["qty"]*q.sale(price[3],r["slippage"],r["fee"]) if valid else None
        r.update(mark_date=last[0] if last else None,mark_value=round(value,2) if value is not None else None,
                 unrealized_pnl=round(value-r["cost"],2) if value is not None else None)
        marks.append(value)
    complete=all(v is not None for v in marks)
    equity=cash+sum(marks) if complete else None
    closed=[r for r in rows if r["status"]=="closed"]
    return {"capital":CAPITAL,"cash":round(cash,2),"reserved":round(reserved,2),"available":round(cash-reserved,2),
            "realized_pnl":round(sum(r["proceeds"]-r["cost"] for r in closed),2),
            "equity":round(equity,2) if equity is not None else None,"unrealized_pnl":round(sum(r["unrealized_pnl"] for r in rows if r["status"]=="open"),2) if complete else None,"marked_positions":sum(v is not None for v in marks),"open_positions":len(marks),"orders":rows,"note":"Virtual ledger, ₹100,000 starting cash. Entries only after creation date, using next completed daily open plus slippage; no real orders. Stops are simulated, not guaranteed. Missing candles or source changes pause processing."}
