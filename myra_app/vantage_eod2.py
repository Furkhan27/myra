"""Read local adjusted EOD2 CSVs as whole recent series, never append adjusted versions.

The data repository is NOT executed or changed. User may separately update the data
checkout; normal worker imports a changed local revision, offline does not.
"""
from pathlib import Path
from datetime import date
from collections import deque
from contextlib import closing
from threading import Lock
import csv
import json
from myra_app import delivery_market as market,delivery_research as core
from myra_app.vantage_progress import report
from myra_app.quant_rules import candle
DB=core.DB
LOCK=Lock()

def source_root():
    for p in (core.ROOT/"eod2"/"src"/"eod2_data",core.ROOT/"eod2_data"):
        if (p/"daily").is_dir():return p
    return None

def init(c):
    c.executescript("""
      CREATE TABLE IF NOT EXISTS eod2_recent(ticker TEXT NOT NULL,date TEXT NOT NULL,open REAL NOT NULL,high REAL NOT NULL,low REAL NOT NULL,close REAL NOT NULL,volume REAL NOT NULL,delivery_pct REAL,PRIMARY KEY(ticker,date));
      CREATE TABLE IF NOT EXISTS eod2_imports(ticker TEXT PRIMARY KEY,mtime INTEGER NOT NULL,size INTEGER NOT NULL,latest TEXT NOT NULL,rows INTEGER NOT NULL);
    """)

def parse_csv(path,limit=1260):
    """Strictly chronological valid OHLCV; preserve date gaps rather than invent bars."""
    out=deque(maxlen=limit)
    previous=""
    with path.open("r",encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        if not {"Date","Open","High","Low","Close","Volume"}.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected EOD2 CSV columns")
        for r in reader:
            d=r["Date"]
            if date.fromisoformat(d).isoformat()!=d or d<=previous:
                raise ValueError("Unsorted or repeated EOD2 date")
            previous=d
            values=tuple(core.finite(r[k]) for k in ("Open","High","Low","Close","Volume"))
            if candle((d,*values)) is None:continue
            delivery=core.finite(r.get("DLV_QTY"))
            ratio=delivery/values[4]*100 if delivery is not None and 0<=delivery<=values[4] else None
            out.append((d,*values,ratio))
    return list(out)

def sync(db=DB,root=None,stop=None):
    root=Path(root) if root else source_root()
    if not root:return {"state":"unavailable","message":"Local EOD2 data checkout not found"}
    if not LOCK.acquire(blocking=False):return {"state":"busy"}
    try:
        with closing(market.connect(db)) as c,closing(core.ro("myra_technical.db",db)) as tech:
            init(c)
            files=sorted((root/"daily").glob("*.csv"))
            known={r[0]:(r[1],r[2],r[3]) for r in c.execute("SELECT ticker,mtime,size,latest FROM eod2_imports")}
            local={r[0]+".NS":r[1] for r in tech.execute("SELECT symbol,MAX(date) FROM technical_data GROUP BY symbol")}
            updated=0;unchanged=0;errors=[];complete=True
            for i,p in enumerate(files):
                if stop is not None and stop.is_set():complete=False;break
                report(5+int(90*i/max(1,len(files))),"Importing local adjusted price histories",f"{i}/{len(files)} files")
                t=p.stem.upper()+".NS"
                if not market.SYMBOL.fullmatch(p.stem.upper()):continue
                try:
                    if p.is_symlink():raise ValueError("Symlink skipped")
                    before=p.stat()
                    old=known.get(t)
                    if old and old[:2]==(before.st_mtime_ns,before.st_size):unchanged+=1;continue
                    # Skip unchanged initial source files by inspecting only the last nonempty line.
                    with p.open("rb") as f:
                        f.seek(max(0,before.st_size-4096));tail=f.read().splitlines()
                    last=next((x.split(b",",1)[0].decode("ascii") for x in reversed(tail) if x.strip()),"")
                    if not old and local.get(t,"")>=last:
                        # Legacy source may contain older adjusted revisions. Compare the last close;
                        # same-date changes are not silently ignored.
                        row=tech.execute("SELECT open,high,low,close,volume FROM technical_data WHERE symbol=? AND date=?",(t[:-3],last)).fetchone()
                        if row and all(v is not None for v in row):
                            with p.open("r",encoding="utf-8-sig",newline="") as f:header=next(csv.reader(f))
                            fields=next(csv.reader([tail[-1].decode("utf-8")])) if tail else []
                            record=dict(zip(header,fields))
                            values=[core.finite(record.get(k)) for k in ("Open","High","Low","Close","Volume")]
                            if all(v is not None and abs(v-old)<=max(.0001,abs(old)*1e-6) for v,old in zip(values,row)):
                                with c:c.execute("INSERT OR REPLACE INTO eod2_imports VALUES (?,?,?,?,?)",(t,before.st_mtime_ns,before.st_size,last,0))
                                unchanged+=1;continue
                    rows=parse_csv(p)
                    after=p.stat()
                    if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size):raise ValueError("File changed during read")
                    if not rows or rows[-1][0]>market.now().date().isoformat() or (old and rows[-1][0]<old[2]) or rows[-1][0]<local.get(t,""):
                        raise ValueError("Empty, future or regressed adjusted history")
                    with c:
                        c.execute("DELETE FROM eod2_recent WHERE ticker=?",(t,))
                        c.executemany("INSERT INTO eod2_recent VALUES (?,?,?,?,?,?,?,?)",[(t,*r) for r in rows])
                        c.execute("INSERT OR REPLACE INTO eod2_imports VALUES (?,?,?,?,?)",(t,before.st_mtime_ns,before.st_size,rows[-1][0],len(rows)))
                    updated+=1
                except (OSError,ValueError,KeyError,UnicodeError) as exc:
                    errors.append(f"{t}: {str(exc)[:100]}")
            result={"state":"partial" if errors or not complete else "checked","files":len(files),"updated":updated,"unchanged":unchanged,"errors":errors[:20],"error_count":len(errors),"checked":market.now().isoformat(),"latest":c.execute("SELECT MAX(date) FROM eod2_recent").fetchone()[0]}
            market.set_state(c,"eod2_local_sync",result)
            return result
    finally:LOCK.release()

def recent(c,ticker,limit):
    if not ticker.endswith(".NS") or not c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='eod2_recent'").fetchone():return []
    return list(reversed(c.execute("SELECT date,open,high,low,close,volume,delivery_pct FROM eod2_recent WHERE ticker=? ORDER BY date DESC LIMIT ?",(ticker,limit)).fetchall()))
