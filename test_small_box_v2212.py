import unittest
import pandas as pd
from small_box2212 import small_box, small_box_text
from beginner_chart2210 import beginner_chart_html


def example():
    dates=pd.to_datetime(['2026-12-21','2026-12-22','2026-12-23','2026-12-24','2026-12-28','2026-12-29'])
    d=pd.DataFrame([(168.84,169.67,167.08,168.59),(164.99,165.02,163.16,164.74),(163.88,166.99,163.24,166.81),(167,168.28,166.79,167.56),(165.98,167.62,165.27,167.34),(166.91,167.71,165.86,166.30)],columns=['Open','High','Low','Close'],index=dates)
    d['Volume']=[9859500,11243500,6655700,3610100,6128200,6443200]
    d['darvas_phase']=['top','top','top','bottom','bottom','bottom']
    d['darvas_candidate_top']=169.67
    d['darvas_candidate_bottom']=[None,None,None,None,165.27,165.27]
    d['darvas_status']='突破後・新BOX待ち'
    return d

class SmallBoxTests(unittest.TestCase):
    def test_xlk(self):
        d=example(); before=d.copy(deep=True); b=small_box(d)
        self.assertEqual(b['start'],'2026-12-28'); self.assertEqual(b['bottom'],165.27)
        self.assertAlmostEqual(b['width'],2.66231,places=4)
        self.assertAlmostEqual(b['position'],23.40909,places=4)
        self.assertAlmostEqual(b['to_top'],2.02646,places=4)
        self.assertAlmostEqual(b['to_bottom'],.61936,places=4)
        self.assertIn('未確定',b['state']); self.assertIn('基本・独自判定に不使用',small_box_text(d))
        html=beginner_chart_html(d,'ドル'); self.assertIn('"candidate":',html); self.assertNotIn('__DATA__',html)
        pd.testing.assert_frame_equal(d,before)
    def test_top_only(self):
        b=small_box(example().iloc[:3]); self.assertEqual(b['top'],169.67); self.assertIsNone(b['bottom']); self.assertIsNone(b['width'])
    def test_floor_wait(self):
        b=small_box(example().iloc[:4]); self.assertIn('床候補待ち',b['state']); self.assertIsNone(b['position'])
    def test_fixed(self):
        d=example(); d.iloc[-1,d.columns.get_loc('darvas_phase')]='fixed'; b=small_box(d); self.assertIsNone(b['top']); self.assertIsNone(b['width'])
    def test_reset_and_invalid(self):
        d=example(); d.iloc[-1,d.columns.get_loc('darvas_candidate_bottom')]=164; self.assertEqual(small_box(d)['start'],'2026-12-29')
        d.iloc[-1,d.columns.get_loc('darvas_candidate_bottom')]=170; self.assertIsNone(small_box(d)['width'])
    def test_empty(self):
        self.assertEqual(small_box(None)['state'],'取得不足')
        self.assertEqual(small_box(pd.DataFrame())['state'],'取得不足')
    def test_outside_no_clamp(self):
        d=example(); d.iloc[-1,d.columns.get_loc('Close')]=164; self.assertLess(small_box(d)['position'],0)
