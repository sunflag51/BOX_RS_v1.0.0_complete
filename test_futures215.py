import unittest
import numpy as np
import pandas as pd
from futures215 import FUTURES, quote, direction, recover_one, recovery_table, cash_anchor, cash_is_open

class TestFutures215(unittest.TestCase):
    def setUp(self):
        self.now=pd.Timestamp('2026-12-17 12:07',tz='UTC')
        self.anchor=pd.Timestamp('2026-12-17 10:00',tz='UTC')
        idx=pd.date_range('2026-12-17 09:55','2026-12-17 12:05',freq='5min',tz='UTC')
        self.f=pd.DataFrame({'Close':100+np.arange(len(idx))},index=idx)
    def test_incomplete_bar(self):
        r=quote(self.f,self.now,self.anchor,'NQ=F','NQ')
        self.assertEqual(r['最新価格'],125)
        self.assertAlmostEqual(r['基準比%'],25)
        self.assertAlmostEqual(r['60分騰落%'],100*(125/113-1))
    def test_stale(self):
        self.assertIn('保留',quote(self.f,self.now+pd.Timedelta(hours=1),self.anchor,'NQ=F','NQ')['状態'])
    def test_anchor_missing(self):
        self.assertIn('保留',quote(self.f,self.now,self.anchor-pd.Timedelta(hours=1),'NQ=F','NQ')['状態'])
    def test_naive_time(self):
        f=self.f.copy(); f.index=f.index.tz_localize(None)
        self.assertIn('保留',quote(f,self.now,self.anchor,'NQ=F','NQ')['状態'])
    def test_direction(self):
        rows=pd.DataFrame([quote(self.f,self.now,self.anchor,t,n) for t,n in FUTURES.items()])
        self.assertIn('全面上昇期待',direction(rows))
        self.assertIn('保留',direction(rows.iloc[:3]))
        rows.loc[0,'最新足終了JST']='2026-12-17T20:40:00+09:00'
        self.assertIn('保留',direction(rows))
    def test_cash_calendar(self):
        s=pd.DataFrame({'market_open':pd.to_datetime(['2026-12-16 14:30','2026-12-17 14:30'],utc=True),'market_close':pd.to_datetime(['2026-12-16 21:00','2026-12-17 21:00'],utc=True)})
        self.assertEqual(cash_anchor(s,self.now),pd.Timestamp('2026-12-16 21:00',tz='UTC'))
        self.assertFalse(cash_is_open(s,self.now)); self.assertTrue(cash_is_open(s,self.now+pd.Timedelta(hours=4)))
    def prices(self,values):
        c=np.array(values,dtype=float); return pd.DataFrame({'Close':c,'Low':c-1,'High':c+1,'Volume':1000},index=pd.bdate_range('2026-10-01',periods=len(c)))
    def test_recovery(self):
        d=self.prices(np.arange(100,126)); b=self.prices(np.full(26,100))
        r=recover_one(d,b,d.index[-1],d.index)
        # Linear growth has declining rolling percentage returns; faster recent growth is needed.
        d=self.prices(np.r_[np.full(20,100),np.arange(101,107)])
        r=recover_one(d,b,d.index[-1],d.index)
        self.assertEqual(r['回復点(4点満点)'],4)
        self.assertIn('4条件成立',r['独自日足状態'])
    def test_relative_only(self):
        d=self.prices(np.r_[np.full(20,100),np.arange(99,93,-1)])
        b=self.prices(np.r_[np.full(20,100),np.arange(98,86,-2)])
        r=recover_one(d,b,d.index[-1],d.index)
        self.assertLess(r['5日騰落%'],0); self.assertGreater(r['RS20の5日変化pp'],0)
        self.assertIn('相対改善のみ',r['独自日足状態'])
    def test_missing_and_basic_unchanged(self):
        d=self.prices(np.arange(100,126)); b=self.prices(np.full(26,100)); table=pd.DataFrame({'ticker':['XLK'],'sector':['XLK'],'weinstein_stage':['第4ステージ候補']}); old=table.copy()
        r=recovery_table({'XLK':d,'SPY':b},table,'SPY',{'XLK':'情報技術','XLC':'通信'},d.index[-1],d.index)
        self.assertEqual(r.iloc[0]['基本週足候補'],'第4ステージ候補'); self.assertIn('保留',r.iloc[1]['独自日足状態']); pd.testing.assert_frame_equal(table,old)
        with self.assertRaises(ValueError): recover_one(d.drop(d.index[10]),b,d.index[-1],d.index)
if __name__=='__main__': unittest.main()
