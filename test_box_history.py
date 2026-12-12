import unittest
import pandas as pd
import numpy as np
from box_history import history, report, figure
from engine import box

class HistoryTests(unittest.TestCase):
    def setUp(self):
        c=100+4*np.sin(np.arange(140)*.8)+np.arange(140)*.05
        self.d=pd.DataFrame(dict(Open=c-.3,High=c+1,Low=c-1,Close=c,Volume=np.arange(140)+1000),index=pd.bdate_range('2025-01-01',periods=140))
    def test_same_engine(self):
        for flat in (False,True):
            for n in (10,15,20,30,40):
                h=history(self.d,n,60,flat)
                b=box(self.d,n,flat)
                for k in ('lower','upper','width_pct','valid','position'):
                    self.assertEqual(h.iloc[-1][k],b[k])
    def test_prefix(self):
        a=history(self.d,20,100); b=history(self.d.iloc[:-5],20,100)
        pd.testing.assert_frame_equal(a.loc[a.index.intersection(b.index)],b.loc[a.index.intersection(b.index)])
    def test_gap(self):
        h=history(self.d.drop(self.d.index[-5]),20,40,sessions=self.d.index)
        self.assertTrue(pd.isna(h.iloc[-1].lower)); self.assertEqual(h.iloc[-1].state,'不明')
    def test_report_and_figure(self):
        h=history(self.d,20,100)
        self.assertEqual(len(h),100); self.assertIn('CMF,OBV20,RVOL',report(h,'META','米国株',20)); self.assertIn('2025-',report(h,'META','米国株',20)); self.assertGreater(len(figure(h,'META',20).data),5)
if __name__=='__main__': unittest.main()
