"""Named watchlist storage. Additive, one-time migration of legacy membership."""
from contextlib import contextmanager
from uuid import uuid4

DEFAULT = "default"
MAX_LISTS = 50


@contextmanager
def write(conn):
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


def init(conn):
    conn.executescript("""
      CREATE TABLE IF NOT EXISTS daily_watchlist (
        ticker TEXT PRIMARY KEY, added TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS watch_groups (
        id TEXT PRIMARY KEY, name TEXT NOT NULL COLLATE NOCASE UNIQUE,
        created TEXT NOT NULL
      );
      CREATE TABLE IF NOT EXISTS watch_members (
        group_id TEXT NOT NULL, ticker TEXT NOT NULL, added TEXT NOT NULL,
        PRIMARY KEY(group_id,ticker)
      );
      CREATE INDEX IF NOT EXISTS watch_members_ticker ON watch_members(ticker);
      CREATE TABLE IF NOT EXISTS watch_schema (version INTEGER PRIMARY KEY);
    """)
    if not conn.execute("SELECT 1 FROM watch_schema WHERE version=1").fetchone():
        with write(conn):
            if not conn.execute("SELECT 1 FROM watch_schema WHERE version=1").fetchone():
                conn.execute("INSERT OR IGNORE INTO watch_groups VALUES (?,?,?)",
                             (DEFAULT,"My watchlist",""))
                conn.execute("""INSERT OR IGNORE INTO watch_members
                    SELECT ?,ticker,added FROM daily_watchlist""",(DEFAULT,))
                conn.execute("INSERT INTO watch_schema VALUES (1)")


def groups(conn):
    return [dict(id=r[0],name=r[1],count=r[2],protected=r[0]==DEFAULT)
            for r in conn.execute("""SELECT g.id,g.name,COUNT(m.ticker)
              FROM watch_groups g LEFT JOIN watch_members m ON m.group_id=g.id
              GROUP BY g.id,g.name,g.created ORDER BY
              CASE WHEN g.id=? THEN 0 ELSE 1 END,g.created,g.id""",(DEFAULT,))]


def members(conn):
    result={}
    for ident,ticker in conn.execute("SELECT group_id,ticker FROM watch_members ORDER BY group_id"):
        result.setdefault(ticker,[]).append(ident)
    return result


def tickers(conn):
    return [r[0] for r in conn.execute("SELECT DISTINCT ticker FROM watch_members ORDER BY ticker")]


def require_group(conn, ident):
    if not isinstance(ident,str) or not conn.execute(
        "SELECT 1 FROM watch_groups WHERE id=?",(ident,)).fetchone():
        raise ValueError("Watchlist not found.")


def clean_name(name):
    if not isinstance(name,str):
        raise ValueError("Enter a watchlist name.")
    name=" ".join(name.split())
    if not 1<=len(name)<=60:
        raise ValueError("Watchlist names must contain 1–60 characters.")
    return name


def save_group(conn,name,stamp,ident=None):
    name=clean_name(name)
    with write(conn):
        if ident is not None:
            require_group(conn,ident)
        if conn.execute("SELECT 1 FROM watch_groups WHERE name=? COLLATE NOCASE AND id<>?",
                        (name,ident or "")).fetchone():
            raise ValueError("A watchlist with that name already exists.")
        if ident is None:
            if conn.execute("SELECT COUNT(*) FROM watch_groups").fetchone()[0]>=MAX_LISTS:
                raise ValueError("Maximum 50 watchlists.")
            ident=uuid4().hex
            conn.execute("INSERT INTO watch_groups VALUES (?,?,?)",(ident,name,stamp))
        else:
            conn.execute("UPDATE watch_groups SET name=? WHERE id=?",(name,ident))
    return {"id":ident,"name":name}


def delete_group(conn,ident):
    if ident==DEFAULT:
        raise ValueError("The default watchlist can be renamed but not deleted.")
    with write(conn):
        require_group(conn,ident)
        conn.execute("DELETE FROM watch_members WHERE group_id=?",(ident,))
        conn.execute("DELETE FROM watch_groups WHERE id=?",(ident,))


def add_members(conn,ident,symbols,stamp,limit=500):
    with write(conn):
        require_group(conn,ident)
        existing=set(tickers(conn))
        if len(existing.union(symbols))>limit:
            raise ValueError("Maximum 500 unique stocks across all watchlists.")
        count=conn.execute("SELECT COUNT(*) FROM watch_members WHERE group_id=?",(ident,)).fetchone()[0]
        conn.executemany("INSERT OR IGNORE INTO watch_members VALUES (?,?,?)",
                         [(ident,t,stamp) for t in symbols])
        return conn.execute("SELECT COUNT(*) FROM watch_members WHERE group_id=?",(ident,)).fetchone()[0]-count


def remove_member(conn,ident,ticker):
    with write(conn):
        require_group(conn,ident)
        conn.execute("DELETE FROM watch_members WHERE group_id=? AND ticker=?",(ident,ticker))


def transfer(conn,source,destination,ticker,move,stamp):
    if source==destination:
        raise ValueError("Choose a different destination watchlist.")
    if not isinstance(move,bool):
        raise ValueError("Invalid transfer operation.")
    with write(conn):
        require_group(conn,source)
        require_group(conn,destination)
        if not conn.execute("SELECT 1 FROM watch_members WHERE group_id=? AND ticker=?",
                            (source,ticker)).fetchone():
            raise ValueError("Stock is not in the source watchlist.")
        conn.execute("INSERT OR IGNORE INTO watch_members VALUES (?,?,?)",
                     (destination,ticker,stamp))
        if move:
            conn.execute("DELETE FROM watch_members WHERE group_id=? AND ticker=?",(source,ticker))


def repair_symbols(conn, replacements, apply=False):
    """Explicit identity repair across lists; does not alter prices, plans or holdings."""
    result=[]
    with write(conn):
        for old,new in replacements.items():
            if old==new:
                continue
            source=conn.execute("SELECT COUNT(*) FROM watch_members WHERE ticker=?",(old,)).fetchone()[0]
            if not source:
                result.append({"old":old,"new":new,"status":"Not present"})
                continue
            row=conn.execute("SELECT name,active FROM securities WHERE ticker=?",(new,)).fetchone()
            if not row:
                result.append({"old":old,"new":new,"status":"Skipped: replacement not in local exchange catalog"})
                continue
            if apply:
                conn.execute("""INSERT OR IGNORE INTO watch_members(group_id,ticker,added)
                   SELECT group_id,?,added FROM watch_members WHERE ticker=?""",(new,old))
                conn.execute("DELETE FROM watch_members WHERE ticker=?",(old,))
            result.append({"old":old,"new":new,"name":row[0],"active":bool(row[1]),
                           "lists":source,"status":"Replaced" if apply else "Ready"})
    return result
