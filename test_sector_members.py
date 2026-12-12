import unittest
from io import BytesIO
import pandas as pd
import numpy as np
from sector_members import parse_ssga, compare, summary
from darvas_study import inspect

class MembersTests(unittest.TestCase):
    def test_parse(self):
        b=BytesIO(); pd.DataFrame([['As of','2026-12-10',None],['Ticker','Name','Weight'],['META','Meta',60],['GOOGL','Alphabet',39],['','Cash',1]]).to_excel(b,index=False,header=False)
        a,ex=parse_ssga(b.getvalue(),'XLC'); self.assertEqual(a.ticker.tolist(),['META','GOOGL']); self.assertEqual(a.source_date.tolist(),['2026-12-10']*2); self.assertEqual(a.weight.sum(),99); self.assertIn('Cash',ex)
    def test_all_rows_including_failure(self):
        dates=pd.bdate_range('2025-01-01',periods=260); x=100+3*np.sin(np.arange(260)*np.pi/3)
        d=pd.DataFrame({'Open':x,'High':x+.5,'Low':x-.5,'Close':x,'Volume':1000},index=dates)
        a=pd.DataFrame([dict(ticker='A',name='A',sector='XLC',weight=60),dict(ticker='B',name='B',sector='XLC',weight=40)])
        table,h=compare(a,{'A':d,'XLC':d,'SPY':d},{'B':'取得失敗'},'SPY',dates[-1],dates)
        self.assertEqual(len(table),2); self.assertEqual(table.iloc[1].status,'比較不可'); self.assertEqual(table.iloc[0].rs20_market,0); self.assertIn('A',h)
        g=summary(table).iloc[0]; self.assertEqual(g['対象'],2); self.assertEqual(g['計算可能'],1); self.assertEqual(g['比較不可'],1); self.assertEqual(g['計算可能保有比率%'],60)
    def test_all_missing(self):
        dates=pd.bdate_range('2025-01-01',periods=260); a=pd.DataFrame([dict(ticker='A',name='A',sector='XLC',weight=np.nan)])
        table,h=compare(a,{}, {},'SPY',dates[-1],dates); g=summary(table).iloc[0]; self.assertEqual(g['比較不可'],1); self.assertTrue(pd.isna(g['対象保有比率%']))
    def test_darvas_no_lookahead_and_fixed(self):
        dates=pd.bdate_range('2026-01-01',periods=11)
        hi=[110,109,108,107,106,107,108,109,109,112,108]; lo=[100,99,99,99,95,96,97,98,99,100,99]; close=[(h+l)/2 for h,l in zip(hi,lo)]
        d=pd.DataFrame(dict(High=hi,Low=lo,Close=close),index=dates)
        a=inspect(d.iloc[:8],dates,dates[7],8); self.assertEqual(a['darvas_status'],'新BOX確認（当日突破判定なし）'); self.assertEqual(a['darvas_top'],110); self.assertEqual(a['darvas_bottom'],95)
        b=inspect(d.iloc[:10],dates,dates[9],10); self.assertEqual(b['darvas_intraday'],'上限超え'); self.assertEqual(b['darvas_status'],'日中上限超え・終値範囲内'); self.assertEqual(b['darvas_top'],110)
    def test_darvas_missing(self):
        dates=pd.bdate_range('2026-01-01',periods=4); d=pd.DataFrame({'High':100,'Low':90,'Close':95},index=dates).drop(dates[1]); self.assertEqual(inspect(d,dates,dates[-1],4)['darvas_status'],'比較不可')
if __name__=='__main__': unittest.main()
