"""Compare like-date official raw closes against current adjusted price references."""
from myra_app.delivery_research import positive

def official_quote(c,ticker):
    if ticker.endswith(".BO"):
        from myra_app.bse_daily_quotes import quote
        return quote(c,ticker)
    r=c.execute("SELECT date,close FROM nse_delivery WHERE symbol=? ORDER BY date DESC LIMIT 1",(ticker[:-3],)).fetchone()
    return {"date":r[0],"close":r[1],"source":"Official NSE daily close"} if r else None

def assess(rows,expected,quote):
    if not rows or not expected or rows[-1][0]!=expected:
        return {"status":"History not current","conflict":False}
    if not quote or quote.get("date")!=expected:
        return {"status":"Official close not available for cross-check","conflict":False}
    a,b=positive(rows[-1][4]),positive(quote.get("close"))
    if a is None or b is None:return {"status":"Cross-check unavailable","conflict":False}
    diff=abs(a/b-1)*100
    # May indicate a corporate action, provider revision, symbol mismatch, or rounding.
    # Do not infer which. Only current date comparisons are legitimate.
    return {"status":"Closing price discrepancy" if diff>1 else "Closing prices consistent within 1%",
        "conflict":diff>1,"difference_pct":round(diff,3),"history_close":a,"official_close":b,"date":expected}

def protect(assessment,integrity):
    assessment["price_integrity"]=integrity
    if integrity["conflict"]:
        assessment.update(status="Incomplete data",matches=[],missing=[*assessment.get("missing",[]),"Same-session official close differs by more than 1%; verify symbol and corporate actions"])
    return assessment
