import unittest
import pandas as pd
from independent_check import compare_prices
class TestV213(unittest.TestCase):
    def test_scale(self):
        idx=pd.date_range('2026-10-05',periods=4)
        a=pd.DataFrame({'Close':[710,7.1,7.2,720]},index=idx)
        b=pd.DataFrame({'Date':idx,'Close':[710,710,720,720]})
        result=compare_prices(a,b)
        self.assertEqual(result['約100倍・1/100の疑い'].sum(),2)
        self.assertEqual(a.Close.iloc[1],7.1)
    def test_duplicate(self):
        a=pd.DataFrame({'Close':[1]},index=pd.date_range('2026-01-01',periods=1))
        with self.assertRaises(ValueError): compare_prices(a,pd.DataFrame({'Date':['2026-01-01']*2,'Close':[1,1]}))
