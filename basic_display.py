"""Japanese presentation only. Never changes source rows or basic classifications."""
import pandas as pd
from darvas_final import number, REJECT

WARNING_LABEL = '警戒（方向・床割れは理由を確認）'


def display_group(value):
    return WARNING_LABEL if isinstance(value, str) and value == REJECT else value


def plain(value, fallback='未確認'):
    if value is None or pd.isna(value) or not str(value).strip():
        return fallback
    return str(value)


def fmt(value, digits=2, suffix=''):
    n = number(value)
    return '未確認' if n is None else f'{n:,.{digits}f}{suffix}'


def pct(value):
    n = number(value)
    return '未確認' if n is None else f'{n:+.3f}%'


def date_text(value):
    try:
        return pd.Timestamp(value).strftime('%Y-%m-%d') if pd.notna(value) else '未確認'
    except (ValueError, TypeError):
        return '未確認'


def weekly_change4(w):
    # Context from the already calculated basic MA, not a custom stage calculation.
    if w is None or len(w) < 34 or 'MA30' not in w or 'Quality' not in w:
        return None
    if not w.Quality.iloc[-5:].fillna(False).all():
        return None
    if w.index[-1] - w.index[-5] != pd.Timedelta(weeks=4):
        return None
    latest, prior = number(w.MA30.iloc[-1]), number(w.MA30.iloc[-5])
    if latest is None or prior is None or prior <= 0:
        return None
    return 100 * (latest / prior - 1)


def week_items(row, w=None):
    close, ma = number(row.get('week_close')), number(row.get('ma30'))
    gap = 100 * (close / ma - 1) if close is not None and ma is not None and ma > 0 else None
    return [
        ('確定週の日付', date_text(row.get('week_date'))),
        ('確定週終値', fmt(close)),
        ('30週移動平均線', fmt(ma)),
        ('株価の30週線乖離', pct(gap)),
        ('30週線の1週間変化（基本判定）', pct(row.get('ma_change1'))),
        ('30週線の4週間変化（参考・基本判定には不使用）', pct(weekly_change4(w))),
    ]


def box_view(row):
    status = plain(row.get('darvas_status'))
    intra = plain(row.get('darvas_intraday'))
    stack = plain(row.get('darvas_stack'))
    group = display_group(plain(row.get('darvas_final_group')))
    top, bottom, close = (number(row.get(k)) for k in ('darvas_top','darvas_bottom','close'))
    valid = all(v is not None for v in (top,bottom,close)) and 0 < bottom < top and close > 0
    direction = {'下方':'下降方向（天井・床とも切り下げ）', '上方':'上昇方向（天井・床とも切り上げ）', '混在・横ばい':'混在・横ばい（天井・床の方向が一致しない場合を含む）'}.get(stack,'比較不可・未確認')
    position = '未確認（比較できる固定BOXなし）'
    if valid:
        position = '固定天井より上' if close > top else '固定床より下' if close < bottom else '固定BOX範囲内'
    ceiling = floor = '未確認（固定BOX形成待ち・比較不可など）'
    reference = '当日の参考床割れは未確認'
    if status == '上下突破・順序不明' or intra == '上下両方（順序不明）':
        ceiling = floor = '上下突破・順序不明（日足だけでは内訳の確定不可）'
    elif status == '突破後・参考床割れ':
        reference = '発生（過去の上方向突破後の参考床）'
        ceiling = floor = '参考床割れとは別・固定BOXの突破は未確認'
    elif status == '新BOX確認（当日突破判定なし）':
        ceiling = floor = 'BOX確定当日のため判定対象外'
    elif valid and status in ('範囲内','終値上限超え','日中上限超え・終値範囲内','終値下限割れ','日中下限割れ') and intra in ('なし','上限超え','下限割れ'):
        # Use existing state flags; do not invent intraday events from close alone.
        ceiling = ('発生（終値も天井より上）' if status == '終値上限超え' else '発生（日中のみ）') if intra == '上限超え' else '未発生（当日）'
        floor = ('発生（終値も床より下）' if status == '終値下限割れ' else '発生（日中のみ）') if intra == '下限割れ' else '未発生（当日）'
    if status == '範囲内' and valid and bottom <= close <= top and intra == 'なし':
        summary = ('前のBOXより天井・床が低く、下降方向を警戒します。' if stack == '下方' else '現在の株価は固定BOXの中にあります。') + ' 当日の固定床割れ・天井突破は発生していません。底打ちや上昇転換を保証するものではありません。'
    elif status == '突破後・参考床割れ':
        summary = '過去の上方向突破後の参考床割れです。現在の固定BOXの床割れと区別します。'
    elif status == '上下突破・順序不明' or intra == '上下両方（順序不明）':
        summary = '日足だけでは突破の順序を確定できません。無理に方向を判断しません。'
    elif status == '新BOX確認（当日突破判定なし）':
        summary = '固定BOXの確定日です。当日の突破は判定しません。'
    elif valid and intra == '下限割れ':
        summary = '当日の固定床割れが記録されています。日中と終値の違いを確認してください。'
    elif valid and intra == '上限超え':
        summary = '当日の固定天井突破が記録されています。終値定着・出来高などは別途確認します。'
    else:
        summary = '形成状況やデータ不足を確認してください。未確認は未発生と同じではありません。'
    return dict(group=group, reason=plain(row.get('darvas_final_reason')), status=status, direction=direction, position=position, ceiling=ceiling, floor=floor, reference=reference, summary=summary, top=fmt(top), bottom=fmt(bottom), close=fmt(close), confirmed=date_text(row.get('darvas_confirmed')))
