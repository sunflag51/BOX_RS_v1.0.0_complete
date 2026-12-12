"""Market regime diagnostics, separate from legacy BOX signals. No order execution."""
import numpy as np
import pandas as pd
from engine import weekly, box, indicators

UNKNOWN='判定保留'
S1='第1ステージ候補（底固め）'
S2='第2ステージ候補（上昇）'
S3='第3ステージ候補（上昇後の失速）'
S4='第4ステージ候補（下降）'
US_REFS={'SPY':'S&P500','QQQ':'NASDAQ100','DIA':'NYダウ','IWM':'ラッセル2000','RSP':'S&P500均等加重'}
JP_REFS={'1306.T':'TOPIX','1321.T':'日経225','1591.T':'JPX日経400','2516.T':'東証グロース250'}


def latest_closed(schedule, now, delay=30):
    """Schedule index is exchange session label, market_close is UTC."""
    now=pd.Timestamp(now)
    if now.tzinfo is None: raise ValueError('timezone required')
    closed=schedule.loc[pd.to_datetime(schedule.market_close,utc=True)+pd.Timedelta(minutes=delay)<=now]
    if closed.empty: raise ValueError('確定取引日なし')
    return pd.Timestamp(closed.index[-1]).date()


def legacy_weekly_regime(d, sessions):
    """1% thresholds are research conventions, not a canonical Weinstein formula."""
    w=weekly(d,sessions).copy()
    w['MA30']=w.Close.rolling(30).mean(); w['Slope']=100*(w.MA30/w.MA30.shift(4)-1)
    w['Gap']=100*(w.Close/w.MA30-1)
    last_actual=d.groupby(d.index.to_period('W-FRI')).apply(lambda x:x.index[-1])
    phase=None; labels=[]; priors=[]; actual=[]; complete=[]
    for i,(stamp,r) in enumerate(w.iterrows()):
        a=last_actual.loc[stamp.to_period('W-FRI')]; actual.append(a)
        enough=i>=33 and np.isfinite(r.Slope) and np.isfinite(r.Gap)
        if enough and sessions is not None:
            first=w.index[i-33]-pd.Timedelta(days=4)
            need=sessions[(sessions>=first)&(sessions<=a)]
            enough=not len(need.difference(d.index)) and len(need)>0
        priors.append(phase or '未確認'); complete.append(bool(enough))
        if not enough: label=UNKNOWN; phase=None
        elif r.Slope>=1 and r.Gap>=1: label=S2; phase=S2
        elif r.Slope<=-1 and r.Gap<=-1: label=S4; phase=S4
        elif phase==S2: label=S3
        elif phase==S4: label=S1
        else: label=UNKNOWN
        labels.append(label)
    w['Stage']=labels; w['Prior']=priors; w['Actual']=actual; w['Quality']=complete
    return w


def basic_weekly_regime(d, sessions):
    """Weinstein-inspired structural candidates, not an exact reproduction.
    No mandatory 1% thresholds. 1-week MA direction, 4-week context (not a gate),
    recent crossing of MA and prior trend. Resistance and volume are evidence,
    not an invented mandatory numerical gate. No future weeks used.
    """
    w=weekly(d,sessions).copy()
    w['MA30']=w.Close.rolling(30).mean()
    w['Gap']=100*(w.Close/w.MA30-1)
    w['MAChange1']=100*(w.MA30/w.MA30.shift()-1)
    last_actual=d.groupby(d.index.to_period('W-FRI')).apply(lambda x:x.index[-1])
    w['Actual']=[last_actual.loc[t.to_period('W-FRI')] for t in w.index]
    quality=[]
    for i,(t,r) in enumerate(w.iterrows()):
        ok=i>=30 and np.isfinite(r.MAChange1) and np.isfinite(r.Gap)
        if ok and sessions is not None:
            need=sessions[(sessions>=w.index[i-30]-pd.Timedelta(days=4))&(sessions<=r.Actual)]
            ok=len(need)>0 and not len(need.difference(d.index))
        quality.append(bool(ok))
    w['Quality']=quality
    labels=[]; priors=[]; reasons=[]; phase=None
    for i,(_,r) in enumerate(w.iterrows()):
        priors.append(phase or '未確認')
        if not r.Quality or not np.isfinite(r.MAChange1):
            lab=UNKNOWN; why='確定週または連続履歴不足'; phase=None
        else:
            g=float(r.Gap); a=float(r.MAChange1)
            z=w.Gap.iloc[max(0,i-5):i+1]; crossed=bool(z.min()<=0<=z.max())
            # Exact flat comparison uses only numerical rounding noise, not a market filter.
            flat=abs(a)<1e-9
            if g>0 and a>0:
                lab=S2; why='週終値が30週線より上、30週線上向き'; phase=S2
            elif g<0 and a<0:
                lab=S4; why='週終値が30週線より下、30週線下向き'; phase=S4
            elif phase==S4 and (flat or (a>=0 and crossed)):
                lab=S1; why='下降後、30週線の水平化・持ち直し候補'
            elif phase==S2 and (flat or (a<=0 and crossed)):
                lab=S3; why='上昇後、30週線の水平化・失速候補'
            else:
                lab=UNKNOWN; why='価格と30週線の方向が混在：移行期・チャート確認'
        labels.append(lab); reasons.append(why)
    w['Stage']=labels; w['Prior']=priors; w['StageReason']=reasons
    return w


