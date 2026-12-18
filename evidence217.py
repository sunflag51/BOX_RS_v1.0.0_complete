"""Consultation evidence only; no changes to basic classifications."""
import pandas as pd
from market_detail import basic_weekly_regime
from engine import aligned_return

def evidence(part,data,weeks,boxes,benchmark):
    rows=[]
    for r in part.to_dict('records'):
        t=r['ticker']; d=data.get(t); w=weeks.get(t); h=boxes.get(t)
        z={'ticker':t,'名称':r['name'],'業種':r['sector'],'基本ステージ':r['weinstein_stage']}
        if d is None or d.empty:
            z['状態']='価格未取得・判定不可'; rows.append(z); continue
        z['株価日']=str(d.index[-1].date()); z['状態']='価格あり（独立照合なし）'
        if w is not None and len(w) and bool(w.Quality.iloc[-1]):
            q=w.iloc[-1]; z.update({'確定週':str(q.Actual),'週終値':q.Close,'30週線':q.MA30,'30週線乖離%':q.Gap})
            for n in (1,4,8):
                if len(w)>n and pd.notna(w.MA30.iloc[-1-n]) and w.MA30.iloc[-1-n]>0: z[f'30週線{n}週変化%']=100*(q.MA30/w.MA30.iloc[-1-n]-1)
            if len(w)>=13:
                top=w.High.iloc[-13:-1].max(); floor=w.Low.iloc[-13:-1].min(); z.update({'直前12週高値':top,'直前12週安値':floor,'週終値で高値突破':bool(q.Close>top),'週終値で安値割れ':bool(q.Close<floor)})
            if len(w)>=5:
                avg=w.Volume.iloc[-5:-1].mean(); z['週出来高比（直前4週）']=q.Volume/avg if avg>0 else None
        if len(d)>=253:
            top=d.High.iloc[-253:-1].max(); z['直前252日高値']=top; z['終値の高値乖離%']=100*(d.Close.iloc[-1]/top-1) if top>0 else None
        if h is not None and len(h):
            q=h.iloc[-1]; z['当日BOX状態']=q.get('darvas_status'); z['当日BOX日中突破']=q.get('darvas_intraday')
            if len(d)>=21 and q.get('darvas_intraday')=='上限超え':
                avg=d.Volume.iloc[-21:-1].mean(); z['突破日出来高比（直前20日）']=d.Volume.iloc[-1]/avg if avg>0 else None
        for n in (20,63):
            for label,ref in [('市場',benchmark),('業種',r['sector'])]:
                if ref!=t and ref in data: z[f'対{label}RS{n}日%']=aligned_return(d,data[ref],n)
        rows.append(z)
    return pd.DataFrame(rows)
