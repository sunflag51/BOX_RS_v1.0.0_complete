"""Independent research overlay; no changes to basic stage/BOX classification."""
import numpy as np
import pandas as pd

FUTURES={'ES=F':'S&P500先物','NQ=F':'ナスダック100先物','YM=F':'NYダウ先物','RTY=F':'ラッセル2000先物'}
CONTEXT={'^VIX':'VIX','^TNX':'米10年債利回り(%)'}
BAR=pd.Timedelta(minutes=5)
MAX_AGE=pd.Timedelta(minutes=20)

def bar_closes(frame, now):
    """Yahoo intraday timestamps denote bar starts; discard unfinished bars."""
    if frame is None or frame.empty or 'Close' not in frame: raise ValueError('価格なし')
    idx=pd.DatetimeIndex(frame.index)
    if idx.tz is None: raise ValueError('時刻のタイムゾーン不明')
    s=pd.Series(pd.to_numeric(frame.Close,errors='coerce').to_numpy(),index=idx.tz_convert('UTC')+BAR)
    if s.index.has_duplicates: raise ValueError('重複時刻')
    s=s.sort_index(); s=s[(s.index<=now)&np.isfinite(s)&(s>0)]
    if s.empty: raise ValueError('確定5分足なし')
    return s

def iso(t): return pd.Timestamp(t).tz_convert('Asia/Tokyo').isoformat()

def quote(frame, now, anchor, ticker, name):
    r={'ticker':ticker,'名称':name,'状態':'保留','最新価格':np.nan,'最新足終了JST':None,'基準足終了JST':iso(anchor),'基準価格':np.nan,'基準比%':np.nan,'60分騰落%':np.nan,'変化bp':np.nan,'最新足遅れ分':np.nan}
    try:
        s=bar_closes(frame,now); last=s.index[-1]; value=float(s.iloc[-1]); age=now-last
        r.update(最新価格=value,最新足終了JST=iso(last),最新足遅れ分=age.total_seconds()/60)
        if age>MAX_AGE: raise ValueError('最新足が20分超前（休場・遅延等）')
        if anchor not in s.index or last<=anchor: raise ValueError('共通基準の5分足なし／基準後の足なし')
        base=float(s.loc[anchor]); r['基準価格']=base
        r['基準比%']=100*(value/base-1)
        if ticker=='^TNX': r['変化bp']=100*(value-base)
        past=last-pd.Timedelta(hours=1)
        if past in s.index: r['60分騰落%']=100*(value/float(s.loc[past])-1)
        r['状態']='有効（参考）'
    except Exception as e: r['状態']='保留：'+str(e)
    return r

def cash_anchor(schedule,now):
    closes=pd.DatetimeIndex(schedule.market_close).tz_convert('UTC')
    eligible=closes[closes<=now]
    if not len(eligible): raise ValueError('直近の米国現物終了時刻不明')
    return eligible[-1]

def cash_is_open(schedule,now):
    return bool(((schedule.market_open<=now)&(schedule.market_close>now)).any())

def direction(rows):
    if len(rows)!=4 or set(rows.ticker)!=set(FUTURES) or not rows['状態'].eq('有効（参考）').all():
        return '判定保留（4先物の有効データ不足）'
    times=pd.to_datetime(rows['最新足終了JST'],utc=True)
    if times.max()-times.min()>pd.Timedelta(minutes=10): return '判定保留（4先物の時刻差10分超）'
    v=rows['基準比%']; p=int((v>0.10).sum()); n=int((v< -0.10).sum())
    label=f'上昇 {p}/4・下降 {n}/4・横ばい {4-p-n}/4'
    if p==4: label+='｜全面上昇期待'
    elif n==4: label+='｜全面下降警戒'
    else: label+='｜方向不一致・横ばい含む'
    if rows['60分騰落%'].notna().all():
        x=rows['60分騰落%']; label+=f'｜直近60分 上昇{int((x>0.10).sum())}/4・下降{int((x<-.10).sum())}/4'
    else: label+='｜60分方向は一部不明'
    return label

def recover_one(d,b,expected,sessions):
    """5-day price recovery and RS improvement are separate, not buy signals."""
    idx=pd.DatetimeIndex(sessions[sessions<=expected][-26:]); out={}
    if len(idx)<26 or d is None or b is None or d.empty or b.empty or d.index[-1]!=expected or b.index[-1]!=expected:
        raise ValueError('基準日一致の26日足なし')
    x=d.reindex(idx); y=b.reindex(idx); c=x.Close; m=y.Close
    if not np.isfinite(x[['Close','Low','High','Volume']]).all().all() or not np.isfinite(m).all() or (c<=0).any() or (m<=0).any() or (x.Volume<0).any(): raise ValueError('日足欠損・不正値')
    rs=(c/c.shift(20))/(m/m.shift(20))-1
    r5=100*(c.iloc[-1]/c.iloc[-6]-1); rs20=100*rs.iloc[-1]; delta=100*(rs.iloc[-1]-rs.iloc[-6]); low=100*(x.Low.iloc[-5:].min()/x.Low.iloc[-10:-5].min()-1)
    ma20=c.tail(20).mean(); above=bool(c.iloc[-1]>ma20)
    vol=x.Volume; rng=x.High-x.Low; mf=((2*c-x.High-x.Low)/rng.replace(0,np.nan)).fillna(0)*vol
    cmf=mf.tail(20).sum()/vol.tail(20).sum() if vol.tail(20).sum()>0 else np.nan
    obv=(np.sign(c.diff())*vol).tail(20).sum()/vol.tail(20).sum()*100 if vol.tail(20).sum()>0 else np.nan
    out.update({'5日騰落%':r5,'RS20%':rs20,'RS20の5日変化pp':delta,'5日安値切上げ%':low,'20日線乖離%':100*(c.iloc[-1]/ma20-1),'CMF20':cmf,'OBV20正規化%':obv})
    checks=[r5>0,delta>0,low>0,above]; score=sum(checks)
    if r5<=0 and delta>0: label='相対改善のみ・株価回復待ち'
    elif all(checks): label='日足回復兆候4条件成立・週足要確認'
    elif r5>0: label='反発中・追加確認待ち'
    else: label='日足回復未確認'
    out.update({'回復点(4点満点)':score,'独自日足状態':label})
    return out

def recovery_table(data,table,benchmark,sectors,expected,sessions):
    rows=[]
    for t,n in sectors.items():
        r={'ticker':t,'名称':n,'確定日足日':str(expected.date()),'基本週足候補':'未取得'}
        if table is not None and {'ticker','weinstein_stage','sector'}.issubset(table.columns):
            a=table[(table.ticker==t)&(table.sector==t)]
            if len(a): r['基本週足候補']=a.iloc[0].weinstein_stage
        try: r.update(recover_one(data.get(t),data.get(benchmark),expected,sessions))
        except Exception as e: r['独自日足状態']='保留：'+str(e)
        rows.append(r)
    f=pd.DataFrame(rows)
    if '回復点(4点満点)' in f: f=f.sort_values(['回復点(4点満点)','RS20の5日変化pp'],ascending=False,na_position='last',kind='stable')
    return f