def weekly_regime(d,sessions):
    """Compatibility API for the archived v2.0.0 research UI."""
    w=basic_weekly_regime(d,sessions)
    old=legacy_weekly_regime(d,sessions)
    w['LegacyStage']=old.Stage.reindex(w.index)
    w['Slope']=old.Slope.reindex(w.index)
    w['Resistance12']=w.High.shift().rolling(12).max()
    w['Support12']=w.Low.shift().rolling(12).min()
    w['WeeklyRVOL']=w.Volume/w.Volume.shift().rolling(4).mean().replace(0,np.nan)
    w['ResistanceBreak']=w.Close.gt(w.Resistance12).where(w.Resistance12.notna())
    w['SupportBreak']=w.Close.lt(w.Support12).where(w.Support12.notna())
    return w


def daily_regime(d,w):
    if w.empty: return pd.Series(UNKNOWN,index=d.index)
    return w.set_index('Actual').Stage.reindex(d.index,method='ffill').fillna(UNKNOWN)


def ret(c,n):
    return float(100*(c.iloc[-1]/c.iloc[-1-n]-1)) if len(c)>n else np.nan


def stats(d):
    c=d.Close; ma50=c.rolling(50).mean().iloc[-1]; ma200=c.rolling(200).mean().iloc[-1]
    ind=indicators(d); prev=c.shift().rolling(20).max().iloc[-1]
    return {'終値':float(c.iloc[-1]),'1日%':ret(c,1),'5日%':ret(c,5),'20日%':ret(c,20),'63日%':ret(c,63),'50日線':ma50,'200日線':ma200,'50日線乖離%':100*(c.iloc[-1]/ma50-1),'200日線乖離%':100*(c.iloc[-1]/ma200-1),'252日高値乖離%':100*(c.iloc[-1]/c.tail(252).max()-1) if len(c)>=252 else np.nan,'直前20日終値高値':prev,'CMF20':ind.CMF.iloc[-1],'OBV20正規化%':ind.OBV20.iloc[-1],'RVOL20':ind.RVOL.iloc[-1]}


def universe(data, names, benchmark):
    rows=[]; m=data[benchmark].Close; end=m.index[-1]
    for t,name in names.items():
        d=data.get(t)
        if d is None or d.empty or d.index[-1]!=end:
            rows.append({'コード':t,'名称':name,'状態':'未取得・比較不可'}); continue
        s=stats(d); z=d.Close.reindex(m.index[-21:]); rs=np.nan
        if len(z)==21 and z.notna().all(): rs=100*((z.iloc[-1]/z.iloc[0])/(m.iloc[-1]/m.iloc[-21])-1)
        rows.append({'コード':t,'名称':name,'状態':'取得済','日付':str(end.date()),**s,'対市場RS20%':rs})
    return pd.DataFrame(rows)


def breadth(table):
    out=[]
    for col,name in [('1日%','当日上昇'),('5日%','5日上昇'),('20日%','20日上昇'),('50日線乖離%','50日線より上'),('200日線乖離%','200日線より上'),('対市場RS20%','市場より強い')]:
        v=pd.to_numeric(table.get(col,pd.Series(dtype=float)),errors='coerce').dropna()
        out.append({'確認項目':name,'成立':int((v>0).sum()),'同値':int((v==0).sum()),'不成立':int((v<0).sum()),'有効':len(v),'全対象':len(table),'成立率%':100*(v>0).mean() if len(v) else np.nan})
    return pd.DataFrame(out)


