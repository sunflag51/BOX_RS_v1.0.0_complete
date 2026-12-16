import unittest
from unittest.mock import patch
import pandas as pd
from reference214 import needs_reference,fetch_reference,reference_text
class TestV214(unittest.TestCase):
    def test_trigger(self):
        t=pd.DataFrame({'ticker':['1321.T']})
        self.assertTrue(needs_reference(True,t,{}))
        self.assertFalse(needs_reference(True,t,{'1321.T':object()}))
        self.assertFalse(needs_reference(False,t,{}))
        self.assertFalse(needs_reference(True,pd.DataFrame({'ticker':['1306.T']}),{}))
    def test_failure(self):
        with patch('reference214.reference',side_effect=ValueError('test')):
            r=fetch_reference(None,None,None,None,None)
        self.assertIsNone(r[0]); self.assertIn('参考判定取得不可',reference_text(r))
    def test_success(self):
        rt=pd.DataFrame({'ticker':['1330.T']})
        with patch('reference214.reference',return_value=(object(),[])),patch('reference214.evaluate',return_value=(rt,{},{})):
            r=fetch_reference(None,None,None,None,None)
        self.assertIn('1330.T',reference_text(r)); self.assertIn('基本件数に加算しない',reference_text(r))
