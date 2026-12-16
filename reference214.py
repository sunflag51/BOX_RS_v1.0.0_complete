"""Separate fallback reference; never modifies primary analysis."""
import pandas as pd
from independent_check import reference
from basic_core import evaluate

def needs_reference(japan, table, data):
    return japan and '1321.T' in set(table.ticker) and '1321.T' not in data

def fetch_reference(yf,start,end,expected,sessions):
    try:
        rd, log = reference(yf,start,end,expected,sessions)
        if rd is None: return None, log
        members=pd.DataFrame([dict(ticker='1330.T',name='日経225連動ETF（参考）',sector='1330.T',source_date='ETF指定',weight=None)])
        rt,_,_=evaluate(members,{'1330.T':rd},{},expected,sessions)
        return rt,log
    except Exception as e:
        return None,[dict(ticker='1330.T',方法='参考判定',結果='失敗',詳細=str(e))]

def reference_text(result):
    if result is None: return ''
    rt,log=result
    return '\n【別ETF参考・同一配信元】\n1321.Tの代替価格・独立照合ではない。基本件数に加算しない。\n'+pd.DataFrame(log).to_csv(index=False)+(rt.to_csv(index=False) if rt is not None else '参考判定取得不可\n')
