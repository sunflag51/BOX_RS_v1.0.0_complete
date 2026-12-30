import unittest
import numpy as np
import pandas as pd
from etf_target import etf_options, etf_selection
from universe_sources import US, JP
from market_detail import US_REFS, JP_REFS
from basic_core import evaluate, counts
from consult_only import payload
from test_market_detail import bars

class SingleETFTests(unittest.TestCase):
    def test_us_sector(self):
        row, refs=etf_selection('XLK',US_REFS,US)
        self.assertEqual(row,dict(ticker='XLK',name='情報技術',sector='XLK',source_date='ETF指定',weight=None))
        self.assertEqual(refs,['XLK'])
        self.assertEqual(len(etf_options(US_REFS,US)),16)
    def test_japan_sector(self):
        row, refs=etf_selection('1626.T',JP_REFS,JP)
        self.assertEqual(row['ticker'],'1626.T'); self.assertEqual(refs,['1626.T'])
        self.assertEqual(len(etf_options(JP_REFS,JP)),21)
    def test_market_etf(self):
        for ticker,refs,sectors in [('SPY',US_REFS,US),('QQQ',US_REFS,US),('1306.T',JP_REFS,JP)]:
            row, extra=etf_selection(ticker,refs,sectors)
            self.assertEqual(row['sector'],ticker); self.assertEqual(extra,[])
    def test_invalid_stock(self):
        with self.assertRaises(ValueError): etf_selection('MSFT',US_REFS,US)
    def test_single_analysis_and_consult(self):
        row,_=etf_selection('XLK',US_REFS,US)
        d=bars(np.linspace(100,130,400)); data={'XLK':d,'SPY':d.copy()}
        table,weeks,boxes=evaluate(pd.DataFrame([row]),data,{},d.index[-1],d.index)
        self.assertEqual(table.ticker.tolist(),['XLK']); self.assertEqual(list(weeks),['XLK']); self.assertEqual(list(boxes),['XLK'])
        self.assertEqual(counts(table)[0].to_numpy().sum(),1)
        before=table.copy(deep=True); text=payload(table,data,'SPY',d.index,'header')
        self.assertIn('XLK',text); self.assertNotIn('MSFT',text); self.assertIn('独自の比較判定',text)
        pd.testing.assert_frame_equal(table,before)
    def test_missing_price_is_not_replaced(self):
        row,_=etf_selection('XLK',US_REFS,US)
        d=bars(np.linspace(100,130,400)); table,weeks,boxes=evaluate(pd.DataFrame([row]),{'SPY':d},{'XLK':'取得失敗'},d.index[-1],d.index)
        self.assertEqual(table.ticker.tolist(),['XLK']); self.assertEqual(table.iloc[0].reason,'取得失敗'); self.assertEqual(weeks,{}); self.assertEqual(boxes,{})
