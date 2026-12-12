"""Research branch. Reads raw data and basic results; cannot mutate or gate them."""
import pandas as pd
from engine import indicators, aligned_return, market_state
from market_detail import legacy_weekly_regime, ret
from market_box import history
from darvas_final import extra


def research(part,data,benchmark,sessions):
    out=[]
    for r in part.to_dict('records'):
        t=r['ticker']; d=data.get(t); z=dict(ticker=t,sector=r['sector'])
        if d is None or d.empty: z['reason']='価格なし'; out.append(z); continue
        try:
            w=legacy_weekly_regime(d,sessions)
            q=w.iloc[-1]; resistance=w.High.shift().rolling(12).max().iloc[-1]; support=w.Low.shift().rolling(12).min().iloc[-1]; avg=w.Volume.shift().rolling(4).mean().iloc[-1]
            z.update(参考12週抵抗=resistance,参考12週支持=support,参考週出来高比=q.Volume/avg if avg>0 else None,旧ステージ=w.Stage.iloc[-1],旧30週線4週変化=w.Slope.iloc[-1],旧30週線乖離=w.Gap.iloc[-1],日足補助判定=market_state(d,sessions))
        except Exception as e: z['stage_error']=str(e)
        try:
            a=indicators(d).iloc[-1]
            z.update(CMF20=a.CMF,OBV20正規化=a.OBV20,RVOL=a.RVOL,独自終値突破出来高15=extra({**r,'rvol':a.RVOL}),対市場RS20=aligned_return(d,data.get(benchmark),20),対業種RS20=aligned_return(d,data.get(r['sector']),20),株価20日騰落率=ret(d.Close,20))
        except Exception as e: z['indicator_error']=str(e)
        try:
            h=history(d,20,2,sessions,False); a=h.iloc[-1]
            for k in ['status','kind','lower','upper','width_pct','width_change_1d_pp','width_change_5d_pp','boundary_move_1d','fit_width_direction']: z['独自BOX_'+k]=a.get(k)
        except Exception as e: z['box_error']=str(e)
        out.append(z)
    return pd.DataFrame(out)


def payload(part,data,benchmark,sessions,header):
    basic=part.to_csv(index=False,float_format='%.5f')
    return header+'\n【先人の基本形状候補・変更禁止】\n'+basic+'\n【独自の比較判定・相談専用／上記の判定には不使用】\n'+research(part,data,benchmark,sessions).to_csv(index=False,float_format='%.5f')+'\n【相談指示】基本判定を上書きせず、独自判定ならどうなるかを別に解説。抵抗線・支持線・出来高・相対強さなど原典の裁量部分は別途確認。未確認は推測しない。売買指示ではない。'
