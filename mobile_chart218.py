"""Display only: draw already-computed price and BOX evidence on a mobile canvas."""
import json
import math
from pathlib import Path
import pandas as pd


def number(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def chart_rows(history, weekly=False):
    rows=[]
    for dt, r in history.tail(252 if not weekly else 120).iterrows():
        date=pd.Timestamp(r['Actual'] if weekly else dt).strftime('%Y-%m-%d')
        row={'date':date, **{k:number(r.get(k)) for k in ('Open','High','Low','Close','Volume')}}
        if any(row[k] is None for k in ('Open','High','Low','Close')):
            raise ValueError('描画用の株価に欠損があります')
        if weekly:
            row.update(ma30=number(r.get('MA30')),status=str(r.get('Stage','')))
        else:
            row.update(box_id=number(r.get('darvas_box_id')),top=number(r.get('darvas_top')),bottom=number(r.get('darvas_bottom')),floor=number(r.get('darvas_protective_floor')),status=str(r.get('darvas_status','')),intra=str(r.get('darvas_intraday','')),event=str(r.get('darvas_event','')))
        rows.append(row)
    return rows


def chart_html(history, unit, weekly=False):
    rows=chart_rows(history,weekly)
    if not rows:
        raise ValueError('描画データなし')
    payload=json.dumps({'rows':rows,'unit':unit,'weekly':weekly},ensure_ascii=False,allow_nan=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    return Path(__file__).with_name('mobile_chart218.html').read_text(encoding='utf-8').replace('__DATA__',payload)
