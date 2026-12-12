"""Independent bottom-formation research screen; never alters original signal."""
import math
import pandas as pd
from engine import indicators

EARLY='1｜底値形成・早期候補'
REBOUND='2｜反発確認条件成立'
TREND='3｜週足上昇移行条件成立'
PULLBACK='別枠｜プラス圏押し目監視'
OTHER='対象外・確認待ち'
MISSING='データ不足・参考'
BROKEN='下限割れ・警戒'

def num(a,k):
    try:
        v=float(a.get(k,float('nan')))
        return v if math.isfinite(v) else float('nan')
    except (ValueError,TypeError): return float('nan')

def flag(a,k):
    return str(a.get(k,False)).strip().lower() in ('true','1')

def evaluate(a,d=None,market_state=None,near=20.,rvol_min=1.2):
    """Current snapshot only; stages are conditions, not a traced sequence or probabilities.
    d is validated, as-of daily OHLCV, optional for early-screen-only CSV review.
    """
    keys=['close','lower','upper','position','cmf','cmf5','obv20','obv5','rvol','sector_rs20','rs20','rs63','ma30','ma30_slope','week_close']
    p,lo,hi,pos,cmf,dc,obv,do,rv,srs,mrs,lrs,ma,slope,wc=[num(a,k) for k in keys]
    # Verify both actual price and reported position; do not promote reference rows.
    valid=flag(a,'valid') and a.get('kind') in ('水平型','上昇型') and hi>lo>0
    eligible=flag(a,'eligible') and flag(a,'comparison_complete') and flag(a,'liquidity_ok')
    basic=eligible and all(math.isfinite(x) for x in (p,lo,hi,pos,cmf,dc,obv,do))
    in_box=valid and 0<=pos<=100 and lo<=p<=hi
    checks={'有効BOX':valid,'下限付近':in_box and pos<=near,'CMFマイナス':cmf<0,'CMF改善':dc>0,'OBV改善':do>0,'下限維持':in_box}
    early=basic and all(checks.values())
    higher=up=recent_negative=None
    if d is not None and len(d)>=30 and str(d.index[-1].date())==str(a.get('date')):
        higher=bool(d.Low.iloc[-5:].min()>d.Low.iloc[-10:-5].min())
        up=bool(p>float(d.Close.iloc[-2]))
        hist=indicators(d).CMF.iloc[-11:-1].dropna()
        recent_negative=bool((hist<0).any()) if len(hist)==10 else None
    confirmed={'有効BOX内・位置55%以下':in_box and pos<=55,'直前10日CMF負圏あり':recent_negative,'安値切り上げ':higher,'当日終値上昇':up,'CMFプラス':cmf>0,'CMF改善':dc>0,'OBV改善':do>0,'上昇日RVOL基準':math.isfinite(rv) and rv>=rvol_min and up is True,'対業種RS20プラス':srs>0}
    rebound=basic and all(v is True for v in confirmed.values())
    market_ok=market_state in ('上昇型（第2候補）','横ばい・移行期（第1/3候補）','下落後の反発・再下落注意') and '市場急落' not in str(a.get('warning',''))
    weekly_ok=all(math.isfinite(x) for x in (wc,ma,slope)) and wc>ma>0 and slope>0 and p>ma
    trend=rebound and weekly_ok and mrs>0 and lrs>0 and market_ok
    if not basic: stage=MISSING
    elif valid and (pos<0 or p<lo): stage=BROKEN
    elif trend: stage=TREND
    elif rebound: stage=REBOUND
    elif early: stage=EARLY
    elif in_box and pos<=near and cmf>0 and dc>0 and obv>0 and do>0: stage=PULLBACK
    else: stage=OTHER
    if market_state is None: gate='市場状態未確認・研究のみ'
    elif not market_ok: gate='市場警戒・見送り（監視のみ）'
    elif not eligible: gate='比較・流動性不足（参考のみ）'
    else: gate='従来判定を参照（研究のみ）'
    def missing(c): return '／'.join(k+('（未確認）' if v is None else '') for k,v in c.items() if v is not True) or 'なし'
    return dict(bottom_stage=stage,bottom_early=early,bottom_rebound=rebound,bottom_trend=trend,bottom_market_gate=gate,bottom_early_missing=missing(checks),bottom_rebound_missing=missing(confirmed),bottom_weekly_ok=weekly_ok,bottom_weekly_missing='／'.join(k for k,v in {'確定週終値>30週線':wc>ma>0,'30週線上向き':slope>0,'日足終値>30週線':p>ma,'対市場RS20/63プラス':mrs>0 and lrs>0,'市場警戒なし':market_ok}.items() if not v) or 'なし',bottom_low_rising=higher,bottom_recent_negative=recent_negative,bottom_up_day=up)

def screen(table,data=None,market_state=None,near=20.,rvol_min=1.2):
    data={} if data is None else data
    t=table.copy().reset_index(drop=True)
    if t.empty: return t
    extra=pd.DataFrame([evaluate(a,data.get(a['ticker']),market_state,near,rvol_min) for a in t.to_dict('records')])
    t=pd.concat([t,extra],axis=1)
    # Stage groups kept distinct, rank only within each qualified group.
    order={EARLY:0,REBOUND:1,TREND:2,PULLBACK:3,OTHER:4,BROKEN:5,MISSING:6}
    t['_group']=t.bottom_stage.map(order)
    t=t.sort_values(['_group','cmf5','obv5','position','ticker'],ascending=[True,False,False,True,True],kind='stable').reset_index(drop=True)
    t['bottom_rank']=(t.groupby('bottom_stage').cumcount()+1).where(t.bottom_stage.isin([EARLY,REBOUND,TREND,PULLBACK])).astype('Int64')
    return t.drop(columns='_group')

DISPLAY={'bottom_rank':'区分内順位','ticker':'銘柄','name':'名称','bottom_stage':'底値研究区分','close':'終値','lower':'下限','position':'位置%','cmf':'CMF20','cmf5':'CMF5日差','obv20':'OBV20正規化%','obv5':'OBV5日差','rvol':'RVOL20','sector_rs20':'対業種RS20%','ma30_slope':'30週線4週差','bottom_market_gate':'市場判断','signal':'従来研究条件成立','bottom_early_missing':'早期不足条件','bottom_rebound_missing':'反発不足条件','bottom_weekly_missing':'週足移行不足条件','warning':'従来警戒理由'}

def display(t): return t[list(DISPLAY)].rename(columns=DISPLAY)
