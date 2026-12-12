import unittest
import numpy as np
import pandas as pd
from engine import box
from market_box import history, overview, figure

class TestMarketBox(unittest.TestCase):
    def setUp(self):
        i=np.arange(130); c=100+.1*i+3*np.sin(i*1.2)
        self.d=pd.DataFrame(dict(Open=c-.2,High=c+.6,Low=c-.6,Close=c,Volume=1000+i),index=pd.bdate_range('2025-01-01',periods=len(i)))
    def test_same_engine_and_no_future(self):
        h=history(self.d,20,40,self.d.index)
        for _,r in h.iterrows():
            d=self.d.loc[:r.date]; b=box(d,20)
            self.assertAlmostEqual(r.lower,b['lower']); self.assertAlmostEqual(r.upper,b['upper'])
            self.assertEqual(r.valid,b['valid']); self.assertEqual(r.fit_end,d.index[-2].date().isoformat())
        d=self.d.copy(); d.iloc[-1,d.columns.get_loc('Close')]+=0.1
        self.assertAlmostEqual(history(d,20,1).iloc[0].upper,h.iloc[-1].upper)
    def test_missing_and_stale(self):
        d=self.d; table,_=overview({'SPY':d,'XLK':d.iloc[:-1]}, {'SPY':'market','XLK':'tech','XLF':'finance'},'SPY',d.index[-1],20,d.index)
        self.assertEqual(table.iloc[1].status,'未取得・基準日不一致'); self.assertEqual(table.iloc[2].status,'未取得・基準日不一致')
        h=history(d.drop(d.index[-3]),20,1,d.index); self.assertEqual(h.iloc[-1].status,'計算期間に取引日欠損')
    def test_figure_and_flat(self):
        h=history(self.d,20,21,flat=True); r=h.iloc[-1].to_dict()
        self.assertEqual(r['ls'],0); self.assertEqual(r['hs'],0)
        for fitted in [False,True]:
            fig=figure(h,r,True,fitted); self.assertEqual(fig.data[-1].type,'candlestick'); self.assertEqual(len(fig.data[-1].x),21)
    def test_chart_with_no_boxes(self):
        h=history(self.d.iloc[:5],20,5); fig=figure(h,h.iloc[-1].to_dict(),True,True); self.assertEqual(len(fig.data),1)

if __name__=='__main__': unittest.main()
