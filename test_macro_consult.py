import unittest
from datetime import date
from macro_consult import market_news_request
from copy_ui import copy_html


class MacroConsultTests(unittest.TestCase):
    def setUp(self):
        self.asof=date(2026,12,11)
        self.previous=date(2026,12,10)
        self.report='【週足条件】\n第3候補\n【業種の広がり】\n有効11\n【VIX】\n23.0'

    def build(self, region):
        return market_news_request(region,self.asof,self.previous,self.report)

    def test_us_research(self):
        s=self.build('米国株')
        for term in ('FOMC','雇用統計','BLS','PCE','FRB','米国東部時間','全11業種ETF','米国2年・10年'):
            self.assertIn(term,s)
        self.assertNotIn('日銀金融政策決定会合',s)

    def test_japan_research(self):
        s=self.build('日本株')
        for term in ('日銀金融政策決定会合','日本国債2年・10年','ドル円','毎月勤労統計','全17業種ETF','boj.or.jp'):
            self.assertIn(term,s)
        self.assertNotIn('全11業種ETF',s)

    def test_report_preserved_and_date(self):
        for region in ('米国株','日本株'):
            s=self.build(region)
            self.assertTrue(s.endswith(self.report)); self.assertIn(str(self.asof),s); self.assertIn(str(self.previous),s)
            self.assertIn('後者を当日の下落・上昇の原因としない',s)
            self.assertIn('回答時点から今後7日間',s)

    def test_unavailable_web_and_quality(self):
        s=self.build('米国株')
        for term in ('ウェブ検索が使えない場合','実績・市場予想・前回値','出典リンク','未確認','ニュースを理由にプログラムの確定ステージを勝手に変更しない'):
            self.assertIn(term,s)

    def test_missing_previous_and_invalid_region(self):
        self.assertIn('不明（取引所カレンダーで確認）',market_news_request('日本株',self.asof,None,self.report))
        with self.assertRaises(ValueError): market_news_request('その他',self.asof,None,self.report)

    def test_clipboard_html(self):
        s=self.build('日本株')
        h=copy_html(s,'24番｜総合相談')
        self.assertIn('24番｜総合相談',h)
        self.assertIn('日銀金融政策決定会合',h)
        self.assertIn('navigator.clipboard.writeText',h)
        self.assertIn('【週足条件】',h)

if __name__=='__main__': unittest.main()
