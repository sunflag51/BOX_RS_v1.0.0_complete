import unittest
import numpy as np
import pandas as pd
from basic_display import box_view, display_group, week_items, weekly_change4, WARNING_LABEL
from darvas_final import classify, REJECT, UNKNOWN
from basic_core import evaluate, counts
from test_market_detail import bars

class DisplayTests(unittest.TestCase):
    def row(self, **kw):
        r=dict(name='SPY',ticker='SPY',close=705.28998,darvas_top=749.82001,darvas_bottom=686.75,darvas_stack='下方',darvas_status='範囲内',darvas_intraday='なし',darvas_confirmed='2026-11-25')
        r.update(kw)
        r['darvas_final_group'],r['darvas_final_reason']=classify(r)
        return r

    def test_spy_reported_case(self):
        r=self.row(); old=r.copy(); v=box_view(r)
        self.assertEqual(r['darvas_final_group'],REJECT)
        self.assertEqual(v['group'],WARNING_LABEL)
        self.assertIn('下降方向',v['direction']); self.assertEqual(v['position'],'固定BOX範囲内')
        self.assertEqual(v['floor'],'未発生（当日）'); self.assertEqual(v['ceiling'],'未発生（当日）')
        self.assertEqual(r,old)

    def test_intraday_floor(self):
        v=box_view(self.row(darvas_intraday='下限割れ',darvas_status='日中下限割れ'))
        self.assertEqual(v['floor'],'発生（日中のみ）'); self.assertEqual(v['position'],'固定BOX範囲内')

    def test_close_floor(self):
        v=box_view(self.row(close=680,darvas_intraday='下限割れ',darvas_status='終値下限割れ'))
        self.assertIn('終値も床より下',v['floor']); self.assertEqual(v['position'],'固定床より下')

    def test_intraday_ceiling(self):
        v=box_view(self.row(darvas_intraday='上限超え',darvas_status='日中上限超え・終値範囲内'))
        self.assertEqual(v['ceiling'],'発生（日中のみ）'); self.assertEqual(v['floor'],'未発生（当日）')

    def test_close_ceiling(self):
        v=box_view(self.row(close=760,darvas_intraday='上限超え',darvas_status='終値上限超え'))
        self.assertIn('終値も天井より上',v['ceiling']); self.assertEqual(v['position'],'固定天井より上')

    def test_reference_floor(self):
        v=box_view(self.row(darvas_top=None,darvas_bottom=None,darvas_status='突破後・参考床割れ'))
        self.assertIn('発生',v['reference']); self.assertIn('未確認',v['floor'])

    def test_confirmation_day(self):
        v=box_view(self.row(darvas_status='新BOX確認（当日突破判定なし）'))
        self.assertIn('対象外',v['floor']); self.assertIn('対象外',v['ceiling'])

    def test_both_ambiguous(self):
        v=box_view(self.row(darvas_status='上下突破・順序不明',darvas_intraday='上下両方（順序不明）'))
        self.assertIn('順序不明',v['floor']); self.assertIn('順序不明',v['ceiling'])

    def test_missing_and_formation(self):
        for row in ({},{'darvas_status':'形成待ち','darvas_top':np.nan,'darvas_bottom':np.nan}):
            v=box_view(row); self.assertIn('未確認',v['floor']); self.assertIn('未確認',v['position']); self.assertEqual(v['top'],'未確認')
        self.assertEqual(dict(week_items({}))['30週移動平均線'],'未確認')

    def test_week_reference(self):
        d=bars(np.linspace(100,150,400)); t,w,_=evaluate(pd.DataFrame([dict(ticker='A',name='A',sector='XLC')]),{'A':d},{},d.index[-1],d.index)
        before=t.copy(deep=True); old=w['A'].copy(deep=True); q=w['A']
        self.assertAlmostEqual(weekly_change4(q),100*(q.MA30.iloc[-1]/q.MA30.iloc[-5]-1)); self.assertIsNone(weekly_change4(q.iloc[:10]))
        self.assertIsNone(weekly_change4(q.drop(q.index[-3])))
        items=dict(week_items(t.iloc[0],q)); self.assertIn('%',items['30週線の1週間変化（基本判定）']); self.assertIn('%',items['30週線の4週間変化（参考・基本判定には不使用）'])
        a,b=counts(t); bcopy=b.copy(); b.rename(columns=display_group); pd.testing.assert_frame_equal(b,bcopy); pd.testing.assert_frame_equal(t,before); pd.testing.assert_frame_equal(q,old)

if __name__=='__main__': unittest.main()
