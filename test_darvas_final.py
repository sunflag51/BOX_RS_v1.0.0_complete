import unittest
import pandas as pd
from legacy_darvas_final import *

class FinalTests(unittest.TestCase):
    def base(self,**kw):
        return dict(dict(ticker='A',name='A',sector='XLC',darvas_status='範囲内',darvas_intraday='なし',darvas_top=110,darvas_bottom=95,close=105,darvas_stack='混在・横ばい',rvol=1.5,status='上限超え',kind='上昇型'),**kw)
    def test_break(self):
        self.assertEqual(classify(self.base(darvas_status='終値上限超え',darvas_intraday='上限超え',close=111))[0],BREAK)
    def test_volume(self):
        r=self.base(darvas_status='終値上限超え',darvas_intraday='上限超え',close=111,rvol=1.49)
        self.assertEqual(classify(r)[0],WAIT); self.assertEqual(classify(r,1.4)[0],BREAK)
        r['rvol']=float('nan'); self.assertEqual(classify(r)[0],UNKNOWN)
    def test_rolling_not_gate(self):
        self.assertEqual(classify(self.base(darvas_status='形成待ち'))[0],WAIT)
        self.assertEqual(classify(self.base(darvas_stack='上方',status='未成立',kind='下降型'))[0],HIGHER)
    def test_higher(self):
        self.assertEqual(classify(self.base(darvas_stack='上方',darvas_status='新BOX確認（当日突破判定なし）'))[0],HIGHER)
        self.assertEqual(classify(self.base(darvas_stack='下方'))[0],REJECT)
    def test_floor(self):
        self.assertEqual(classify(self.base(darvas_intraday='下限割れ'))[0],REJECT)
        self.assertEqual(classify(self.base(darvas_intraday='上下両方（順序不明）'))[0],UNKNOWN)
    def test_intraday_fail(self):
        self.assertEqual(classify(self.base(darvas_intraday='上限超え'))[0],REJECT)
    def test_unknown(self):
        self.assertEqual(classify(self.base(darvas_top=None))[0],UNKNOWN)
        self.assertEqual(classify(self.base(darvas_status='終値上限超え'))[0],UNKNOWN)
        self.assertEqual(classify(self.base(darvas_status='比較不可'))[0],UNKNOWN)
    def test_nonstock(self):
        self.assertEqual(classify(self.base(name='S+P EMINI COM SER DEC26'))[0],EXCLUDED)
    def test_no_mutation_counts(self):
        t=pd.DataFrame([self.base(),self.base(ticker='B',sector='XLP',darvas_stack='上方'),self.base(ticker='C',darvas_status='比較不可')]); before=t.copy(deep=True)
        out=select(t); pd.testing.assert_frame_equal(t,before); a=summarize(out)
        self.assertEqual(len(out),3); self.assertEqual(a['元の対象件数'].sum(),3); self.assertEqual(a[GROUPS].sum().sum(),3)
    def test_current_xlc_no_candidates(self):
        t=pd.DataFrame([self.base(darvas_status='形成待ち'),self.base(darvas_stack='下方'),self.base(darvas_stack='混在・横ばい'),self.base(name='S+P EMINI COM SER DEC26')]); o=select(t)
        self.assertFalse(o.darvas_final_group.isin([BREAK,HIGHER]).any())
if __name__=='__main__': unittest.main()
