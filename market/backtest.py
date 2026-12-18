"""Historical replay of Biquote breakout rules; no orders."""
from market.biquote import analyze, INTERVALS, SYMBOLS, UTC
import datetime as dt, urllib.request, json
def replay(raw,variant='strict'):
    rows={k:sorted([b for b in raw[k] if b.get('isOpen') is False],key=lambda b:b['openTime']) for k in INTERVALS}
    def start(b): return dt.datetime.fromisoformat(b['openTime'].replace('Z','+00:00'))
    trades=[]; active=None; eligible=0; diagnostics=dict(alignedUp=0,alignedDown=0,breakoutUp=0,breakoutDown=0,rsiBuy=0,rsiSell=0,signals=0,contiguousSignals=0)
    for i,b in enumerate(rows['5m']):
        t=start(b)
        if active:
            s,entry,risk=active['side'],active['entry'],active['risk']
            op,hi,lo=map(float,(b['open'],b['high'],b['low']))
            stop=entry-s*risk; target=entry+s*risk
            hitstop=lo<=stop if s==1 else hi>=stop
            hittarget=hi>=target if s==1 else lo<=target
            if hitstop or hittarget:
                exitprice=(min(op,stop) if s==1 else max(op,stop)) if hitstop else target
                active.update(exit=exitprice,R=s*(exitprice-entry)/risk,closedAt=t.isoformat())
                trades.append(active);active=None
        if active or i+1>=len(rows['5m']): continue
        now=t+dt.timedelta(minutes=5)
        try:
            fs={k:analyze([x for x in rows[k] if start(x)+dt.timedelta(minutes=m)<=now],m,now) for k,m in INTERVALS.items()}
        except ValueError: continue
        eligible+=1
        f=fs['5m']
        up=all(x['ema20']>x['ema50'] and x['macd']>x['signal'] for x in fs.values())
        down=all(x['ema20']<x['ema50'] and x['macd']<x['signal'] for x in fs.values())
        if variant=='hierarchical':
            up=all(fs[k]['ema20']>fs[k]['ema50'] for k in ('1h','4h')) and all(fs[k]['macd']>fs[k]['signal'] for k in ('5m','15m'))
            down=all(fs[k]['ema20']<fs[k]['ema50'] for k in ('1h','4h')) and all(fs[k]['macd']<fs[k]['signal'] for k in ('5m','15m'))
        s=1 if up and f['close']>f['resistance'] and 50<f['rsi']<75 else -1 if down and f['close']<f['support'] and 25<f['rsi']<50 else 0
        diagnostics['alignedUp']+=int(up)
        diagnostics['alignedDown']+=int(down)
        diagnostics['breakoutUp']+=int(f['close']>f['resistance'])
        diagnostics['breakoutDown']+=int(f['close']<f['support'])
        diagnostics['rsiBuy']+=int(50<f['rsi']<75)
        diagnostics['rsiSell']+=int(25<f['rsi']<50)
        diagnostics['signals']+=int(bool(s))
        nxt=rows['5m'][i+1]
        if s and f['atr']>0 and start(nxt)==now:
            diagnostics['contiguousSignals']+=1
            active=dict(side=s,entry=float(nxt['open']),risk=1.5*f['atr'],openedAt=now.isoformat())
    wins=sum(x['R']>0 for x in trades)
    equity=peak=drawdown=0
    for x in trades:
        equity+=x['R'];peak=max(peak,equity);drawdown=max(drawdown,peak-equity)
    return dict(diagnostics=diagnostics,eligibleBars=eligible,closedTrades=len(trades),wins=wins,winRate=100*wins/len(trades) if trades else None,netR=equity,maxDrawdownR=drawdown,openTrade=active,trades=trades,limitations='Limited feed history; TP1 only; excludes fees, spread and slippage except adverse stop gaps.')
def fetch(symbol):
    from pathlib import Path
    raw={}
    coverage={}
    for k in INTERVALS:
        p=Path('market/history')/f'{symbol}-{k}.json'
        if not p.exists(): raise ValueError(f'Missing archive: {p}')
        raw[k]=json.loads(p.read_text())
        times=sorted(b['openTime'] for b in raw[k])
        coverage[k]=dict(count=len(times),first=times[0] if times else None,last=times[-1] if times else None)
    results={'strict':replay(raw),'hierarchical':replay(raw,'hierarchical')}
    for r in results.values(): r['archiveCoverage']=coverage
    return results
if __name__=='__main__':
    print(json.dumps({s:fetch(s) for s in SYMBOLS},allow_nan=False,indent=2))
