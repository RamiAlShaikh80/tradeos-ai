import unittest, datetime as dt
from market.biquote import analyze, UTC

class FreshnessTests(unittest.TestCase):
    def setUp(self):
        self.now=dt.datetime(2026,12,22,20,10,tzinfo=UTC)
        self.bars=[dict(openTime=(self.now-dt.timedelta(minutes=5*(120-i))).isoformat(),open=100,high=101,low=99,close=100,isOpen=False) for i in range(120)]
    def test_fresh(self):
        self.assertTrue(analyze(self.bars,5,self.now)['fresh'])
    def test_stale_rejected(self):
        with self.assertRaises(ValueError):
            analyze(self.bars,5,self.now+dt.timedelta(minutes=7))
    def test_stale_display_only(self):
        self.assertFalse(analyze(self.bars,5,self.now+dt.timedelta(minutes=7),True)['fresh'])
    def test_future_rejected(self):
        with self.assertRaises(ValueError):
            analyze(self.bars,5,self.now-dt.timedelta(seconds=1),True)
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            analyze(self.bars+[self.bars[-1]],5,self.now)
    def test_unclosed_excluded(self):
        b=dict(self.bars[-1],openTime=self.now.isoformat(),isOpen=True,close=999)
        self.assertEqual(analyze(self.bars+[b],5,self.now)['close'],100)
    def test_invalid_ohlc(self):
        self.bars[-1]['high']=90
        with self.assertRaises(ValueError):
            analyze(self.bars,5,self.now)
if __name__=='__main__': unittest.main()
