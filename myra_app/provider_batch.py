"""Small bounded waves; provider I/O in threads, DB writes in caller."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock
from time import monotonic

_lock=Lock()
_until=0.0

def rate_limited(error):
    return bool(error and any(x in str(error).lower() for x in ("rate limit","too many requests","429")))

def cooling():
    with _lock:
        return monotonic() < _until

def cool_down(seconds=900):
    global _until
    with _lock:
        _until=max(_until,monotonic()+seconds)

def waves(items, fetch, stop=None, width=3):
    """No new wave after throttling. Caller handles and records each outcome."""
    items=list(items)
    with ThreadPoolExecutor(max_workers=width) as pool:
        for i in range(0,len(items),width):
            if cooling() or (stop is not None and stop.is_set()):
                break
            jobs=[(item,pool.submit(fetch,item)) for item in items[i:i+width]]
            limited=False
            for item,future in jobs:
                try:
                    result=future.result()
                    limited=limited or any(rate_limited(e) for e in result.get("errors",[]))
                    yield item,result
                except Exception as exc:
                    limited=limited or rate_limited(exc)
                    yield item,{"errors":[str(exc)[:300]]}
            if limited:
                cool_down()
                break
