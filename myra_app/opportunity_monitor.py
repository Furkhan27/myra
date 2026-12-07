"""Local prospective experiments and alerts. No broker, no automatic real trade."""
import json
from contextlib import closing
from datetime import timedelta
from threading import Lock
from myra_app import delivery_market as market,delivery_research as core,delivery_intelligence as intel,release1_data as data,quant_rules as q
from myra_app.opportunity_engine import screen
from myra_app.opportunity_rules import VERSION,entry_allowed
from myra_app.watchlist_store import write

DB=core.DB
LOCK=Lock()
DEFAULT={"shadow":False,"ai_ticker":None,"provider":None,"model":None}
def init(c):
    c.executescript("""
    CREATE TABLE IF NOT EXISTS r3_alerts(id TEXT PRIMARY KEY, day TEXT NOT NULL, ticker TEXT NOT NULL, kind TEXT NOT NULL, message TEXT NOT NULL, seen INTEGER NOT NULL DEFAULT 0);
    CREATE TABLE IF NOT EXISTS r3_experiments(ticker TEXT NOT NULL, strategy TEXT NOT NULL, signal_date TEXT NOT NULL, created TEXT NOT NULL, source TEXT NOT NULL, status TEXT NOT NULL, result TEXT, PRIMARY KEY(ticker,strategy,signal_date));
    CREATE TABLE IF NOT EXISTS r3_daily_ai(day TEXT PRIMARY KEY, ticker TEXT NOT NULL, status TEXT NOT NULL, payload TEXT);
    """)
def settings(c):
    return {**DEFAULT,**market.get_state(c,"r3_settings",{})}
def configure(payload,db=DB):
    from myra_app.watchlist_rules import parse_symbols
    shadow=payload.get("shadow",False)
    if not isinstance(shadow,bool):raise ValueError("Invalid experiment setting")
    t=payload.get("ai_ticker")
    p=m=None
    if t is not None:
        good,bad=parse_symbols(str(t))
        if len(good)!=1 or bad or payload.get("consent") is not True:
            raise ValueError("Choose one public ticker and explicitly consent to one cloud request per day.")
        import os
        from myra_app.cloud_research import configuration,PROVIDERS
        p,m,k=configuration()
        if not os.getenv("MYRA_LOCAL_TOKEN") or p not in PROVIDERS or not m or not k:raise ValueError("Configure cloud AI via protected launcher first.")
        t=good[0]
    with closing(market.connect(db)) as c:
        init(c)
        market.set_state(c,"r3_settings",{"shadow":shadow,"ai_ticker":t,"provider":p,"model":m})
    return {"shadow":shadow,"ai_ticker":t}
def alert(c,ident,day,ticker,kind,message):
    c.execute("INSERT OR IGNORE INTO r3_alerts(id,day,ticker,kind,message) VALUES (?,?,?,?,?)",(ident,day,ticker,kind,message[:600]))
def advance_experiment(record,rows,source,days):
    if source!=record["source"]:return None,"Source changed; comparison paused"
    eligible=[d for d in days if d>record["created"][:10]]
    if len(eligible)<5:return None,"Awaiting five completed future sessions"
    lookup={r[0]:r for r in rows}
    signal=lookup.get(record.get("signal_date"))
    first=q.candle(lookup.get(eligible[0]))
    if record.get("signal_date") and not signal:return None,"Original signal-day candle unavailable; no substituted price"
    if signal and first and not entry_allowed(signal[4],first[0]):return {"skipped":True,"reason":"opening_gap"},None
    outcome=q.trade([lookup.get(d) for d in eligible[:5]],5,3,6,.2,.1)
    if outcome is None:return None,"Missing or invalid candle; no substituted entry"
    return outcome,None
