"""Explicitly correct watchlist ticker identities without recreating lists."""
import argparse
from contextlib import closing
from myra_app import delivery_market as market,watchlist_store as store
from myra_app.watchlist_rules import parse_symbols


def ticker(value):
    good,bad=parse_symbols(value)
    if len(good)!=1 or bad:
        raise ValueError("Invalid ticker: "+value)
    return good[0]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--apply",action="store_true",help="Write replacements; otherwise only preview.")
    p.add_argument("pairs",nargs="+",help="OLD=NEW, e.g. ABC.NS=BSE:123456")
    a=p.parse_args()
    replacements={}
    try:
        for pair in a.pairs:
            old,new=pair.split("=",1)
            replacements[ticker(old)]=ticker(new)
        if set(replacements).intersection(replacements.values()):
            raise ValueError("Chained or cyclic replacements are not supported.")
    except ValueError as exc:
        p.error(str(exc))
    with closing(market.connect()) as c:
        store.init(c)
        for item in store.repair_symbols(c,replacements,a.apply):
            print(f"{item['old']} -> {item['new']}: {item['status']}"+(f" ({item['name']}; {item['lists']} lists; active={item['active']})" if 'name' in item else ""))
    if not a.apply:
        print("Preview only. Use --apply after reviewing the company names.")


if __name__=="__main__":
    main()
