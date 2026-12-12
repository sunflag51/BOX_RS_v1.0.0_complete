import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from test_market_detail import bars
from market_detail import weekly_regime, legacy_weekly_regime, S1,S2,S3,S4,UNKNOWN
from darvas_study import walk, inspect
from darvas_final import classify,select,extra,BREAK,HIGHER,WAIT,REJECT,UNKNOWN as DUNKNOWN
from sector_members import compare
from sector_ui import darvas_figure

class BasicTests(unittest.TestCase):
    def test_weak_positive_slope_not_delayed(self):
        d=bars(np.linspace(100,101,400)); w=weekly_regime(d,d.index)
        self.assertEqual(w.Stage.iloc[-1],S2); self.assertLess(w.Slope.iloc[-1],1); self.assertNotEqual(w.LegacyStage.iloc[-1],S2)
    def test_recovery_is_not_automatically_stage3(self):
        d=bars(np.r_[np.linspace(100,200,300),np.linspace(200,180,45)]); w=weekly_regime(d,d.index); self.assertEqual(w.Stage.iloc[-1],UNKNOWN)
    def test_four_shapes_long_flat(self):
        d=bars(np.r_[np.linspace(100,200,300),np.repeat(200.,180),np.linspace(199,90,160),np.repeat(90.,180)])
        self.assertTrue({S1,S2,S3,S4}.issubset(set(weekly_regime(d,d.index).Stage)))
    def test_stage_independent_of_volume(self):
        d=bars(np.linspace(100,101,400)); x=d.copy(); x.Volume=np.arange(len(x))*10
        pd.testing.assert_series_equal(weekly_regime(d,d.index).Stage,weekly_regime(x,x.index).Stage)
    def test_missing_week(self):
        d=bars(np.linspace(100,101,400)); self.assertEqual(weekly_regime(d.drop(d.index[-10]),d.index).Stage.iloc[-1],UNKNOWN)
    def test_no_future_darvas(self):
        d=self.example(); full=walk(d)
        for n in range(1,len(d)+1): pd.testing.assert_frame_equal(full.iloc[:n].astype(object).fillna('欠損'),walk(d.iloc[:n]).astype(object).fillna('欠損'),check_dtype=False)
    def example(self):
        hi=[110,109,108,107,106,107,108,109,109,112,115,114,113,112,111,112,113,114,114,116]
        lo=[100,99,99,99,95,96,97,98,99,100,106,105,104,103,101,102,103,104,105,108]
        d=pd.DataFrame({'High':hi,'Low':lo},index=pd.bdate_range('2025-01-01',periods=len(hi))); d['Close']=(d.High+d.Low)/2; d['Open']=d.Close; d['Volume']=1000; return d
    def test_intraday_break_and_higher(self):
        d=self.example(); h=walk(d); self.assertEqual(h.iloc[7].darvas_status,'新BOX確認（当日突破判定なし）'); self.assertEqual(h.iloc[9].darvas_status,'日中上限超え・終値範囲内'); self.assertEqual(h.iloc[10].darvas_status,'突破後・新BOX待ち'); self.assertEqual(h.iloc[17].darvas_stack,'上方'); self.assertEqual(h.iloc[17].darvas_protective_floor,101); self.assertTrue(h.iloc[17].darvas_higher_confirmed)
    def test_dual_break(self):
        d=self.example().iloc[:9].copy(); d.iloc[-1,d.columns.get_loc('High')]=112; d.iloc[-1,d.columns.get_loc('Low')]=94; a=walk(d).iloc[-1]; self.assertEqual(a.darvas_intraday,'上下両方（順序不明）'); self.assertTrue(pd.isna(a.darvas_protective_floor))
    def test_intraday_break_not_volume_gate(self):
        a=dict(darvas_status='日中上限超え・終値範囲内',darvas_intraday='上限超え',darvas_top=110,darvas_bottom=95,close=105,darvas_stack='比較不可',rvol=.5)
        self.assertEqual(classify(a)[0],BREAK); self.assertEqual(extra(a),'未成立'); a['rvol']=np.nan; self.assertEqual(classify(a)[0],BREAK)
    def test_higher_requires_reference(self):
        a=dict(darvas_status='範囲内',darvas_intraday='なし',darvas_top=110,darvas_bottom=95,close=105,darvas_stack='上方'); self.assertEqual(classify(a)[0],WAIT); a['darvas_protective_floor']=95; self.assertEqual(classify(a)[0],WAIT); a['darvas_higher_confirmed']=True; self.assertEqual(classify(a)[0],HIGHER)
    def test_independent_custom_exception(self):
        d=bars(np.linspace(100,120,300)); a=pd.DataFrame([dict(ticker='A',name='A',sector='XLC')]);
        with patch('sector_members.history',side_effect=ValueError('test')):
            r,h=compare(a,{'A':d,'XLC':d,'SPY':d},{},'SPY',d.index[-1],d.index)
        self.assertEqual(r.iloc[0].status,'比較不可'); self.assertNotEqual(r.iloc[0].darvas_status,'比較不可'); self.assertEqual(r.iloc[0].weinstein_stage,S2)
    def test_chart(self):
        d=self.example(); fig=darvas_figure(d.join(walk(d))); self.assertGreaterEqual(len(fig.layout.shapes),2)
