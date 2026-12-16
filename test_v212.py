import unittest
import pandas as pd
from price_data import validate, diagnose_actions
class TestV212(unittest.TestCase):
    def test_jump(self):
        idx=pd.bdate_range('2026-01-01',periods=70)
        d=pd.DataFrame(dict(Open=100.,High=101.,Low=99.,Close=100.,Volume=100),index=idx)
        d.loc[idx[-1],['Open','High','Low','Close']]=[50,51,49,50]
        with self.assertRaisesRegex(ValueError,'前日 100.0000 → 50.0000'):
            validate(d,'1321.T',idx[0],idx[-1]+pd.Timedelta(days=1),idx[-1],idx,True)
