"""Darvas-inspired daily OHLC approximation, separate from rolling range research.
The three-session convention is documented in Darvas's later book. Equal
high/low restarts confirmation; no intraday sequence is inferred from OHLC.
"""
import numpy as np
import pandas as pd


def inspect(d, sessions, expected, lookback=252):
    unknown=dict(darvas_status='比較不可',darvas_top=np.nan,darvas_bottom=np.nan)
    if d is None or d.empty or d.index[-1]!=expected: return unknown
    # Use a contiguous, bounded daily window. Do not bridge missing days.
    dates=sessions[sessions<=expected][-lookback:]
    if len(dates)<lookback or len(dates.difference(d.index)): return unknown
    z=d.loc[dates]
    if z.Close.pct_change().abs().max()>.40: return unknown
    phase='top'; top=None; bottom=None; count=0; last_confirmed=None; previous=None
    result={}
    for dt,r in z.iterrows():
        h,l,c=float(r.High),float(r.Low),float(r.Close)
        event='形成待ち'; active_top=active_bottom=None; confirmed=None; intraday='なし'; prior=previous
        if phase=='fixed':
            active_top,active_bottom=top,bottom; confirmed=last_confirmed
            above=h>top; below=l<bottom
            intraday='上下両方（順序不明）' if above and below else '上限超え' if above else '下限割れ' if below else 'なし'
            event='終値上限超え' if c>top else '終値下限割れ' if c<bottom else '範囲内'
            if above or below:
                previous=(top,bottom); phase='top'; top=h; bottom=None; count=0
        elif phase=='top':
            if top is None or h>=top: top=h; count=0
            else: count+=1
            if count>=3:
                phase='bottom'; bottom=None; count=0; event='天井確認・床待ち'
        elif phase=='bottom':
            if h>=top:
                phase='top'; top=h; bottom=None; count=0
            elif bottom is None or l<=bottom:
                bottom=l; count=0; event='床確認待ち'
            else:
                count+=1; event='床確認待ち'
                if count>=3 and bottom<top:
                    phase='fixed'; last_confirmed=dt; active_top,active_bottom=top,bottom; confirmed=dt
                    event='新BOX確認（当日突破判定なし）'
        direction='比較不可'
        if active_top is not None and prior is not None:
            direction='上方' if active_top>prior[0] and active_bottom>prior[1] else '下方' if active_top<prior[0] and active_bottom<prior[1] else '混在・横ばい'
        result=dict(darvas_status=event,darvas_top=active_top,darvas_bottom=active_bottom,darvas_intraday=intraday,darvas_confirmed=str(confirmed.date()) if confirmed is not None else '',darvas_stack=direction)
    return result
