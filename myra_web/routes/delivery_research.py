"""Local research, watchlist and planning API with explicit provider refresh."""
from fastapi import APIRouter, HTTPException, Query, Header
from myra_app.vantage_progress import track,report

from myra_app import delivery_research as research
from myra_app import delivery_market as market
from myra_app import delivery_intelligence as intelligence

router = APIRouter(prefix="/api/delivery", tags=["delivery-research"])


@router.get("/status")
def status():
    from contextlib import closing
    from myra_app.release1_data import coverage
    with closing(market.connect()) as conn:
        extra=coverage(conn)
        local=market.get_state(conn,"eod2_local_sync")
    return {**research.status(), "expanded_market": market.coverage(),"release1":extra,"local_eod2":local}


@router.get("/swing")
def swing(x_vantage_progress: str|None=Header(None)):
    from myra_app.release1_engine import swing_screen
    with track(x_vantage_progress,"Weekly swing discovery"):
        return swing_screen()


@router.get("/quality")
def quality(x_vantage_progress: str|None=Header(None)):
    from myra_app.release1_engine import quality_screen
    with track(x_vantage_progress,"Long-term discovery"):
        return quality_screen()


@router.get("/replay")
def replay(symbol: str = Query(min_length=1, max_length=40, pattern=r"^[A-Za-z0-9&_-]+$"),
           horizon: int = 5, stop_pct: float = 3, target_pct: float = 6,
           fee_pct: float = 0.2):
    try:
        return research.historical_replay(symbol.upper(), horizon, stop_pct, target_pct, fee_pct)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/size")
def size(entry: float, stop: float, capital: float, risk_pct: float, fee_pct: float = 0.2, slippage_pct: float = 0):
    try:
        return research.size_position(entry, stop, capital, risk_pct, fee_pct, slippage_pct)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/market")
def market_status():
    return market.coverage()


@router.get("/conditioned")
def conditioned(ticker: str = Query(min_length=4,max_length=45,pattern=r"^[A-Za-z0-9&_-]+\.(NS|BO)$"),
                horizon: int = 5, stop_pct: float = 3, target_pct: float = 6, fee_pct: float = 0.2):
    try:
        return intelligence.conditioned_replay(ticker.upper(),horizon,stop_pct,target_pct,fee_pct)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.get("/brief")
def brief(ticker: str = Query(min_length=4,max_length=45,pattern=r"^[A-Za-z0-9&_-]+\.(NS|BO)$")):
    from contextlib import closing
    from myra_app import release1_engine as r1,release1_data as data
    ticker=ticker.upper()
    result=intelligence.brief(ticker)
    with closing(research.ro("myra_technical.db")) as tech,closing(research.ro("myra_valuation.db")) as val,closing(market.connect()) as cache:
        bars,_=intelligence.bars_for(ticker,limit=65,connections=(tech,cache))
        f=intelligence.fundamentals_for(ticker,connections=(val,cache))
        result.update(r1.evaluate(ticker,bars,f,tech,val,cache,r1.context(tech,val,cache)))
        result["limitations"].append("Release 2 tests the Release 1 price setup rules using a chronological historical holdout and fixed exit percentages. Historical selection bias and incomplete market coverage remain; prospective profitability is unverified.")
        result["disclosures"]=data.disclosures(cache,ticker)
    return result


@router.post("/local-ai")
def local_ai(payload: dict):
    import re
    ticker=str(payload.get("ticker","")).upper()
    if not re.fullmatch(r"[A-Z0-9&_-]{1,40}\.(NS|BO)",ticker):
        raise HTTPException(status_code=422,detail="Use an NSE .NS or BSE .BO ticker")
    try:
        return intelligence.local_ai(ticker,str(payload.get("model","")))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503,detail="Local Ollama request failed. Check that Ollama and the selected model are installed.") from exc


