"""Read-only daily chart. Uses existing computed BOX history, no signal changes."""
import json
from pathlib import Path
from mobile_chart218 import chart_rows
from small_box2212 import small_box

def beginner_chart_html(history, unit, ticker="", name=""):
    rows = chart_rows(history, weekly=False)
    if not rows:
        raise ValueError('描画データなし')
    payload = json.dumps({'rows': rows, 'unit': unit, 'ticker': str(ticker), 'name': str(name), 'weekly': False, 'candidate': small_box(history)}, ensure_ascii=False, allow_nan=False).replace('<', '\\u003c').replace('>', '\\u003e').replace('&', '\\u0026')
    return Path(__file__).with_name('mobile_chart2210.html').read_text(encoding='utf-8').replace('__DATA__', payload)
