"""Explicit public-company evidence refresh; no portfolio or broker access."""
import json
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
    for col in list(frame.columns)[:4]:
        period=str(col)[:10]
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}",period):
            continue
        item={"period_end":period}
        for name in STATEMENT_FIELDS[kind]:
            value=finite(frame.loc[name,col]) if name in frame.index else None
            item[name]=value
        result.append(item)
    return sorted(result,key=lambda r:r["period_end"],reverse=True)


def safe_news(items):
    result=[]
    for item in items[:15]:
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
        result.append({"title":title,"publisher":str(provider or "Unknown"),
                       "published":str(published) if published else None,"url":url})
    return result


def refresh(ticker,db=DB):
    import yfinance as yf
    if not TICKER.fullmatch(ticker):
        raise ValueError("Use a public NSE .NS or BSE .BO ticker")
    obj=yf.Ticker(ticker)
    errors={}
    output={"ticker":ticker,"provider":"Yahoo Finance (unverified secondary source)",
            "currency":None,"statements":{},"news":[],"errors":errors}
    try:
        info=obj.info
        output["currency"]=info.get("financialCurrency")
    except Exception as exc:
        errors["currency"]=str(exc)[:200]
    for kind,getter in (("income",obj.get_income_stmt),("balance",obj.get_balance_sheet),
                        ("cash_flow",obj.get_cash_flow)):
        try:
            output["statements"][kind]=statement_rows(getter(freq="yearly"),kind)
        except Exception as exc:
            errors[kind]=str(exc)[:200]
            output["statements"][kind]=[]
    try:
        output["news"]=safe_news(obj.news or [])
    except Exception as exc:
        errors["news"]=str(exc)[:200]
    # Currency and actual period explicitly displayed, never imply audited statements.
    stamp=market.now().isoformat()
    with closing(market.connect(db)) as conn:
        init(conn)
        with conn:
            conn.execute("INSERT INTO company_evidence VALUES (?,?,?) ON CONFLICT(ticker) DO UPDATE SET retrieved=excluded.retrieved,payload=excluded.payload",
                         (ticker,stamp,json.dumps(output,allow_nan=False)))
    return {**output,"retrieved":stamp}
