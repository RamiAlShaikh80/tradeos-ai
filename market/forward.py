"""Experimental forward ledger for Biquote strict signals only."""
import json, datetime as dt, urllib.request, math
from pathlib import Path
from market.biquote import evaluate,SYMBOLS,UTC
P=Path('market/reports/forward.json')
def stamp(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def advance(t,bars,now):
    for b in sorted(bars,key=lambda b:b['openTime']):
        start=stamp(b['openTime']); end=start+dt.timedelta(minutes=5)
        if b.get('isOpen') is not False or end>now or start<stamp(t['eligibleFrom']) or end<=stamp(t['lastChecked']): continue
        o,h,l,c=map(float,(b['open'],b['high'],b['low'],b['close']))
        if not all(math.isfinite(x) and x>0 for x in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h: raise ValueError('Invalid candle')
        if start>stamp(t['lastChecked']):
            t['status']='DATA_GAP';return
        side=t['side']
        if t['status']=='PENDING':
            t['entry']=o;t['sl']=o-side*t['risk']
            for j in (1,2,3):t['tp'+str(j)]=o+side*j*t['risk']
            t['status']='OPEN';t['openedAt']=start.isoformat()
        t['lastChecked']=end.isoformat()
        stop=l<=t['sl'] if side==1 else h>=t['sl']
        if stop:
            t['status']='STOPPED';t['exit']=min(o,t['sl']) if side==1 else max(o,t['sl'])
        else:
            for j in (1,2,3):
                target=t['tp'+str(j)]
                if (h>=target if side==1 else l<=target):t['highestTP']=max(t['highestTP'],j)
            if t['highestTP']==3:t['status']='TARGET3';t['exit']=t['tp3']
        if t['status'] in ('STOPPED','TARGET3'):
            t['closedAt']=end.isoformat();t['R']=side*(t['exit']-t['entry'])/t['risk'];return
def main():
    now=dt.datetime.now(UTC)
    d=json.loads(P.read_text()) if P.exists() else {'mode':'paper only','trades':[]}
    for s in SYMBOLS:
        try:
            with urllib.request.urlopen(f'https://biquote.io/api/{s}/ohlc?interval=5m&limit=300',timeout=10) as r:bars=json.load(r)['bars']
            for t in d['trades']:
                if t['pair']==s and t['status'] in ('PENDING','OPEN'):advance(t,bars,now)
            p=evaluate(s,now)
            if p['decision'] not in ('BUY','SELL') or stamp(p['expiresAt'])<=now:continue
            if any(t['pair']==s and t['status'] in ('PENDING','OPEN') for t in d['trades']):continue
            key=s+'|'+p['expiresAt']
            if any(t['id']==key for t in d['trades']):continue
            risk=abs(p['entry']-p['sl'])
            if not math.isfinite(risk) or risk<=0:continue
            start=now.replace(second=0,microsecond=0)+dt.timedelta(minutes=5-now.minute%5)
            d['trades'].append(dict(id=key,pair=s,side=1 if p['decision']=='BUY' else -1,status='PENDING',risk=risk,observedAt=now.isoformat(),eligibleFrom=start.isoformat(),lastChecked=start.isoformat(),highestTP=0))
        except Exception as e:print(s,type(e).__name__,str(e))
    d['generatedAt']=now.isoformat()
    P.parent.mkdir(exist_ok=True);P.write_text(json.dumps(d,allow_nan=False,indent=2)+'\n')
if __name__=='__main__':main()
