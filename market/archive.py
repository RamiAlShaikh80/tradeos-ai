"""Archive public closed candles; no credentials or trading."""
import json, datetime as dt, urllib.request
from pathlib import Path
from market.biquote import SYMBOLS, INTERVALS, UTC
def main():
    root=Path('market/history');root.mkdir(exist_ok=True)
    for s in SYMBOLS:
        for k,m in INTERVALS.items():
            p=root/f'{s}-{k}.json'
            old=json.loads(p.read_text()) if p.exists() else []
            with urllib.request.urlopen(f'https://biquote.io/api/{s}/ohlc?interval={k}&limit=300',timeout=15) as r:
                bars=json.load(r)['bars']
            now=dt.datetime.now(UTC)
            merged={b['openTime']:b for b in old}
            for b in bars:
                if b.get('isOpen') is False and dt.datetime.fromisoformat(b['openTime'].replace('Z','+00:00'))+dt.timedelta(minutes=m)<=now:
                    merged[b['openTime']]={key:b[key] for key in ('openTime','open','high','low','close','isOpen')}
            cutoff=now-dt.timedelta(days=120)
            rows=sorted((b for b in merged.values() if dt.datetime.fromisoformat(b['openTime'].replace('Z','+00:00'))>=cutoff),key=lambda b:b['openTime'])
            p.write_text(json.dumps(rows,separators=(',',':'))+'\n')
            print(s,k,len(rows))
if __name__=='__main__':main()
