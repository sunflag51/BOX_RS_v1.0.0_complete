"""Supplementary research indicators; never changes legacy stage or BOX signals."""
import numpy as np
import pandas as pd
from market_detail import weekly_regime, S2, S3, S4, UNKNOWN
from engine import indicators


def direction(d, w, sector_table, vol=None):
    c=d.Close; i=indicators(d); a=w.iloc[-1] if len(w) else None
    if a is None or not a.Quality or len(c)<55:
        return '判定保留',pd.DataFrame(columns=['確認項目','実測値','回復条件','下降条件','状態'])
    rows=[]
    def check(name,x,up,down,desc1,desc2):
        state='不明' if not np.isfinite(x) else '回復' if up(x) else '下降警戒' if down(x) else '中立'
        rows.append([name,x,desc1,desc2,state])
    check('5営業日騰落率%',100*(c.iloc[-1]/c.iloc[-6]-1),lambda x:x>1,lambda x:x<-1,'> +1','< −1')
    check('直近5日安値 / 前5日安値の変化%',100*(d.Low.iloc[-5:].min()/d.Low.iloc[-10:-5].min()-1),lambda x:x>0,lambda x:x<0,'> 0','< 0')
    check('50日線乖離%',100*(c.iloc[-1]/c.rolling(50).mean().iloc[-1]-1),lambda x:x>0,lambda x:x<0,'> 0','< 0')
    check('CMF20の5日変化',i.CMF.iloc[-1]-i.CMF.iloc[-6],lambda x:x>=.03,lambda x:x<=-.03,'≥ +0.03','≤ −0.03')
    check('OBV20正規化%',i.OBV20.iloc[-1],lambda x:x>0,lambda x:x<0,'> 0','< 0')
    b=pd.to_numeric(sector_table.get('5日%',pd.Series(dtype=float)),errors='coerce'); p=100*(b>0).mean() if len(b) and b.notna().all() else np.nan
    check('5日上昇業種割合%',p,lambda x:x>=60,lambda x:x<=30,'≥ 60','≤ 30')
    check('30週線4週変化%',a.Slope,lambda x:x>=.5,lambda x:x<=-.5,'≥ +0.5','≤ −0.5')
    if vol is not None and len(vol)>=6 and vol.index[-6:].equals(c.index[-6:]):
        check('VIXの5営業日変化pt',vol.iloc[-1]-vol.iloc[-6],lambda x:x<=-2,lambda x:x>=2,'≤ −2','≥ +2')
    t=pd.DataFrame(rows,columns=['確認項目','実測値','回復条件','下降条件','状態'])
    known=t.状態.ne('不明').sum(); u=t.状態.eq('回復').sum(); v=t.状態.eq('下降警戒').sum()
    if a.Stage not in (S3,UNKNOWN): label='第3以外（補助指標のみ表示）'
    elif known<6: label='判定保留（補助データ不足）'
    elif u>=5 and v<=1 and a.Gap>=1 and a.Slope>0: label='第2移行候補（補助判定）'
    elif u>=4 and v<=2: label='回復初期（補助判定）'
    elif v>=4 and u<=2: label='悪化中・第4方向を警戒（補助判定）'
    elif u>=2 and v<=3: label='底打ち兆候・要確認（補助判定）'
    else: label='方向不明・強弱混在'
    return label,t


def stage_history(data,names,benchmark,sessions):
    """Align only exact completed market weeks; no filling missing weeks."""
    mw=weekly_regime(data[benchmark],sessions); idx=pd.DatetimeIndex(mw.Actual)
    cols={}; details=[]
    for code,name in names.items():
        d=data.get(code)
        if d is None or d.empty: z=pd.Series(UNKNOWN,index=idx)
        else:
            w=weekly_regime(d,sessions).set_index('Actual'); z=w.Stage.reindex(idx).fillna(UNKNOWN)
            q=w[['Gap','Slope','MAChange1','Resistance12','Support12','WeeklyRVOL','LegacyStage','StageReason']].reindex(idx); q['コード']=code; q['名称']=name; q['ステージ']=z; details.append(q.rename_axis('確定週').reset_index())
        cols[code]=z
    table=pd.DataFrame(cols,index=idx); table.index.name='確定週'
    detail=pd.concat(details,ignore_index=True) if details else pd.DataFrame(columns=['確定週','Gap','Slope','コード','名称','ステージ'])
    return table,detail


def counts(table):
    valid=table.ne(UNKNOWN)&table.notna(); active=table.eq(S2); prev=table.shift(); comparable=valid&prev.notna()&prev.ne(UNKNOWN)
    return pd.DataFrame({'第2銘柄数':active.sum(axis=1),'有効銘柄数':valid.sum(axis=1),'全対象数':len(table.columns),'新規第2移行数':(active&comparable&prev.ne(S2)).sum(axis=1),'前週比較可能数':comparable.sum(axis=1)})


def lead_table(table,benchmark,names):
    if table.empty: return pd.DataFrame()
    end=table.index[-1]; m=table[benchmark]; rows=[]
    for t,n in names.items():
        z=table[t]; start=None
        if z.iloc[-1]==S2:
            j=len(z)-1
            while j>0 and z.iloc[j-1]==S2: j-=1
            if j>0 and z.iloc[j-1]!=UNKNOWN: start=z.index[j]
        lead='市場より先行中' if start is not None and m.iloc[-1] in [S3,S4] else '—'
        rows.append({'コード':t,'名称':n,'現在':z.iloc[-1],'連続第2開始日（確認済）':start,'市場との比較':lead,'継続日数（暦日）':(end-start).days if start is not None else np.nan})
    r=pd.DataFrame(rows); return r.sort_values(['市場との比較','継続日数（暦日）'],ascending=[False,False]) if len(r) else r
