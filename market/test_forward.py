import unittest, datetime as dt
from market.forward import advance
T=dt.datetime(2026,12,18,12,tzinfo=dt.timezone.utc)
def trade(side):
    return dict(side=side,status='PENDING',risk=1,eligibleFrom=T.isoformat(),lastChecked=T.isoformat(),highestTP=0)
def bar(i,o,h,l,c):
    return dict(openTime=(T+dt.timedelta(minutes=5*i)).isoformat(),open=o,high=h,low=l,close=c,isOpen=False)
class ForwardTests(unittest.TestCase):
    def test_buy_targets(self):
        t=trade(1)
        advance(t,[bar(0,100,101.2,99.5,101)],T+dt.timedelta(minutes=5))
        self.assertEqual((t['status'],t['highestTP']),('OPEN',1))
        advance(t,[bar(1,101,102.2,100,102),bar(2,102,103.2,101,103)],T+dt.timedelta(minutes=15))
        self.assertEqual((t['status'],t['highestTP'],t['R']),('TARGET3',3,3))
    def test_sell_targets(self):
        t=trade(-1)
        advance(t,[bar(0,100,100.5,96.5,97)],T+dt.timedelta(minutes=5))
        self.assertEqual((t['status'],t['R']),('TARGET3',3))
    def test_stop_priority(self):
        for side in (1,-1):
            t=trade(side)
            advance(t,[bar(0,100,104,96,100)],T+dt.timedelta(minutes=5))
            self.assertEqual((t['status'],t['R']),('STOPPED',-1))
    def test_gap(self):
        t=trade(1)
        advance(t,[bar(1,100,101,99,100)],T+dt.timedelta(minutes=10))
        self.assertEqual(t['status'],'DATA_GAP')
    def test_unclosed(self):
        t=trade(1)
        advance(t,[bar(0,100,104,96,100)],T+dt.timedelta(minutes=2))
        self.assertEqual(t['status'],'PENDING')
if __name__=='__main__':unittest.main()
