import unittest
import numpy as np
import pandas as pd
from width_study import annotate, width_figure, summary
from market_box import history, overview

class WidthStudy(unittest.TestCase):
    def test_spy_reference(self):
        h=pd.DataFrame({'lower':[686.05266602,687.22334961,708.81722427,714.64554031,717.97861755,724.21287125], 'upper':[728.30576584,728.95530731,728.95530731,728.95530731,728.95530731,731.7924852], 'width_pct':[6.15887116,6.07254653,2.84108263,2.00235868,1.5288324,1.04660028], 'ls':[0]*5+[1.4787973], 'hs':[0]*5+[-1.59500092], 'valid':[False]*6,'date':pd.bdate_range('2026-12-04',periods=6).strftime('%Y-%m-%d')})
        a=annotate(h); r=a.iloc[-1]
        self.assertAlmostEqual(r.width_change_1d_pp,-.48223212)
        self.assertAlmostEqual(r.width_change_5d_pp,-5.11227088)
        self.assertAlmostEqual(r.fit_width_change_per_bar,-3.07379822)
        self.assertEqual(r.boundary_move_1d,'天井上昇・床上昇'); self.assertEqual(r.width_state_1d,'縮小')
        self.assertEqual(r.fit_width_direction,'狭まる傾斜')
        self.assertIn('縮小',summary(r)); width_figure(a).to_json()
    def test_missing_no_bridge(self):
        a=annotate(pd.DataFrame({'lower':[100]*7,'upper':[104,105,np.nan,105,105,105,106],'width_pct':[4,5,np.nan,5,5,5,6]}))
        self.assertEqual(a.iloc[3].width_state_1d,'比較不可'); self.assertEqual(a.iloc[-1].width_state_5d,'比較不可'); self.assertEqual(a.iloc[-1].width_state_1d,'拡大'); self.assertEqual(a.iloc[4].width_state_1d,'ほぼ横ばい')
    def test_prefix_and_missing(self):
        i=np.arange(80); c=100+.1*i+3*np.sin(i*1.2)
        d=pd.DataFrame(dict(Open=c-.2,High=c+.6,Low=c-.6,Close=c,Volume=1000+i),index=pd.bdate_range('2025-01-01',periods=len(i)))
        a=history(d,20,1,d.index); b=history(d,20,40,d.index)
        self.assertAlmostEqual(a.iloc[-1].width_change_5d_pp,b.iloc[-1].width_change_5d_pp)
        prior=history(d.iloc[:-1],20,1,d.index)
        self.assertAlmostEqual(a.iloc[-1].width_change_1d_pp,a.iloc[-1].width_pct-prior.iloc[-1].width_pct)
        missing=history(d.drop(d.index[-3]),20,1,d.index); self.assertEqual(missing.iloc[-1].width_state_1d,'比較不可')
        table,_=overview({'SPY':d},{'SPY':'market','MISSING':'missing'},'SPY',d.index[-1],20,d.index)
        self.assertTrue(pd.isna(table.iloc[1].width_change_1d_pp))
        self.assertTrue(pd.isna(table.iloc[1].width_state_1d))
    def test_all_invalid(self):
        d=pd.DataFrame({'date':['a','b'],'valid':[None,None]})
        a=annotate(d); self.assertEqual(a.iloc[-1].width_state_1d,'比較不可'); width_figure(a).to_json()
if __name__=='__main__': unittest.main()
