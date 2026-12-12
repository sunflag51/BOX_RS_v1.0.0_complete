"""All selected sector members, no ranking/filter exclusions. Source dates explicit."""
from io import BytesIO
import re
import numpy as np
import pandas as pd
import requests
from engine import aligned_return
from market_box import history
from darvas_study import inspect, checked_history
from market_detail import weekly_regime, UNKNOWN
from darvas_final import nonstock

URL='https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{}.xlsx'


def parse_ssga(raw, sector):
    f=pd.read_excel(BytesIO(raw),header=None,dtype=object)
    header=None; stamp=None
    for i,r in f.head(20).iterrows():
        vals=[str(v).strip().lower() for v in r]
        if 'ticker' in vals and ('name' in vals or 'security name' in vals):
            header=i; break
        for v in r:
            m=re.search(r'(?:as of|date)\s*:?\s*(.+)',str(v),re.I)
            candidates=[m.group(1)] if m else ([v] if isinstance(v,(pd.Timestamp,)) else [])
            if str(v).strip().lower() in ('date','as of','as of date'):
                candidates+=r.iloc[1:].tolist()
            for a in candidates:
                try:
                    t=pd.Timestamp(a)
                    if 2000<=t.year<=2100: stamp=t.date().isoformat()
                except Exception: pass
    if header is None: raise ValueError('公式ファイルの銘柄見出しを確認できません')
    f.columns=[str(v).strip().lower() for v in f.iloc[header]]; f=f.iloc[header+1:]
    name='name' if 'name' in f else 'security name'
    weight=next((c for c in f.columns if c in ('weight','weight (%)','weight %','% weight')),None)
    out=[]; excluded=[]
    for _,r in f.iterrows():
        t=str(r['ticker']).strip().upper(); nm=str(r[name]).strip()
        if nonstock(nm) or t in ('NAN','NONE','','-') or not re.fullmatch(r'[A-Z][A-Z0-9.\-]{0,11}',t) or re.search(r'\b(cash|currency|future[s]?|swap|money market)\b',nm,re.I):
            if nm not in ('nan','None',''): excluded.append(nm)
            continue
        w=pd.to_numeric(str(r[weight]).replace('%','').replace(',',''),errors='coerce') if weight else np.nan
        out.append(dict(ticker=t.replace('.','-'),name=nm,sector=sector,weight=w,source_date=stamp or '不明'))
    if not out: raise ValueError('株式銘柄なし')
    a=pd.DataFrame(out)
    if a.ticker.duplicated().any(): raise ValueError('公式一覧に銘柄重複：要確認')
    # Percent vs fraction is not inferred. SSGA sheet Weight is typically percent;
    # retain weights only if aggregate is plausibly percent.
    if a.weight.isna().any() or (a.weight<0).any() or not 80<=a.weight.sum()<=105: a['weight']=np.nan
    return a,excluded


def official_us(sector):
    r=requests.get(URL.format(sector.lower()),timeout=25,headers={'User-Agent':'Mozilla/5.0'}); r.raise_for_status()
    return parse_ssga(r.content,sector)