@router.post("/company-evidence")
def company_evidence(payload: dict,x_vantage_progress: str|None=Header(None)):
    from myra_app.delivery_evidence import refresh
    ticker=str(payload.get("ticker","")).strip().upper()
    try:
        with track(x_vantage_progress,"Fetching financials and news"):
            return refresh(ticker)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.get("/portfolio")
def portfolio():
    from myra_app.delivery_portfolio import portfolio as local_portfolio
    return local_portfolio()


@router.get("/watchlist")
def watchlist(x_vantage_progress: str|None=Header(None)):
    from myra_app.delivery_watchlist import dashboard
    with track(x_vantage_progress,"Reviewing watchlists"):
        return dashboard()


@router.post("/watchlist")
def watchlist_add(payload: dict):
    from myra_app.delivery_watchlist import add
    try:
        return add(payload.get("text",""),group_id=payload.get("group_id","default"))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.delete("/watchlist/{ticker}")
def watchlist_remove(ticker: str, group_id: str = "default"):
    from myra_app.delivery_watchlist import remove
    try:
        remove(ticker.upper(),group_id=group_id)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    return {"status":"ok"}


@router.post("/watchlist/monitor")
def watchlist_monitor(payload: dict):
    from myra_app.delivery_watchlist import monitoring
    enabled=payload.get("enabled")
    if not isinstance(enabled,bool):
        raise HTTPException(status_code=422,detail="enabled must be true or false")
    monitoring(enabled)
    return {"enabled":enabled}


@router.get("/plans")
def plans():
    from myra_app.delivery_plans import list_plans
    return list_plans()


@router.post("/plans")
def plan_create(payload: dict):
    from myra_app.delivery_plans import create
    try:
        return create(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.delete("/plans/{ident}")
def plan_delete(ident: str):
    from myra_app.delivery_plans import delete
    delete(ident)
    return {"status":"ok"}


@router.post("/watchlists")
def watchlist_create(payload: dict):
    from myra_app.delivery_watchlist import save_group
    try:
        return save_group(payload.get("name"))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.put("/watchlists/{ident}")
def watchlist_rename(ident: str, payload: dict):
    from myra_app.delivery_watchlist import save_group
    try:
        return save_group(payload.get("name"),ident)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.delete("/watchlists/{ident}")
def watchlist_delete(ident: str):
    from myra_app.delivery_watchlist import delete_group
    try:
        delete_group(ident)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    return {"status":"ok"}


@router.post("/watchlists/transfer")
def watchlist_transfer(payload: dict):
    from myra_app.delivery_watchlist import transfer
    try:
        transfer(payload.get("source"),payload.get("destination"),
                 str(payload.get("ticker","")).upper(),payload.get("move",False))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    return {"status":"ok"}


@router.get("/securities/search")
def security_search(q: str = Query(min_length=2,max_length=80)):
    from contextlib import closing
    pattern="%"+q.strip().upper().replace("\\","\\\\").replace("%","\\%").replace("_","\\_")+"%"
    with closing(market.connect()) as conn:
        return {"results":[dict(r) for r in conn.execute(
          "SELECT ticker,name,isin,exchange FROM securities WHERE active=1 AND (UPPER(name) LIKE ? ESCAPE '\\' OR UPPER(ticker) LIKE ? ESCAPE '\\') ORDER BY exchange,name LIMIT 30",(pattern,pattern))]}


@router.get("/quant/replay")
def quant_replay(ticker: str = Query(min_length=4,max_length=45,pattern=r"^[A-Za-z0-9&_-]+\.(NS|BO)$"),
                 horizon: int=5,stop_pct: float=3,target_pct: float=6,fee_pct: float=.2,slippage_pct: float=.1,strategy: str="baseline",x_vantage_progress: str|None=Header(None)):
    from myra_app.quant_engine import replay
    try:
        with track(x_vantage_progress,"Time Machine"):
            return replay(ticker.upper(),horizon,stop_pct,target_pct,fee_pct,slippage_pct,strategy=strategy)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.post("/quant/portfolio")
def quant_portfolio(payload: dict,x_vantage_progress: str|None=Header(None)):
    from myra_app.quant_engine import portfolio
    from myra_app.quant_rules import finite
    from myra_app.quant_engine import PORTFOLIO_LOCK
    keys={"horizon":5,"stop":3,"target":6,"fee":.2,"slippage":.1,"capital":100000,"max_positions":5,"risk_pct":1}
    args={k:payload.get(k,v) for k,v in keys.items()}
    if any(not isinstance(v,(int,float)) or isinstance(v,bool) or finite(v) is None for v in args.values()):
        raise HTTPException(status_code=422,detail="Invalid numeric inputs.")
    for k in ("max_positions","horizon"):
        if int(args[k])!=args[k]:
            raise HTTPException(status_code=422,detail="Whole sessions and position counts required.")
        args[k]=int(args[k])
    if not PORTFOLIO_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409,detail="A portfolio test is already running.")
    try:
        with track(x_vantage_progress,"Portfolio backtest"):
            return portfolio(**args,strategy=payload.get("strategy","baseline"))
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    finally:
        PORTFOLIO_LOCK.release()


