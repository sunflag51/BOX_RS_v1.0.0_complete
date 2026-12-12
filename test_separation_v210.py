import unittest
from unittest.mock import patch
import pandas as pd
import numpy as np
from basic_core import evaluate,counts
from consult_only import payload,research
from market_detail import basic_weekly_regime,S2,UNKNOWN
from test_market_detail import bars

class SeparationTests(unittest.TestCase):
    def setUp(self):
        self.d=bars(np.linspace(100,101,400)); self.members=pd.DataFrame([dict(ticker='A',name='A',sector='XLC'),dict(ticker='B',name='B',sector='XLC')]); self.data={'A':self.d,'SPY':self.d,'XLC':self.d}
    def run_basic(self): return evaluate(self.members,self.data,{'B':'missing'},self.d.index[-1],self.d.index)
    def test_no_custom_execution(self):
        with patch('market_detail.legacy_weekly_regime',side_effect=AssertionError('legacy called')),patch('darvas_study.indicators',side_effect=AssertionError('indicator called')),patch('market_box.history',side_effect=AssertionError('box called')):
            t,w,b=self.run_basic(); self.assertEqual(t.iloc[0].weinstein_stage,S2); self.assertIn('A',b); self.assertNotIn('LegacyStage',w['A']); self.assertNotIn('darvas_break_rvol',b['A']); self.assertEqual(t.iloc[1].weinstein_stage,UNKNOWN)
    def test_research_no_mutation(self):
        t,w,b=self.run_basic(); before=t.copy(deep=True); raw=self.d.copy(deep=True); text=payload(t,self.data,'SPY',self.d.index,'header'); self.assertIn('独自の比較判定・相談専用',text); self.assertIn('CMF20',text); pd.testing.assert_frame_equal(t,before); pd.testing.assert_frame_equal(self.d,raw); pd.testing.assert_frame_equal(t,self.run_basic()[0]); self.assertNotIn('CMF20',t.columns)
    def test_missing_not_dropped(self):
        t,_,_=self.run_basic(); a,b=counts(t); self.assertEqual(a.to_numpy().sum(),2); self.assertEqual(b.to_numpy().sum(),2)
    def test_research_failure_independent(self):
        t,_,_=self.run_basic(); with_error=None
        with patch('consult_only.history',side_effect=ValueError('custom failed')): with_error=research(t,self.data,'SPY',self.d.index)
        self.assertEqual(with_error.iloc[0].box_error,'custom failed'); pd.testing.assert_frame_equal(t,self.run_basic()[0])
    def test_stage_31_weeks(self):
        d=self.d.iloc[:155]; w=basic_weekly_regime(d,self.d.index); self.assertEqual(w.Stage.iloc[-1],S2); self.assertNotIn('Slope',w)
    def test_no_future_basic(self):
        w=basic_weekly_regime(self.d,self.d.index); p=basic_weekly_regime(self.d.iloc[:348],self.d.index); pd.testing.assert_series_equal(w.Stage.reindex(p.index),p.Stage)