def compare(members,data,fail,benchmark,expected,sessions,n=20,flat=False,days=40):
    rows=[]; histories={}
    for m in members.to_dict('records'):
        t=m['ticker']; sec=m['sector']; d=data.get(t)
        row=dict(m)
        if d is None or d.empty or d.index[-1]!=expected:
            rows.append(dict(row,status='比較不可',reason=fail.get(t,'未取得・日付不一致'))); continue
        row['close']=float(d.Close.iloc[-1]); row['date']=str(expected.date())
        try:
            dh=checked_history(d,sessions,expected); a=dh.iloc[-1].to_dict(); row.update(a)
            row['darvas_history_start']=str(dh.index[0].date())
            histories['darvas:'+t]=d.join(dh,how='inner')
        except Exception as e: row.update(darvas_status='比較不可',darvas_reason=str(e))
        try:
            w=weekly_regime(d,sessions)
            row.update(weinstein_resistance=w.Resistance12.iloc[-1] if len(w) else np.nan,weinstein_support=w.Support12.iloc[-1] if len(w) else np.nan,weinstein_week_rvol=w.WeeklyRVOL.iloc[-1] if len(w) else np.nan,weinstein_resistance_break=w.ResistanceBreak.iloc[-1] if len(w) else None,weinstein_stage=w.Stage.iloc[-1] if len(w) else UNKNOWN,weinstein_reason=w.StageReason.iloc[-1] if len(w) else '週足不足',legacy_stage=w.LegacyStage.iloc[-1] if len(w) else UNKNOWN,weinstein_gap=w.Gap.iloc[-1] if len(w) else np.nan,weinstein_ma_change=w.MAChange1.iloc[-1] if len(w) else np.nan)
        except Exception as e: row.update(weinstein_stage=UNKNOWN,weinstein_reason=str(e))
        from engine import indicators
        ind=indicators(d).iloc[-1]; row.update(cmf=ind.CMF,obv20=ind.OBV20,rvol=ind.RVOL,rs20_market=aligned_return(d,data.get(benchmark),20),rs20_sector=aligned_return(d,data.get(sec),20),return20_pct=100*(d.Close.iloc[-1]/d.Close.iloc[-21]-1) if len(d)>=21 else np.nan)
        try:
            h=history(d,n,days,sessions,flat); a=h.iloc[-1].to_dict(); histories[t]=h; row.update(a); row['close']=float(d.Close.iloc[-1])
            if pd.isna(a.get('valid')): row['reason']=a['status']; row['status']='比較不可'
            else:
                row['floor_gap_pct']=100*(a['close']/a['lower']-1)
                if len(h)>=2 and pd.notna(h.iloc[-2].get('valid')) and bool(h.iloc[-2]['valid']):
                    floor=h.iloc[-2].lower; row['prior_floor']=floor
                    row['prior_floor_state']='終値割れ' if a['close']<floor else '前日床に接触・終値回復' if a['low']<=floor else '前日床より上'
        except Exception as e: row.update(status='比較不可',reason=str(e))
        rows.append(row)
    return pd.DataFrame(rows),histories


def summary(table):
    rows=[]
    for sec,g in table.groupby('sector',sort=False):
        status=g.status; good=status.isin(['未成立','上限超え','下限割れ','成立・範囲内']); valid=status.isin(['上限超え','下限割れ','成立・範囲内'])
        row=dict(sector=sec,対象=len(g),計算可能=int(good.sum()),成立=int(valid.sum()),比較不可=int((~good).sum()))
        for k in ['上限超え','下限割れ','成立・範囲内','未成立']: row[k]=int((status==k).sum())
        for k in ['上昇型','水平型','下降型','収縮型','不安定型']: row[k]=int((good & g.get('kind',pd.Series('',index=g.index)).eq(k)).sum())
        for col,label in [('width_state_1d','前日'),('width_state_5d','5日前')]:
            v=g.get(col,pd.Series('比較不可',index=g.index)).where(good,'比較不可').fillna('比較不可')
            for k in ['拡大','縮小','ほぼ横ばい','比較不可']: row[label+k]=int(v.eq(k).sum())
        for col,label in [('return20_pct','20日株価'),('rs20_market','対市場RS20'),('rs20_sector','対業種RS20')]:
            v=pd.to_numeric(g.get(col,pd.Series(np.nan,index=g.index)),errors='coerce')
            row[label+'プラス']=int((v>0).sum()); row[label+'比較不可']=int(v.isna().sum())
        for col,label,states in [('prior_floor_state','前日固定床',['終値割れ','前日床に接触・終値回復','前日床より上']),('darvas_status','ダーバス参考',['終値上限超え','終値下限割れ','範囲内','新BOX確認（当日突破判定なし）'])]:
            v=g.get(col,pd.Series('',index=g.index));
            for state in states: row[label+state]=int(v.eq(state).sum())
        w=pd.to_numeric(g.get('weight',pd.Series(np.nan,index=g.index)),errors='coerce')
        row['対象保有比率%']=w.sum() if w.notna().all() else np.nan
        row['計算可能保有比率%']=w[good].sum() if w.notna().all() else np.nan
        row['下限割れ保有比率%']=w[status.eq('下限割れ')].sum() if w.notna().all() else np.nan
        rows.append(row)
    return pd.DataFrame(rows)