@router.get("/paper")
def paper_dashboard():
    from myra_app.paper_delivery import dashboard
    return dashboard()


@router.post("/paper")
def paper_create(payload: dict):
    from myra_app.paper_delivery import queue
    try:
        return queue(payload)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.post("/paper/refresh")
def paper_refresh():
    from myra_app.paper_delivery import refresh,dashboard
    refresh()
    return dashboard()


@router.delete("/paper/{ident}")
def paper_cancel(ident: str):
    from myra_app.paper_delivery import cancel
    try:
        cancel(ident)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    return {"status":"ok"}


@router.get("/cloud-ai/status")
def cloud_status():
    from myra_app.cloud_research import status
    return status()


@router.post("/cloud-ai")
def cloud_generate(payload: dict,x_vantage_progress: str|None=Header(None)):
    import re
    from myra_app.cloud_research import generate
    import os
    if not os.getenv("MYRA_LOCAL_TOKEN"):
        raise HTTPException(status_code=403,detail="Use the protected Vantage launcher for cloud research.")
    ticker=str(payload.get("ticker","")).upper()
    if not re.fullmatch(r"[A-Z0-9&_-]{1,40}\.(NS|BO)",ticker):
        raise HTTPException(status_code=422,detail="Use one public NSE or BSE ticker.")
    if payload.get("consent") is not True:
        raise HTTPException(status_code=422,detail="Explicit external research consent required.")
    try:
        with track(x_vantage_progress,"Cloud research"):
            result=generate(ticker,mode=payload.get("mode","quick"))
            from myra_app.research_library import save_report
            try:save_report(result)
            except (ValueError,OSError,__import__("sqlite3").Error):result["storage_warning"]="Research generated, but local history could not be saved."
            return result
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.get("/quant/walk-forward")
def quant_walk_forward(ticker: str=Query(min_length=4,max_length=45,pattern=r"^[A-Za-z0-9&_-]+\.(NS|BO)$"),fee_pct: float=.2,slippage_pct: float=.1,strategy: str="baseline",x_vantage_progress: str|None=Header(None)):
    from myra_app.quant_engine import walk_forward
    try:
        with track(x_vantage_progress,"Walk-forward validation"):
            return walk_forward(ticker.upper(),fee_pct,slippage_pct,strategy=strategy)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.post("/paper/{ident}/exit")
def paper_exit(ident: str):
    from myra_app.paper_delivery import request_exit
    try:
        request_exit(ident)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    return {"status":"queued"}


@router.get("/progress/{ident}")
async def request_progress(ident: str):
    from myra_app.vantage_progress import status
    return status(ident) or {"state":"waiting","percent":None,"stage":"Waiting for server"}

