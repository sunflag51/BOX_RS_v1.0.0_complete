"""Only original-inspired shape evidence, no custom rankings/indicators."""
import pandas as pd
from market_detail import basic_weekly_regime, UNKNOWN
from darvas_study import checked_history
from darvas_final import classify, nonstock, GROUPS

BASE_COLS=['ticker','name','sector','source_date','weight','date','close','weinstein_stage','weinstein_reason','week_date','week_close','ma30','ma_change1','darvas_status','darvas_top','darvas_bottom','darvas_confirmed','darvas_stack','darvas_intraday','darvas_close_break','darvas_higher_confirmed','darvas_candidate_top','darvas_candidate_bottom','darvas_reference_top','darvas_protective_floor','darvas_last_break','darvas_final_group','darvas_final_reason','reason']

def evaluate(members,data,fail,expected,sessions):
    rows=[]; weeks={}; boxes={}
    for m in members.to_dict('records'):
        t=m['ticker']; d=data.get(t); r=dict(m,weinstein_stage=UNKNOWN,darvas_status='比較不可')
        if nonstock(m.get('name','')):
            r['reason']='非株式候補'; r['weinstein_reason']='対象外'
        elif d is None or d.empty or d.index[-1]!=expected:
            r['reason']=fail.get(t,'基準日価格なし'); r['weinstein_reason']=r['reason']
        else:
            r.update(close=float(d.Close.iloc[-1]),date=str(expected.date()))
            try:
                w=basic_weekly_regime(d,sessions); weeks[t]=w.drop(columns=['Slope','Resistance12','Support12','WeeklyRVOL','ResistanceBreak','SupportBreak'],errors='ignore')
                if len(w):
                    a=w.iloc[-1]; r.update(weinstein_stage=a.Stage,weinstein_reason=a.StageReason,week_date=a.Actual,week_close=a.Close,ma30=a.MA30,ma_change1=a.MAChange1)
            except Exception as e: r['weinstein_reason']=str(e)
            try:
                h=checked_history(d,sessions,expected,include_research=False).drop(columns=['darvas_new_high252','darvas_break_rvol'])
                boxes[t]=d.join(h,how='inner'); r.update(h.iloc[-1].to_dict())
            except Exception as e: r['darvas_reason']=str(e)
        r['darvas_final_group'],r['darvas_final_reason']=classify(r)
        rows.append(r)
    return pd.DataFrame(rows).reindex(columns=BASE_COLS),weeks,boxes

def counts(table):
    a=table.groupby(['sector','weinstein_stage'],dropna=False).size().unstack(fill_value=0)
    b=table.groupby(['sector','darvas_final_group'],dropna=False).size().unstack(fill_value=0).reindex(columns=GROUPS,fill_value=0)
    return a,b