def cycle(db=DB):
    from myra_app.delivery_watchlist import expected_session,tickers
    from myra_app.delivery_plans import list_plans
    expected=expected_session()
    if not expected or not LOCK.acquire(blocking=False):return
    try:
        with closing(market.connect(db)) as c:
            init(c)
            active=bool(tickers(c,True))
            open_count=c.execute("SELECT COUNT(*) FROM r3_experiments WHERE status='pending'").fetchone()[0]
        if not active and not open_count:return
        # Compute outside the write transaction; recheck opt-in before inserting.
        snapshot=screen(db,watch_only=True) if active else None
        plans=list_plans(db)["plans"] if active else []
        with closing(market.connect(db)) as c,closing(core.ro("myra_technical.db",db)) as tech:
            init(c)
            idx=data.benchmark(c); days=sorted(d for d in idx if d<=expected)
            if not days or days[-1]!=expected:return
            today=market.now().date().isoformat()
            pending=[dict(r) for r in c.execute("SELECT * FROM r3_experiments WHERE status='pending'")]
            completed=[]
            for p in pending:
                rows,source=intel.bars_for(p["ticker"],db,1260,(tech,c))
                outcome,note=advance_experiment(p,rows,source,days)
                completed.append((p,outcome,note))
            with write(c):
                for p,outcome,note in completed:
                    c.execute("UPDATE r3_experiments SET status=?,result=? WHERE ticker=? AND strategy=? AND signal_date=?",
                        ("skipped" if outcome and outcome.get("skipped") else "closed" if outcome else "pending",json.dumps(outcome or {"note":note}),p["ticker"],p["strategy"],p["signal_date"]))
                if snapshot and market.get_state(c,"watch_monitor",False):
                    cfg=settings(c)
                    used=c.execute("SELECT COUNT(*) FROM r3_experiments WHERE substr(created,1,10)=?",(today,)).fetchone()[0]
                    total=c.execute("SELECT COUNT(*) FROM r3_experiments").fetchone()[0]
                    for row in snapshot["candidates"]:
                        t=row["ticker"]
                        for m in row["matches"]:
                            k=m["strategy"]
                            alert(c,f"setup:{expected}:{t}:{k}",expected,t,"setup",m["label"]+" — experimental setup to review")
                            if cfg["shadow"] and expected==today and k!="catalyst" and used<5 and total<2000:
                                exists=c.execute("SELECT 1 FROM r3_experiments WHERE ticker=? AND strategy=? AND status='pending'",(t,k)).fetchone()
                                if not exists:
                                    n=c.execute("INSERT OR IGNORE INTO r3_experiments VALUES (?,?,?,?,?,'pending',NULL)",(t,k,expected,market.now().isoformat(),row["source"])).rowcount
                                    used+=n;total+=n
                        news=c.execute("SELECT headlines FROM watch_news WHERE ticker=?",(t,)).fetchone()
                        if news and news[0]:
                            for item in json.loads(news[0])[:5]:
                                pub=str(item.get("published") or "")[:10]
                                if pub and (market.now().date()-timedelta(days=2)).isoformat()<=pub<=today:
                                    key=str(item.get("url") or item.get("title") or "")
                                    if key:alert(c,"news:"+t+":"+key,pub,t,"news",str(item.get("title","")))
                        if t.endswith(".NS"):
                            for f in c.execute("SELECT date,title,url FROM release1_filings WHERE symbol=? AND kind='announcement' AND date>=? AND date<=?",(t[:-3],(market.now().date()-timedelta(days=2)).isoformat(),today)):
                                alert(c,"filing:"+t+":"+f[0]+":"+f[1],f[0],t,"filing",f[1])
                    for p in plans:
                        if p["status"] in ("Below stop reference","Above target reference","At or above entry reference"):
                            alert(c,f"plan:{p['id']}:{expected}:{p['status']}",expected,p["ticker"],"price",p["status"])
                    # Store within this same transaction without a nested commit.
                    brief={"date":expected,"generated":market.now().isoformat(),"regime":snapshot["regime"],"counts":snapshot["counts"],"diagnostics":snapshot["diagnostics"],"candidates":[{"ticker":r["ticker"],"name":r["name"],"matches":r["matches"]} for r in snapshot["candidates"] if r["matches"]][:15]}
                    c.execute("INSERT INTO state VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",("r3_brief",json.dumps(brief)))
                c.execute("DELETE FROM r3_alerts WHERE day<?",((market.now().date()-timedelta(days=90)).isoformat(),))
    finally:LOCK.release()
def daily_ai(db=DB):
    """Explicit opt-in, one quick request/day. Never send membership or holdings."""
    import os
    if os.getenv("MYRA_DELIVERY_AUTO_SYNC")!="1" or not os.getenv("MYRA_LOCAL_TOKEN"):return
    from myra_app.cloud_research import configuration,PROVIDERS,generate
    p,m,k=configuration()
    if p not in PROVIDERS or not m or not k:return
    day=market.now().date().isoformat()
    with closing(market.connect(db)) as c:
        init(c)
        cfg=settings(c)
        t=cfg["ai_ticker"]
        if not t or not market.get_state(c,"watch_monitor",False) or cfg["provider"]!=p or cfg["model"]!=m:return
        with write(c):
            n=c.execute("INSERT OR IGNORE INTO r3_daily_ai VALUES (?,?,'running',NULL)",(day,t)).rowcount
    if not n:return
    try:
        result=generate(t,db=db,mode="quick")
        status="partial" if result.get("failures") else "complete"
    except Exception as exc:
        result={"error":str(exc)[:250]};status="failed"
    with closing(market.connect(db)) as c:
        init(c)
        with write(c):
            c.execute("UPDATE r3_daily_ai SET status=?,payload=? WHERE day=?",(status,json.dumps(result,allow_nan=False),day))
            c.execute("DELETE FROM r3_daily_ai WHERE day<?",((market.now().date()-timedelta(days=30)).isoformat(),))
def dashboard(db=DB):
    with closing(market.connect(db)) as c:
        init(c)
        experiments=[dict(r) for r in c.execute("SELECT * FROM r3_experiments ORDER BY created DESC LIMIT 100")]
        for r in experiments:r["result"]=json.loads(r["result"]) if r["result"] else {}
        summaries={}
        for r in c.execute("SELECT strategy,result FROM r3_experiments WHERE status='closed'"):
            summaries.setdefault(r[0],[]).append(json.loads(r[1]))
        ai=c.execute("SELECT * FROM r3_daily_ai ORDER BY day DESC LIMIT 1").fetchone()
        return {"settings":settings(c),"brief":market.get_state(c,"r3_brief"),"alerts":[dict(r) for r in c.execute("SELECT * FROM r3_alerts ORDER BY seen,day DESC,id LIMIT 50")],
          "experiments":experiments,"results":{k:q.stats(v) for k,v in summaries.items()},"ai":{**dict(ai),"payload":json.loads(ai["payload"]) if ai["payload"] else None} if ai else None,
          "note":"Independent virtual experiments, not a cash portfolio. Fixed 5 sessions, 3% stop, 6% target, 0.2% cost and 0.1% slippage per side. At most five new experiments per completed signal day. Opening gaps beyond ±3% skipped. No backdated entries, no real orders."}
def mark_seen(db=DB):
    with closing(market.connect(db)) as c:
        init(c)
        with c:c.execute("UPDATE r3_alerts SET seen=1")
