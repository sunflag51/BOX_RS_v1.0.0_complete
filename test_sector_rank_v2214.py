import numpy as np
import pandas as pd
from pandas.testing import assert_frame_equal
from sector_rank2214 import ranking, STRONG, RELATIVE, WEAK, MISSING
from darvas_final import WAIT, REJECT


def fixture():
    days=pd.bdate_range('2026-01-01',periods=25)
    def prices(end):
        c=np.linspace(100,end,len(days)); return pd.DataFrame({'Close':c,'Open':c-.2,'High':c+.1,'Low':c-1,'Volume':100},index=days)
    d={t:prices(v) for t,v in {'A':130,'B':110,'C':90,'D':125,'XLK':105,'SPY':106,'XLF':95,'E':98,'F':90}.items()}
    rows=[]
    for t,s in [('A','XLK'),('B','XLK'),('C','XLK'),('D','XLK'),('XLK','XLK'),('E','XLF'),('F','XLF')]:
        rows.append(dict(ticker=t,name=t,sector=s,source_date='2026-01-01',date=str(days[-1].date()),close=d[t].Close.iloc[-1],weinstein_stage='第2ステージ候補（上昇）',darvas_stack='上方',darvas_status='範囲内',darvas_final_group=WAIT))
    return pd.DataFrame(rows),d,days


def run(table,d,days): return ranking(table,d,'SPY',days[-1],days).set_index('ticker')


def test_rank_per_sector_and_no_mutation():
    t,d,days=fixture(); orig=t.copy(deep=True); a=run(t,d,days)
    assert a.loc['A','rank']==1 and a.loc['D','rank']==2 and a.loc['B','rank']==3 and a.loc['C','rank']==4
    assert a.loc['E','rank']==1 and a.loc['F','rank']==2
    assert a.loc['A','label']==STRONG and a.loc['C','label']==WEAK
    assert a.loc['E','label']==RELATIVE and a.loc['E','return20']<0
    assert pd.isna(a.loc['XLK','rank']) and a.loc['XLK','label']==MISSING
    assert_frame_equal(t,orig)


def test_missing_session_and_sector_and_market():
    t,d,days=fixture(); d['A']=d['A'].drop(days[-10]); del d['XLF']; del d['SPY']; a=run(t,d,days)
    assert pd.isna(a.loc['A','rank']) and a.loc['A','label']==MISSING
    assert pd.isna(a.loc['E','rank']) and a.loc['E','label']==MISSING
    assert a.loc['D','rank']==1 and a.loc['D','label']==RELATIVE


def test_one_or_tied_and_box_warning():
    t,d,days=fixture(); d['D']=d['A'].copy(); t.loc[t.ticker.eq('D'),'darvas_final_group']=REJECT
    a=run(t,d,days); assert a.loc['A','rank']==a.loc['D','rank']==1 and a.loc['D','label']==RELATIVE
    a=run(t[t.ticker.eq('A')],d,days); assert pd.isna(a.loc['A','rank'])


def test_stale_price():
    t,d,days=fixture(); d['A']=d['A'].iloc[:-1]; a=run(t,d,days)
    assert pd.isna(a.loc['A','rank']) and a.loc['A','label']==MISSING
