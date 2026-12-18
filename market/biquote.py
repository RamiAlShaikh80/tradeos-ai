"""Experimental paper analysis; never places orders."""
import json, urllib.request, datetime, math

SYMBOLS = ('XAUUSD','XAGUSD','USTEC')
INTERVALS = {'5m':5,'15m':15,'1h':60,'4h':240}
UTC = datetime.timezone.utc

def ema(values,n):
    out=[values[0]]
    for x in values[1:]:
        out.append(out[-1]+2*(x-out[-1])/(n+1))
    return out

def wilder(values,n=14):
    v=sum(values[:n])/n
    for x in values[n:]:
        v=(v*(n-1)+x)/n
    return v

def analyze(bars,minutes,now,allow_stale=False):
    rows=sorted((b for b in bars if b.get('isOpen') is False),key=lambda b:b['openTime'])
    if len(rows)<100: raise ValueError('Insufficient history')
    ts=[datetime.datetime.fromisoformat(b['openTime'].replace('Z','+00:00')) for b in rows]
    if len(set(ts))!=len(ts): raise ValueError('Duplicate candles')
    end=ts[-1]+datetime.timedelta(minutes=minutes)
    age=(now-end).total_seconds()
    if age<0 or (not allow_stale and age>minutes*60+90): raise ValueError('Stale or future candle')
    o,h,l,c=([float(b[k]) for b in rows] for k in ('open','high','low','close'))
    if not all(math.isfinite(x) and x>0 for a in (o,h,l,c) for x in a): raise ValueError('Invalid prices')
    if not all(lo<=min(op,cl)<=max(op,cl)<=hi for op,hi,lo,cl in zip(o,h,l,c)): raise ValueError('Invalid OHLC')
    d=[b-a for a,b in zip(c,c[1:])]
    g=wilder([max(x,0) for x in d]); z=wilder([max(-x,0) for x in d])
    rsi=100-100/(1+g/z) if z else (100 if g else 50)
    atr=wilder([max(h[i]-l[i],abs(h[i]-c[i-1]),abs(l[i]-c[i-1])) for i in range(1,len(c))])
    m=[a-b for a,b in zip(ema(c,12),ema(c,26))]
    return dict(fresh=0<=age<=minutes*60+90,close=c[-1],ema20=ema(c,20)[-1],ema50=ema(c,50)[-1],rsi=rsi,atr=atr,macd=m[-1],signal=ema(m,9)[-1],support=min(l[-21:-1]),resistance=max(h[-21:-1]),closedAt=end.isoformat())

def read(symbol,interval,now,allow_stale=False):
    url=f'https://biquote.io/api/{symbol}/ohlc?interval={interval}&limit=300'
    with urllib.request.urlopen(url,timeout=10) as r:
        return analyze(json.load(r)['bars'],INTERVALS[interval],now,allow_stale)

def evaluate(symbol,now):
    result=dict(pair=symbol,decision='WAIT',source='Biquote',mode='paper only')
    try:
        frames={i:read(symbol,i,now,allow_stale=True) for i in INTERVALS}
        result['frames']=frames
        if not all(x['fresh'] for x in frames.values()):
            result['reason']='Stale data — last known prices only'
            return result
        f=frames['5m']
        # Experimental breakout rules, not backtested.
        up=all(x['ema20']>x['ema50'] and x['macd']>x['signal'] for x in frames.values())
        down=all(x['ema20']<x['ema50'] and x['macd']<x['signal'] for x in frames.values())
        side=1 if up and f['close']>f['resistance'] and 50<f['rsi']<75 else -1 if down and f['close']<f['support'] and 25<f['rsi']<50 else 0
        if side and f['atr']>0:
            entry=f['close']; risk=1.5*f['atr']
            result.update(decision='BUY' if side==1 else 'SELL',entry=entry,sl=entry-side*risk,tp1=entry+side*risk,tp2=entry+side*2*risk,tp3=entry+side*3*risk,expiresAt=(datetime.datetime.fromisoformat(f['closedAt'])+datetime.timedelta(minutes=5)).isoformat())
        else: result['reason']='No aligned breakout'
    except Exception as e:
        result['reason']=str(e)
    return result

if __name__=='__main__':
    now=datetime.datetime.now(UTC)
    print(json.dumps({'mode':'paper only','liveSignalsEnabled':False,'results':[evaluate(s,now) for s in SYMBOLS]},allow_nan=False))