def risk_status(m, w, sector_table):
    s=stats(m); label=w.Stage.iloc[-1] if len(w) else UNKNOWN
    b=breadth(sector_table); row=b.iloc[0]; full=row['有効']==row['全対象'] and row['全対象']>0
    if s['1日%']<=-2.5: return '急落警戒（当日-2.5%以下）'
    if label==S4: return '下降局面・警戒'
    if label==S3: return '上昇後の失速・警戒'
    if label==UNKNOWN or not full: return '判断保留（ステージまたは業種データ不足）'
    if s['50日線乖離%']<0 or row['成立率%']<40: return '短期悪化・警戒'
    if label==S2 and s['50日線乖離%']>0 and row['成立率%']>=60: return '上昇条件・広がりを確認（安全保証なし）'
    return '底固め・移行／追加確認'


def box_events(data, names, benchmark, sessions, lookback=252, horizon=10):
    """Legacy horizontal 20-day BOX, event date at close; no future used in fitting.
    Outcome: horizon-th session close above fixed upper; no orders or win-rate claim.
    Consecutive/overlapping events suppressed within horizon per symbol.
    """
    m=data[benchmark]; w=weekly_regime(m,sessions); stages=daily_regime(m,w)
    cols=['コード','名称','日付','市場ステージ','固定上限','突破終値','評価日','評価終値','上限維持','突破後騰落%','評価状態']
    events=[]; exposure={}
    for t,name in names.items():
        d=data.get(t)
        if d is None: continue
        c=d.Close; start=max(20,len(d)-lookback); last=-horizon-1
        for i in range(start,len(d)):
            part=d.iloc[i-20:i+1]; day=c.index[i]
            if day not in stages.index: continue
            need=sessions[(sessions>=part.index[0])&(sessions<=day)] if sessions is not None else part.index
            if len(need.difference(part.index)): continue
            label=stages.loc[day]; exposure[label]=exposure.get(label,0)+1
            if i-last<=horizon: continue
            b=box(part,20,True)
            if not b or not b['valid'] or c.iloc[i]<=b['upper'] or c.iloc[i-1]>b['upper']: continue
            last=i; j=i+horizon; valid=j<len(d)
            if valid and sessions is not None:
                required=sessions[(sessions>day)&(sessions<=c.index[j])]
                valid=len(required)==horizon and not len(required.difference(c.index[i+1:j+1]))
            p=float(c.iloc[i]); end=float(c.iloc[j]) if valid else np.nan
            events.append([t,name,day,stages.loc[day],b['upper'],p,c.index[j] if valid else pd.NaT,end,bool(end>b['upper']) if valid else None,100*(end/p-1) if valid else np.nan,'評価済' if valid else '未評価（期間未到来・欠損）'])
    result=pd.DataFrame(events,columns=cols); result.attrs["exposure"]=exposure
    return result


def event_summary(e):
    rows=[]
    for label in [S1,S2,S3,S4,UNKNOWN]:
        x=e[e['市場ステージ']==label]; y=x[x['評価状態']=='評価済']; n=len(y); k=int(y['上限維持'].eq(True).sum());
        den=e.attrs.get('exposure',{}).get(label,0)
        rows.append({'市場ステージ':label,'観測ETF日数':den,'100ETF日あたり突破件数':100*len(x)/den if den else np.nan,'突破件数':len(x),'評価済':n,'未評価':len(x)-n,'上限維持件数':k,'上限維持率%':100*k/n if n else np.nan,'平均突破後騰落%':y['突破後騰落%'].mean() if n else np.nan,'標本注意':'少数（20件未満）' if n<20 else '相関あり・参考'})
    return pd.DataFrame(rows)


def get_vix(yf,start,end,expected):
    """Index close only: VIX is not an ETF and has no usable volume."""
    try:
        d=yf.Ticker('^VIX').history(start=str(start),end=str(end),interval='1d',auto_adjust=False,timeout=15,raise_errors=True)
        c=pd.to_numeric(d['Close'],errors='coerce'); c.index=pd.to_datetime(c.index).tz_localize(None).normalize(); c=c.sort_index(); c=c.loc[(c.index<=expected)&c.notna()&(c>0)&np.isfinite(c)]
        if c.empty or c.index[-1]!=expected or c.index.has_duplicates: raise ValueError('最新確定日のVIXがありません')
        return c,''
    except Exception as e: return None,f'{type(e).__name__}: {e}'
