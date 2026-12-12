"""Structural Darvas classification; numerical research filters never gate it."""
import math
import re
import pandas as pd
BREAK='基本候補・日中天井突破'
HIGHER='基本候補・上位BOX確認／維持'
WAIT='監視・形成／突破待ち'
REJECT='警戒・下方向／参考床割れ'
UNKNOWN='比較不可'
EXCLUDED='対象外・非株式候補'
GROUPS=[BREAK,HIGHER,WAIT,REJECT,UNKNOWN,EXCLUDED]

def number(v):
    try:
        x=float(v); return x if math.isfinite(x) else None
    except (ValueError,TypeError): return None

def nonstock(name):
    return bool(re.search(r'\b(?:e[ -]?mini|futures?|swap|cash|currency|money market)\b',str(name),re.I))

def classify(row, min_rvol=None):
    """min_rvol retained for backwards API compatibility, not a condition."""
    if nonstock(row.get('name','')): return EXCLUDED,'非株式とみられる商品名・要確認'
    s=str(row.get('darvas_status','')); intra=str(row.get('darvas_intraday','')); stack=str(row.get('darvas_stack',''))
    if intra=='上下両方（順序不明）' or s=='上下突破・順序不明': return UNKNOWN,'日足では上下突破の順序が不明'
    if s=='突破後・参考床割れ': return REJECT,'過去の突破後に参考床割れ'
    if s in ('形成待ち','天井確認・床待ち','床確認待ち','突破後・新BOX待ち'): return WAIT,'固定BOXまたは次のBOXの完成待ち'
    if s not in ('終値上限超え','日中上限超え・終値範囲内','終値下限割れ','日中下限割れ','範囲内','新BOX確認（当日突破判定なし）'): return UNKNOWN,str(row.get('darvas_reason') or row.get('reason') or '必要履歴なし')
    top,bottom,close=(number(row.get(k)) for k in ('darvas_top','darvas_bottom','close'))
    if None in (top,bottom,close) or not 0<bottom<top or close<=0: return UNKNOWN,'固定BOX価格が不足・不整合'
    if intra not in ('なし','上限超え','下限割れ'): return UNKNOWN,'日中判定不足'
    if close<bottom or intra=='下限割れ': return REJECT,'固定床割れ（終値または日中）'
    if s=='終値上限超え' and intra!='上限超え': return UNKNOWN,'終値突破と日中判定が不整合'
    if intra=='上限超え':
        if s=='終値上限超え' and close<=top: return UNKNOWN,'終値判定不整合'
        if stack=='下方': return WAIT,'日中突破は確認、ただし低いBOXからの反発で階段上昇未確認'
        return BREAK,'日中に固定天井を突破。終値定着・出来高・上位BOXは別確認'
    if not bottom<=close<=top: return UNKNOWN,'範囲内判定と価格不整合'
    if stack=='上方' and row.get('darvas_higher_confirmed')==True and number(row.get('darvas_protective_floor')) is not None: return HIGHER,'上方向突破後に天井・床が切り上がった固定BOXを維持'
    if stack=='下方': return REJECT,'前BOXより天井・床とも低い'
    return WAIT,'固定BOX成立、突破または階段状上昇を待つ'

def extra(row, min_rvol=1.5):
    rv=number(row.get('rvol')); top=number(row.get('darvas_top')); c=number(row.get('close'))
    if top is None or c is None or rv is None: return '比較不可／未確認'
    return '成立' if row.get('darvas_intraday')=='上限超え' and c>top and rv>=min_rvol else '未成立'

def select(table,min_rvol=1.5):
    out=table.copy(); results=[classify(r) for r in out.to_dict('records')]
    out['darvas_final_group']=[a for a,b in results]; out['darvas_final_reason']=[b for a,b in results]
    out['extra_close_rvol_15']=[extra(r) for r in out.to_dict('records')]
    return out

def summarize(table):
    rows=[]
    for sec,g in table.groupby('sector',sort=False):
        row={'sector':sec,'元の対象件数':len(g)}
        for group in GROUPS: row[group]=int(g.darvas_final_group.eq(group).sum())
        rows.append(row)
    return pd.DataFrame(rows)
