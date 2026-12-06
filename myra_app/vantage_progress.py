"""Bounded in-process request progress for the single local server."""
from contextlib import contextmanager
from contextvars import ContextVar
from threading import Lock
from time import monotonic
import re

_lock=Lock()
_records={}
_current=ContextVar("vantage_progress",default=None)

def _prune(now):
    for key in list(_records):
        if now-_records[key]["updated"]>1800:
            del _records[key]
    if len(_records)>256:
        for key in sorted(_records,key=lambda k:_records[k]["updated"])[:-256]:
            del _records[key]

def report(percent,stage,detail=""):
    key=_current.get()
    if not key:return
    with _lock:
        row=_records.get(key)
        if row is not None:
            row.update(percent=max(row["percent"],min(99,max(0,int(percent)))),
                       stage=stage,detail=str(detail)[:180],updated=monotonic())

@contextmanager
def track(key,stage):
    if not isinstance(key,str) or not re.fullmatch(r"[a-f0-9-]{36}",key):
        yield
        return
    with _lock:
        _prune(monotonic())
        _records[key]={"percent":0,"stage":stage,"detail":"","state":"running","updated":monotonic()}
    token=_current.set(key)
    try:
        yield
    except BaseException:
        with _lock:
            if key in _records:_records[key].update(state="failed",updated=monotonic())
        raise
    else:
        with _lock:
            if key in _records:_records[key].update(percent=100,state="done",stage="Completed",updated=monotonic())
    finally:
        _current.reset(token)

def status(key):
    with _lock:
        row=_records.get(key)
        return {k:v for k,v in row.items() if k!="updated"} if row else None
