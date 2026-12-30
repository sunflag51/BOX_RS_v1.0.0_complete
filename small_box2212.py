"""Read-only display of the latest existing Darvas candidates, not a new signal."""
import pandas as pd
from mobile_chart218 import number


def small_box(history):
    result={'state':'取得不足','date':None,'top':None,'bottom':None,'start':None,
            'width':None,'position':None,'to_top':None,'to_bottom':None,'close':None}
    if history is None or history.empty:
        return result
    r=history.iloc[-1]
    result.update(date=pd.Timestamp(history.index[-1]).strftime('%Y-%m-%d'), close=number(r.get('Close')))
    phase=r.get('darvas_phase')
    if not isinstance(phase,str) or phase not in ('fixed','top','bottom'):
        return result
    if phase=='fixed':
        result['state']='固定BOX確定済み（候補表示なし）'
        return result
    top=number(r.get('darvas_candidate_top'))
    if top is None or top<=0:
        return result
    result['top']=top
    if phase=='top':
        result['state']='天井候補・天井確認待ち'
        return result
    bottom=number(r.get('darvas_candidate_bottom'))
    if bottom is None:
        result['state']='天井確認済み・床候補待ち'
        return result
    if not 0<bottom<top:
        result['state']='候補範囲が無効・比較不可'
        return result
    close=result['close']
    if close is None or close<=0:
        result['state']='終値不足・比較不可'
        return result
    # Do not paint the candidate as if it was known before both boundaries existed.
    i=len(history)-1
    while i>0:
        prev=history.iloc[i-1]
        if (not isinstance(prev.get('darvas_phase'),str) or prev.get('darvas_phase')!='bottom' or number(prev.get('darvas_candidate_top'))!=top
                or number(prev.get('darvas_candidate_bottom'))!=bottom):
            break
        i-=1
    result.update(state='形成途中・床確認待ち（未確定）',bottom=bottom,
                  start=pd.Timestamp(history.index[i]).strftime('%Y-%m-%d'),
                  width=(top-bottom)/bottom*100,position=(close-bottom)/(top-bottom)*100,
                  to_top=(top/close-1)*100,to_bottom=(1-bottom/close)*100)
    return result


def small_box_text(history):
    b=small_box(history)
    def fmt(x): return '未確認' if x is None else f'{x:.2f}'
    return ('\n【新BOX候補・参考表示のみ／基本・独自判定に不使用】\n'
            f'基準日={b["date"] or "未取得"}／状態={b["state"]}／終値={fmt(b["close"])}\n'
            f'天井候補={fmt(b["top"])}／床候補={fmt(b["bottom"])}／両境界の現候補開始日={b["start"] or "未確認"}\n'
            f'幅%={fmt(b["width"])}／候補内位置%（床0・天井100、範囲外もそのまま）={fmt(b["position"])}\n'
            f'天井まで上昇率%={fmt(b["to_top"])}／床まで下落率%={fmt(b["to_bottom"])}\n'
            '既存の基本BOXの形成途中の値を表示したもの。正式なBOX成立・突破・売買条件ではない。\n')