@router.get("/chart")
def chart(ticker: str=Query(min_length=4,max_length=45,pattern=r"^[A-Za-z0-9&_-]+\.(NS|BO)$"),
          interval: str="1d",automatic: bool=False,x_vantage_progress: str|None=Header(None)):
    from myra_app.vantage_charts import daily,intraday
    if interval not in ("1d","5m"):
        raise HTTPException(status_code=422,detail="Use daily or 5-minute candles.")
    try:
        with track(x_vantage_progress,"Loading chart"):
            return daily(ticker.upper()) if interval=="1d" else intraday(ticker.upper(),automatic=automatic)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.get("/opportunities")
def opportunities(x_vantage_progress: str|None=Header(None)):
    from myra_app.opportunity_engine import screen
    with track(x_vantage_progress,"Early opportunity discovery"):
        return screen()


@router.get("/opportunity-monitor")
def opportunity_monitor():
    from myra_app.opportunity_monitor import dashboard
    return dashboard()

@router.post("/opportunity-monitor/settings")
def opportunity_settings(payload:dict):
    from myra_app.opportunity_monitor import configure
    try:return configure(payload)
    except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from exc

@router.post("/opportunity-monitor/read")
def opportunity_read():
    from myra_app.opportunity_monitor import mark_seen
    mark_seen()
    return {"status":"ok"}


@router.post("/recover-stock")
def recover_stock(payload:dict,x_vantage_progress: str|None=Header(None)):
    from myra_app.targeted_recovery import recover
    from myra_app.delivery_evidence import TICKER
    t=str(payload.get("ticker","")).upper()
    if not TICKER.fullmatch(t):raise HTTPException(status_code=422,detail="Invalid public ticker.")
    try:
        with track(x_vantage_progress,"Retry missing company evidence"):
            return recover(t)
    except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from exc


@router.get("/quant/compare")
def compare_latest():
    from myra_app.strategy_lab import latest
    return {"comparison":latest()}

@router.post("/quant/compare")
def compare_strategies(payload:dict,x_vantage_progress: str|None=Header(None)):
    from myra_app.strategy_lab import compare
    from myra_app.quant_engine import PORTFOLIO_LOCK
    from myra_app.quant_rules import finite
    defaults={"horizon":5,"stop":3,"target":6,"fee":.2,"slippage":.1,"capital":100000,"max_positions":5,"risk_pct":1}
    args={k:payload.get(k,v) for k,v in defaults.items()}
    if any(not isinstance(v,(int,float)) or isinstance(v,bool) or finite(v) is None for v in args.values()):
        raise HTTPException(status_code=422,detail="Invalid comparison inputs")
    for k in ("max_positions","horizon"):
        if int(args[k])!=args[k]:raise HTTPException(status_code=422,detail="Whole session and position counts required")
        args[k]=int(args[k])
    if not PORTFOLIO_LOCK.acquire(blocking=False):
        raise HTTPException(status_code=409,detail="A market-wide simulation is already running")
    try:
        with track(x_vantage_progress,"Comparing strategies"):
            return compare(**args)
    except ValueError as exc:
        raise HTTPException(status_code=422,detail=str(exc)) from exc
    finally:PORTFOLIO_LOCK.release()


@router.post("/data/import-local")
def import_local_data(x_vantage_progress: str|None=Header(None)):
    from myra_app.vantage_eod2 import sync
    with track(x_vantage_progress,"Importing local EOD2 files"):
        return sync()


@router.get("/research-library")
def research_library(ticker:str=Query(pattern=r"^[A-Za-z0-9&_-]{1,40}\.(NS|BO)$")):
    from myra_app.research_library import read
    return read(ticker.upper())

@router.post("/research-library/note")
def research_note(payload:dict):
    from myra_app.research_library import save_note
    try:return save_note(str(payload.get("ticker","")).upper(),payload.get("note"))
    except ValueError as exc:raise HTTPException(status_code=422,detail=str(exc)) from exc

@router.delete("/research-library/report")
def remove_report(ticker:str=Query(pattern=r"^[A-Za-z0-9&_-]{1,40}\.(NS|BO)$"),generated:str=Query(max_length=80)):
    from myra_app.research_library import delete_report
    return delete_report(ticker.upper(),generated)
