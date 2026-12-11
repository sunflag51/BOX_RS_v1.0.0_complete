import unittest
from unittest.mock import patch
import pandas as pd
from price_data import acquire
from test_price_data import MockYF
from copy_ui import copy_html
from monitor import box_monitor
from scan import scan
import test_scan
from engine import WINDOWS

class Regression104(unittest.TestCase):
    def setUp(self):
        self.idx=pd.bdate_range('2025-01-01',periods=240)
        self.d=pd.DataFrame(dict(Open=100.,High=102.,Low=99.,Close=101.,Volume=10000),index=self.idx)
        self.sectors=[f'{i}.T' for i in range(1617,1634)]
        self.args=(self.idx[0].date(),(self.idx[-1]+pd.Timedelta(days=1)).date(),self.idx[-1],self.idx)
    def test_all_17_sector_fallback(self):
        yf=MockYF(self.d)
        with patch.object(yf,'download',return_value=pd.DataFrame()):
            d,f,l=acquire(yf,'1306.T',self.sectors,['STOCK'],*self.args,stock_retries=0)
        self.assertEqual(set(d),{'1306.T',*self.sectors}); self.assertEqual(set(f),{'STOCK'})
        self.assertEqual([t for t,r in yf.calls if r],['1306.T',*self.sectors])
    def test_partial_6_to_17(self):
        yf=MockYF(self.d)
        class Partial(MockYF):
            def download(self,tickers,**kw):
                if isinstance(tickers,str): return self.d
                return pd.concat({t:self.d for t in tickers if t in self.ok},axis=1) if any(t in self.ok for t in tickers) else pd.DataFrame()
        yf=Partial(self.d); yf.ok=set(self.sectors[:6]); d,f,l=acquire(yf,'1306.T',self.sectors,[],*self.args)
        self.assertEqual(len(d),18); self.assertFalse(f); self.assertEqual(len([t for t,r in yf.calls if r]),12)
    def test_retry_preserves_valid_frames(self):
        yf=MockYF(self.d)
        existing={'1306.T':self.d,self.sectors[0]:self.d}
        d,f,l=acquire(yf,'1306.T',self.sectors[:2],[],*self.args,individual_only=True,existing=existing)
        self.assertFalse(f); self.assertEqual([t for t,r in yf.calls if r],[self.sectors[1]])
        pd.testing.assert_frame_equal(d[self.sectors[0]],self.d)
    def test_stale_sector_not_accepted(self):
        yf=MockYF(self.d.iloc[:-1]); d,f,l=acquire(yf,'1306.T',self.sectors[:1],[],*self.args,individual_only=True,existing={'1306.T':self.d})
        self.assertEqual(set(d),{'1306.T'}); self.assertIn('最新確定日不一致',f[self.sectors[0]])
    def test_explicit_rate_limit_stops(self):
        class Limit(MockYF):
            def download(self,*a,**k): raise RuntimeError('429 Too Many Requests')
        yf=Limit(self.d); d,f,l=acquire(yf,'1306.T',self.sectors,['STOCK'],*self.args)
        self.assertEqual(set(d),{'1306.T'}); self.assertEqual(set(f),{*self.sectors,'STOCK'}); self.assertTrue(all(t=='1306.T' for t,r in yf.calls))
    def test_numbered_copy(self):
        html=copy_html('操作: 07番\n次の操作: 08番','07番｜ボックス下限・反発相談コピー')
        self.assertIn('07番｜ボックス下限・反発相談コピー</button>',html); self.assertIn('次の操作: 08番',html)
    def test_monitor_keeps_reference_separate(self):
        fixture=test_scan.ScanTests(); fixture.setUp()
        t,_,_=fixture.runscan({'1306.T':fixture.m,'9064.T':fixture.d,'9861.T':fixture.d,'1630.T':fixture.m})
        m=box_monitor(t); self.assertEqual(len(m),2)
        self.assertFalse(bool(m.loc[m['銘柄']=='9064.T','研究条件成立'].iloc[0]))
        self.assertIn('下限距離%',m.columns)

if __name__=='__main__': unittest.main()
