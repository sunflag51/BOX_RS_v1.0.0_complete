import unittest
import pandas as pd
import numpy as np
from unittest.mock import patch
from bottom import evaluate,screen,EARLY,REBOUND,TREND,PULLBACK,OTHER,MISSING,BROKEN

class BottomTests(unittest.TestCase):
    def setUp(self):
        self.a=dict(ticker='AMZN',name='Amazon',kind='水平型',valid=True,eligible=True,comparison_complete=True,liquidity_ok=True,close=249.89,lower=245.697603,upper=272.992007,position=15.359913,cmf=-.121353,cmf5=.065705,obv20=-16.118594,obv5=2.108957,rvol=.822291,sector_rs20=-.673514,rs20=1.398295,rs63=5.464098,ma30=253.875668,ma30_slope=-1.112333,week_close=254.520004,date='2026-12-10',signal=False,warning='RS条件未成立/不足／市場急落・見送り')
    def ev(self,**kw): return evaluate(dict(self.a,**kw),market_state='急落警戒')
    def test_amazon(self):
        a=self.ev(); self.assertEqual(a['bottom_stage'],EARLY); self.assertFalse(a['bottom_rebound']); self.assertFalse(a['bottom_trend']); self.assertIn('見送り',a['bottom_market_gate'])
    def test_threshold(self): self.assertEqual(evaluate(self.a,near=10)['bottom_stage'],OTHER)
    def test_lower_break(self): self.assertEqual(self.ev(close=240,position=-1)['bottom_stage'],BROKEN)
    def test_invalid(self): self.assertEqual(self.ev(valid=False)['bottom_stage'],OTHER)
    def test_ineligible(self): self.assertEqual(self.ev(eligible=False)['bottom_stage'],MISSING)
    def test_nan(self): self.assertEqual(self.ev(obv5=float('nan'))['bottom_stage'],MISSING)
    def test_no_improvement(self): self.assertEqual(self.ev(obv5=0)['bottom_stage'],OTHER)
    def test_pg(self): self.assertEqual(self.ev(cmf=-.031385,cmf5=-.102406,obv20=37.021241,obv5=13.179733,position=4.75)['bottom_stage'],OTHER)
    def test_positive_separate(self): self.assertEqual(self.ev(cmf=.178,cmf5=.045,obv20=30,obv5=9)['bottom_stage'],PULLBACK)
    def test_ranking_and_signal_preserved(self):
        t=pd.DataFrame([self.a,dict(self.a,ticker='B',cmf5=.1),dict(self.a,ticker='C',cmf5=-.1,signal=True)])
        r=screen(t,market_state='急落警戒'); self.assertEqual(r.ticker.tolist(),['B','AMZN','C']); self.assertEqual(r.bottom_rank.iloc[0],1); self.assertTrue(pd.isna(r.bottom_rank.iloc[2])); self.assertTrue(r.signal.iloc[2]); self.assertNotIn('bottom_stage',t)
    def test_ref_missing_not_promoted(self): self.assertEqual(self.ev(comparison_complete=False)['bottom_stage'],MISSING)
    def test_stage2_and_3(self):
        dates=pd.bdate_range(end=self.a['date'],periods=40); p=np.linspace(230,249.89,40)
        d=pd.DataFrame({'Open':p-1,'Close':p,'High':p+1,'Low':p-2,'Volume':100},index=dates)
        a=dict(self.a,cmf=.05,rvol=1.3,sector_rs20=2,ma30=245,ma30_slope=1,warning='限定条件で警戒なし')
        with patch('bottom.indicators',return_value=pd.DataFrame({'CMF':[-.1]*39+[.05]},index=dates)):
            self.assertEqual(evaluate(a,d,'急落警戒')['bottom_stage'],REBOUND)
            self.assertEqual(evaluate(a,d,'上昇型（第2候補）')['bottom_stage'],TREND)
            self.assertNotEqual(evaluate(a,d,'下降型（第4候補）')['bottom_stage'],TREND)
            self.assertFalse(evaluate(dict(a,rvol=.9),d,'上昇型（第2候補）')['bottom_rebound'])
            self.assertFalse(evaluate(a,d.iloc[:-1],'上昇型（第2候補）')['bottom_rebound'])
        self.assertFalse(evaluate(a,None,'上昇型（第2候補）')['bottom_rebound'])
