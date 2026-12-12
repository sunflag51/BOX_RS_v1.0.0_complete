import unittest
import numpy as np
import pandas as pd
from nisa import *
from recovery import *
from test_market_detail import bars
from market_detail import legacy_weekly_regime

class NewTests(unittest.TestCase):
    def test_nisa_full(self):
        t=pd.DataFrame({'つみたて実績':[1200000]*5,'成長実績':[2400000]*5,'つみたて予定':[0]*5,'成長予定':[0]*5}); self.assertEqual(plan_summary(t)['残枠'],0)
        t.loc[0,'成長予定']=1
        with self.assertRaises(ValueError): plan_summary(t)
    def test_nisa_lifetime(self):
        t=pd.DataFrame({'つみたて実績':[0],'成長実績':[0],'つみたて予定':[0],'成長予定':[2400000]})
        with self.assertRaises(ValueError): plan_summary(t,0,12000000)
    def test_position(self):
        self.assertEqual(position(100,98)[0],-2); self.assertAlmostEqual(position(100,98)[1],-2); self.assertEqual(position(0,0),(None,None))
    def test_comparison(self):
        t=comparison(2400000,[30000,27000,33000]); self.assertAlmostEqual(t.iloc[0]['最終評価額（円）'],2640000); self.assertAlmostEqual(t.iloc[-1]['損益（円）'],0)
    def test_missing_not_new(self):
        t=pd.DataFrame({'A':[UNKNOWN,S2,S3,S2],'B':[S3,S2,S2,UNKNOWN]}); z=counts(t); self.assertEqual(z['新規第2移行数'].tolist(),[0,1,0,1]); self.assertEqual(z['有効銘柄数'].tolist(),[1,2,2,1])
    def test_history_no_future(self):
        d=bars(np.linspace(100,200,400)); t,q=stage_history({'M':d,'A':d},{'M':'market','A':'sector','B':'missing'},'M',d.index); part=d.iloc[:350]; tt,_=stage_history({'M':part,'A':part},{'M':'market','A':'sector','B':'missing'},'M',d.index); pd.testing.assert_frame_equal(t.loc[tt.index],tt); self.assertTrue(t.B.eq(UNKNOWN).all())
    def test_direction(self):
        d=bars(np.r_[np.linspace(100,200,300),np.linspace(200,180,45)]); w=legacy_weekly_regime(d,d.index); p,t=direction(d,w,pd.DataFrame({'5日%':[-3]*11})); self.assertEqual(w.Stage.iloc[-1],S3); self.assertIn('警戒',p); self.assertGreaterEqual(t.状態.eq('下降警戒').sum(),4)
if __name__=='__main__': unittest.main()
