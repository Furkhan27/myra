"""Explicit public-company evidence refresh; no portfolio or broker access."""
import json
from myra_app.vantage_progress import report
import re
from contextlib import closing
from datetime import datetime, timezone
from urllib.parse import urlparse

from myra_app import delivery_market as market
from myra_app.delivery_research import finite, DB

TICKER = re.compile(r"^[A-Z0-9&_-]{1,40}\.(NS|BO)$")
STATEMENT_FIELDS = {
    "income": ("Total Revenue","Operating Income","Net Income","Gross Profit","Interest Expense"),
    "balance": ("Total Assets","Current Liabilities","Total Debt","Stockholders Equity","Cash And Cash Equivalents"),
    "cash_flow": ("Operating Cash Flow","Capital Expenditure","Free Cash Flow"),
}


def init(conn):
    conn.execute("""CREATE TABLE IF NOT EXISTS company_evidence (
        ticker TEXT PRIMARY KEY, retrieved TEXT NOT NULL, payload TEXT NOT NULL)""")


def read_cached(ticker,db=DB):
    with closing(market.connect(db)) as conn:
        init(conn)
        row=conn.execute("SELECT retrieved,payload FROM company_evidence WHERE ticker=?",(ticker,)).fetchone()
    return {**json.loads(row[1]),"retrieved":row[0]} if row else None


def statement_rows(frame, kind):
    result=[]
    if frame is None or frame.empty:
        return result
    # yfinance getters default to raw CamelCase row names. Accept both raw and pretty names.
    labels={re.sub(r"[^a-z0-9]","",str(x).lower()):x for x in frame.index}
    for col in sorted(frame.columns,reverse=True)[:5]:
        period=str(col)[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",period):
            continue
        item={"period_end":period}
        for name in STATEMENT_FIELDS[kind]:
            label=labels.get(re.sub(r"[^a-z0-9]","",name.lower()))
            value=finite(frame.loc[label,col]) if label is not None else None
            item[name]=value
        if any(v is not None for k,v in item.items() if k!="period_end"):
            result.append(item)
    return sorted(result,key=lambda r:r["period_end"],reverse=True)


def safe_news(items):
    result=[]
    seen=set()
    seen_titles=set()
    for item in items[:30]:
        if not isinstance(item,dict):
            continue
        data=item.get("content") or item
        if not isinstance(data,dict):
            continue
        url=data.get("canonicalUrl") or data.get("clickThroughUrl") or data.get("link")
        if isinstance(url,dict):
            url=url.get("url")
        if not isinstance(url,str) or urlparse(url).scheme not in ("http","https") or not urlparse(url).netloc:
            continue
        title=str(data.get("title") or "").strip()[:350]
        if not title:
            continue
        provider=data.get("provider") or data.get("publisher")
        if isinstance(provider,dict):
            provider=provider.get("displayName")
        published=data.get("pubDate") or data.get("providerPublishTime")
        if isinstance(published,(float,int)):
            try:
                published=datetime.fromtimestamp(published,timezone.utc).isoformat()
            except (ValueError,OverflowError,OSError):
                published=None
        normalized=" ".join(re.findall(r"\w+",title.casefold()))
        if url in seen or normalized in seen_titles or len(result)>=15:
            continue
        seen.add(url)
        seen_titles.add(normalized)
        result.append({"title":title,"publisher":str(provider or "Unknown"),
                       "published":str(published) if published else None,"url":url})
    return result


def refresh(ticker,db=DB):
    import yfinance as yf
    if not TICKER.fullmatch(ticker):
        raise ValueError("Use a public NSE .NS or BSE .BO ticker")
    obj=yf.Ticker(market.provider_ticker(ticker))
    errors={}
    output={"ticker":ticker,"provider":"Yahoo Finance (unverified secondary source)",
            "schema_version":2,"currency":None,"statements":{},"quarterly_statements":{},"news":[],"errors":errors,"events":{}}
    report(5,"Fetching company currency")
    try:
        info=obj.info
        output["currency"]=info.get("financialCurrency")
    except Exception as exc:
        errors["currency"]=str(exc)[:200]
    for j,(kind,getter) in enumerate((("income",obj.get_income_stmt),("balance",obj.get_balance_sheet),
                        ("cash_flow",obj.get_cash_flow))):
        report(10+j*10,"Fetching annual financial statements",kind)
        try:
            output["statements"][kind]=statement_rows(getter(freq="yearly"),kind)
        except Exception as exc:
            errors[kind]=str(exc)[:200]
            output["statements"][kind]=[]
    for j,(kind,getter) in enumerate((("income",obj.get_income_stmt),("balance",obj.get_balance_sheet),("cash_flow",obj.get_cash_flow))):
        report(45+j*10,"Fetching quarterly financial statements",kind)
        try:
            output["quarterly_statements"][kind]=statement_rows(getter(freq="quarterly"),kind)
        except Exception as exc:
            errors["quarterly_"+kind]=str(exc)[:200]
            output["quarterly_statements"][kind]=[]
    report(75,"Fetching corporate actions")
    try:
        actions=obj.actions
        records=[]
        if actions is not None and not actions.empty:
            for day,row in actions.tail(30).iterrows():
                for kind in ("Dividends","Stock Splits"):
                    v=finite(row.get(kind))
                    if v is not None and v>0:
                        records.append({"date":str(day)[:10],"type":kind,"value":v})
        output["events"]["corporate_actions"]=records
    except Exception as exc:
        errors["corporate_actions"]=str(exc)[:200]
    report(82,"Fetching earnings calendar")
    try:
        cal=obj.calendar or {}
        if isinstance(cal,dict):
            dates=cal.get("Earnings Date") or []
            if not isinstance(dates,(list,tuple)):
                dates=[dates]
            output["events"]["estimated_earnings_dates"]=[str(x)[:10] for x in dates if re.fullmatch(r"\d{4}-\d{2}-\d{2}",str(x)[:10])]
    except Exception as exc:
        errors["earnings_calendar"]=str(exc)[:200]
    report(90,"Fetching headlines")
    try:
        output["news"]=safe_news(obj.news or [])
    except Exception as exc:
        errors["news"]=str(exc)[:200]
    # Currency and actual period explicitly displayed, never imply audited statements.
    # Retain the prior entire snapshot if all statement retrievals failed or were empty.
    previous=read_cached(ticker,db)
    if previous and any(previous.get("statements",{}).get(k) and not output["statements"].get(k) for k in STATEMENT_FIELDS):
        raise ValueError("Annual statement retrieval incomplete; previous entire evidence retained.")
    if not any(output["statements"].values()) and not any(output["quarterly_statements"].values()) and previous:
        raise ValueError("No usable financial statements returned; previous evidence retained.")
    report(97,"Saving public evidence")
    stamp=market.now().isoformat()
    with closing(market.connect(db)) as conn:
        init(conn)
        with conn:
            conn.execute("INSERT INTO company_evidence VALUES (?,?,?) ON CONFLICT(ticker) DO UPDATE SET retrieved=excluded.retrieved,payload=excluded.payload",
                         (ticker,stamp,json.dumps(output,allow_nan=False)))
    return {**output,"retrieved":stamp}
