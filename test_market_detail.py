import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from market_detail import *
from market_ui import pricefig,weekfig,comparefig,breadth_history


def bars(c):
    c=np.asarray(c,dtype=float); idx=pd.bdate_range('2023-01-02',periods=len(c)); return pd.DataFrame({'Open':c,'High':c*1.015,'Low':c*.985,'Close':c,'Volume':10000},index=idx)

class MarketTests(unittest.TestCase):
    def setUp(self):
        self.d=bars(np.r_[np.linspace(100,200,300),np.repeat(200,60),np.linspace(199,90,140),np.repeat(90,220)])
        self.sessions=self.d.index
    def test_four_stages(self):
        w=legacy_weekly_regime(self.d,self.sessions); self.assertTrue(set([S1,S2,S3,S4]).issubset(set(w.Stage)))
    def test_no_future(self):
        d=self.d; w=weekly_regime(d,self.sessions); stages=daily_regime(d,w)
        for i in [300,345,380,445,525]:
            part=d.iloc[:i]; ww=weekly_regime(part,self.sessions); self.assertEqual(stages.loc[part.index[-1]],ww.Stage.iloc[-1]); self.assertLessEqual(ww.Actual.iloc[-1],part.index[-1])
    def test_unknown_on_short_or_gap(self):
        w=weekly_regime(self.d.tail(60),self.sessions); self.assertEqual(w.Stage.iloc[-1],UNKNOWN)
        w=weekly_regime(self.d.drop(self.d.index[-10]),self.sessions); self.assertEqual(w.Stage.iloc[-1],UNKNOWN)
    def test_breadth_denominator(self):
        d=self.d; u=universe({'M':d,'A':d}, {'A':'A','B':'B'},'M'); b=breadth(u); self.assertEqual(b.iloc[0]['有効'],1); self.assertEqual(b.iloc[0]['全対象'],2)
    def test_events_and_pending(self):
        d=self.d.copy(); d.iloc[-5:,d.columns.get_loc('Close')]=[89,90,95,96,97]
        with patch('market_detail.box',return_value={'valid':True,'upper':92}):
            e=box_events({'M':d},{'M':'market'},'M',self.sessions,30,10)
        self.assertTrue((e['評価状態']!='評価済').any()); self.assertEqual(event_summary(e)['観測ETF日数'].sum(),30)
        self.assertEqual(event_summary(e)['評価済'].sum(),0)
    def test_chart_build(self):
        d=self.d; w=weekly_regime(d,self.sessions); self.assertGreater(len(pricefig(d,w,126).data),0); self.assertGreater(len(weekfig(w,50).data),0); self.assertGreater(len(comparefig({'M':d},{'M':'市場'},'M').data),0); self.assertEqual(breadth_history({'M':d},{'M':'市場'},'M')['有効'].iloc[-1],1)
    def test_latest_closed(self):
        s=pd.DataFrame({'market_close':pd.to_datetime(['2026-12-10 21:00Z','2026-12-11 21:00Z'])},index=pd.to_datetime(['2026-12-10','2026-12-11'])); self.assertEqual(str(latest_closed(s,pd.Timestamp('2026-12-12 10:00+09:00'))),'2026-12-11'); self.assertEqual(str(latest_closed(s,pd.Timestamp('2026-12-11 21:15Z'))),'2026-12-10')
    def test_vix_stale(self):
        class Mock:
            def Ticker(self,t): return self
            def history(self,**kwargs): return pd.DataFrame({'Close':[25.]},index=[pd.Timestamp('2026-12-10')])
        v,e=get_vix(Mock(),'2026-12-01','2026-12-12',pd.Timestamp('2026-12-11')); self.assertIsNone(v); self.assertIn('最新確定日',e)
if __name__=='__main__': unittest.main()
