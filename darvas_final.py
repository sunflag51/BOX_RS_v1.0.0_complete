"""Final research screen on top of the unchanged v1.1.2 Darvas approximation."""
import math
import re
import pandas as pd

BREAK='最終候補・終値上限突破＋出来高'
HIGHER='最終候補・上位BOX確認／維持'
WAIT='監視・条件未充足'
REJECT='見送り・下方向／突破失敗'
UNKNOWN='比較不可'
EXCLUDED='対象外・非株式候補'
GROUPS=[BREAK,HIGHER,WAIT,REJECT,UNKNOWN,EXCLUDED]


def number(v):
    try:
        x=float(v)
        return x if math.isfinite(x) else None
    except (ValueError,TypeError):
        return None


def classify(row, min_rvol=1.5):
    """Separate structure from added volume rule; never use rolling BOX as a gate."""
    name=str(row.get('name',''))
    if re.search(r'\b(?:e[ -]?mini|futures?|swap|cash|currency|money market)\b',name,re.I):
        return EXCLUDED,'銘柄名が非株式商品を示すため最終選別から分離（商品種別は要確認）'
    status=str(row.get('darvas_status',''))
    intra=str(row.get('darvas_intraday',''))
    stack=str(row.get('darvas_stack',''))
    if status in ('形成待ち','天井確認・床待ち','床確認待ち'):
        return WAIT,'水平BOXの上下限がまだ未確定'
    if status not in ('終値上限超え','終値下限割れ','範囲内','新BOX確認（当日突破判定なし）'):
        return UNKNOWN,'ダーバス参考判定または必要履歴なし'
    top,bottom,close=(number(row.get(k)) for k in ('darvas_top','darvas_bottom','close'))
    if None in (top,bottom,close) or not 0<bottom<top or close<=0:
        return UNKNOWN,'水平BOX価格または終値が不足・不整合'
    if intra=='上下両方（順序不明）':
        return UNKNOWN,'日中に上下両方を突破、順序を確定できない'
    if intra not in ('なし','上限超え','下限割れ'):
        return UNKNOWN,'日中突破判定が不足'
    if close<bottom or status=='終値下限割れ' or intra=='下限割れ':
        return REJECT,'固定床の終値／日中割れ（リスク観察）'
    if status=='終値上限超え':
        if close<=top or intra!='上限超え':
            return UNKNOWN,'終値突破と日中判定が不整合'
        rv=number(row.get('rvol'))
        if rv is None or rv<0:
            return UNKNOWN,'終値上限突破、出来高指標が比較不可'
        if rv<min_rvol:
            return WAIT,f'終値上限突破、RVOL {rv:.2f}倍が設定基準 {min_rvol:.2f}倍未満'
        return BREAK,'確定水平BOXを終値突破、日中床割れなし、設定出来高基準達成'
    if not bottom<=close<=top:
        return UNKNOWN,'範囲内判定と価格が不整合'
    if intra=='上限超え':
        return REJECT,'日中天井突破後、終値は範囲内（突破定着未確認）'
    if stack=='上方':
        return HIGHER,'前BOXより天井・床とも高い確定水平BOXを維持。過去突破時の出来高は未確認'
    if stack=='下方':
        return REJECT,'前BOXより天井・床とも低い'
    return WAIT,'水平BOX確定、上限突破または上位BOX確認を待つ'


def select(table,min_rvol=1.5):
    if not math.isfinite(min_rvol) or min_rvol<=0: raise ValueError('RVOL基準は正数')
    out=table.copy()
    results=[classify(r,min_rvol) for r in out.to_dict('records')]
    out['darvas_final_group']=[a for a,b in results]
    out['darvas_final_reason']=[b for a,b in results]
    return out


def summarize(table):
    rows=[]
    for sec,g in table.groupby('sector',sort=False):
        row={'sector':sec,'元の対象件数':len(g)}
        for group in GROUPS: row[group]=int(g.darvas_final_group.eq(group).sum())
        rows.append(row)
    return pd.DataFrame(rows)
