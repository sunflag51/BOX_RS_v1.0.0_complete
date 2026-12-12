"""Darvas structural state machine, daily OHLC approximation; no orders."""
import numpy as np
import pandas as pd
from engine import clean, indicators

UNKNOWN='比較不可'

def walk(d, include_research=True):
    """Three subsequent sessions below a candidate high / above a low.
    Floor search starts after top confirmation (explicit approximation).
    A box becomes usable only after confirmation close. A strict intraday
    boundary breach ends the box; close and same-day ambiguity are recorded.
    A risk reference is retained after an upper breach, not after a lower breach.
    """
    phase='top'; top=bottom=None; top_day=bottom_day=confirmed=None
    n=0; previous=None; ref=None; seq=0; last_break=None; stop=None; stack='比較不可'; higher_confirmed=False; rows=[]
    ind=indicators(d) if include_research and 'Volume' in d else None
    prior_high=d.High.shift().rolling(252,min_periods=252).max() if include_research else pd.Series(np.nan,index=d.index)
    for dt,r in d.iterrows():
        h,l,c=map(float,(r.High,r.Low,r.Close)); bt=bb=None; bc=None; bid=None; td=bd=None
        status='形成待ち'; intra='なし'; relation='比較不可'; event=''; risk_hit=False
        if ref is not None and l<stop:
            risk_hit=True; ref=None; stop=None; last_break=None
        if phase=='fixed':
            bt,bb,bc,bid,td,bd,relation=top,bottom,confirmed,seq,top_day,bottom_day,stack
            above=h>top; below=l<bottom
            if above or below:
                if above and below:
                    intra='上下両方（順序不明）'; status='上下突破・順序不明'; ref=None; stop=None; last_break=None
                elif below:
                    intra='下限割れ'; status='終値下限割れ' if c<bottom else '日中下限割れ'; ref=None; stop=None; last_break=None
                else:
                    intra='上限超え'; status='終値上限超え' if c>top else '日中上限超え・終値範囲内'
                    ref=(top,bottom); stop=max(stop,bottom) if stop is not None else bottom; last_break=dt
                event=status; previous=(top,bottom); higher_confirmed=False; phase='top'; top=h; top_day=dt; bottom=None; bottom_day=None; n=0; confirmed=None
            else: status='範囲内'
        elif phase=='top':
            if top is None or h>=top: top=h; top_day=dt; n=0
            else: n+=1
            if n>=3: phase='bottom'; bottom=None; n=0; status='天井確認・床待ち'; event='天井確定'
        else:
            status='床確認待ち'
            if h>=top:
                phase='top'; top=h; top_day=dt; bottom=None; bottom_day=None; n=0; status='形成待ち'; event='天井候補更新'
            elif bottom is None or l<=bottom: bottom=l; bottom_day=dt; n=0
            else:
                n+=1
                if n>=3 and 0<bottom<top:
                    phase='fixed'; confirmed=dt; seq+=1
                    stack='比較不可' if previous is None else '上方' if top>previous[0] and bottom>previous[1] else '下方' if top<previous[0] and bottom<previous[1] else '混在・横ばい'
                    bt,bb,bc,bid,td,bd,relation=top,bottom,confirmed,seq,top_day,bottom_day,stack
                    status='新BOX確認（当日突破判定なし）'; event='BOX確定'; higher_confirmed=False
                    if ref is not None and top>ref[0] and bottom>ref[1]:
                        ref=(top,bottom); stop=max(stop,bottom); event='上位BOX確定'; higher_confirmed=True
        if risk_hit:
            higher_confirmed=False
            if intra=='上限超え':
                # A prior risk floor and a new ceiling breached on same bar: no sequence.
                status='上下突破・順序不明'; intra='上下両方（順序不明）'; ref=None; stop=None; last_break=None
            elif intra=='なし': status='突破後・参考床割れ'; ref=None; stop=None; last_break=None
            event=status
        elif phase!='fixed' and intra=='なし' and ref is not None:
            status='突破後・新BOX待ち'
        rows.append(dict(date=dt,darvas_status=status,darvas_top=bt,darvas_bottom=bb,darvas_intraday=intra,darvas_confirmed=bc,darvas_stack=relation,darvas_higher_confirmed=bool(higher_confirmed and ref is not None and phase=='fixed'),darvas_box_id=bid,darvas_top_day=td,darvas_bottom_day=bd,darvas_event=event,darvas_phase=phase,darvas_candidate_top=top if phase!='fixed' else None,darvas_candidate_bottom=bottom if phase=='bottom' else None,darvas_reference_top=ref[0] if ref else None,darvas_reference_bottom=ref[1] if ref else None,darvas_protective_floor=stop,darvas_last_break=last_break,darvas_close_break=bool(intra=='上限超え' and bt is not None and c>bt),darvas_new_high252=bool(h>prior_high.loc[dt]) if pd.notna(prior_high.loc[dt]) else None,darvas_break_rvol=ind.RVOL.loc[dt] if ind is not None and intra=='上限超え' else np.nan))
    return pd.DataFrame(rows).set_index('date')

def checked_history(d,sessions,expected,lookback=252,include_research=True):
    expected=pd.Timestamp(expected)
    if d is None or d.empty or d.index[-1]!=expected: raise ValueError('基準日価格なし')
    if {'Open','Volume'}.issubset(d.columns): d=clean(d)
    else:
        z=d[['High','Low','Close']]; d=d.loc[z.notna().all(axis=1)&np.isfinite(z).all(axis=1)&(z>0).all(axis=1)&(z.High>=z.Close)&(z.Low<=z.Close)]
    dates=pd.DatetimeIndex(sessions); dates=dates[(dates<=expected)&(dates>=d.index[0])]
    if len(dates)<lookback or expected not in d.index or len(dates[-lookback:].difference(d.index)): raise ValueError('連続日足不足')
    missing=dates.difference(d.index)
    if len(missing): dates=dates[dates>missing[-1]]
    z=d.loc[dates]
    if z.Close.pct_change().abs().max()>.40: raise ValueError('40%超の価格急変：分割等を要確認')
    return walk(z,include_research=include_research)

def inspect(d,sessions,expected,lookback=252):
    try:
        h=checked_history(d,sessions,expected,lookback); a=h.iloc[-1].to_dict()
        a['darvas_history_start']=str(h.index[0].date())
        return a
    except Exception as e:
        return dict(darvas_status=UNKNOWN,darvas_top=np.nan,darvas_bottom=np.nan,darvas_reason=str(e))
