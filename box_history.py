"""Daily, prior-data-only BOX history using the existing research engine."""
import numpy as np
import pandas as pd
from engine import box, indicators, WINDOWS, COLS


def history(d, window=20, count=100, flat=False, sessions=None):
    if window not in WINDOWS or count < 1:
        raise ValueError('期間が不正です')
    if not d.index.is_monotonic_increasing or d.index.has_duplicates:
        raise ValueError('日付の順序または重複を確認してください')
    ind = indicators(d)
    out = d[COLS].tail(count).join(ind[['CMF','OBV20','RVOL']]).copy()
    rows=[]
    for i in range(len(d)-len(out),len(d)):
        p=d.iloc[:i+1]; b=None
        if i>=window:
            w=p.tail(window+1)
            if sessions is None or not len(sessions[(sessions>=w.index[0]) & (sessions<=w.index[-1])].difference(w.index)):
                b=box(w,window,flat)
        if b is None:
            rows.append(dict(lower=np.nan,upper=np.nan,width_pct=np.nan,kind='計算不可',valid=False,position=np.nan,state='不明'))
        else:
            state=('上限超え' if b['position']>100 else '下限割れ' if b['position']<0 else '範囲内') if b['valid'] else '形状未成立'
            rows.append({**{k:b[k] for k in ('lower','upper','width_pct','kind','valid','position')},'state':state})
    return out.join(pd.DataFrame(rows,index=out.index))


def report(h,ticker,region,window,flat=False):
    return (f'【BOX & RS 1.0.9 ボックス画像相談】\n{region}｜{ticker}｜{h.index[-1].date()}｜{window}営業日｜'+('水平帯' if flat else '傾き判定')+
        f'\n調整株価｜表示{len(h)}本｜各日の上限下限は直前{window}本で算定、当日終値は判定のみ。valid=Falseは未成立。OBV20=20日符号付き出来高/20日総出来高(%), CMF=CMF20, RVOL=当日出来高/前20日平均。空欄は不明。\n'
        '相談：ローソク足と有効BOXの移動を重ね、幅の縮小・上下限の移動・終値の突破・出来高を図で初心者向けに解説してください。未成立は区別し、異なる期間の比較を時系列の縮小と混同しないでください。研究用、売買指示ではありません。\n'+
        h.rename_axis('date').round(6).to_csv(date_format='%Y-%m-%d',na_rep=''))


def figure(h, ticker, window):
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    fig=make_subplots(rows=3,cols=1,shared_xaxes=True,vertical_spacing=.06,row_heights=[.60,.20,.20],subplot_titles=('株価・ボックスの移動','ボックス幅 (%)','出来高'))
    # Missing/invalid days are gaps; reference boundaries use muted dashed lines.
    for valid, color, fill, label in [(False,'#9ca3af','rgba(0,0,0,0)','未成立・参考'),(True,'#2563eb','rgba(37,99,235,0.13)','有効BOX')]:
        mask=h.valid.eq(valid)
        for k, side in [('lower','下限'),('upper','上限')]:
            fig.add_trace(go.Scatter(x=h.index,y=h[k].where(mask),name=label+' '+side,mode='lines+markers',marker=dict(size=3),line=dict(color=color,dash='solid' if valid else 'dot'),connectgaps=False,fill='tonexty' if k=='upper' and valid else None,fillcolor=fill),row=1,col=1)
    fig.add_trace(go.Candlestick(x=h.index,open=h.Open,high=h.High,low=h.Low,close=h.Close,increasing_line_color='#dc2626',decreasing_line_color='#15803d',name='株価'),row=1,col=1)
    for state,symbol,color in [('上限超え','triangle-up','#dc2626'),('下限割れ','triangle-down','#15803d')]:
        q=h[h.state.eq(state)]
        fig.add_trace(go.Scatter(x=q.index,y=q.Close,mode='markers',marker=dict(symbol=symbol,size=10,color=color),name=state+'（当日終値）'),row=1,col=1)
    for valid,color,label in [(True,'#2563eb','有効幅'),(False,'#9ca3af','参考幅')]:
        fig.add_trace(go.Scatter(x=h.index,y=h.width_pct.where(h.valid.eq(valid)),mode='lines+markers',marker=dict(size=3),line=dict(color=color,dash='solid' if valid else 'dot'),name=label,connectgaps=False),row=2,col=1)
    fig.add_trace(go.Bar(x=h.index,y=h.Volume,marker_color=np.where(h.Close>=h.Open,'#dc2626','#15803d'),name='出来高'),row=3,col=1)
    fig.update_layout(title=f'{ticker}｜{window}日BOX・日ごとの位置',template='plotly_white',height=720,xaxis_rangeslider_visible=False,legend=dict(orientation='h',y=-.14),margin=dict(l=10,r=10,t=65,b=100),hovermode='x unified')
    fig.update_xaxes(rangebreaks=[dict(bounds=['sat','mon'])])
    return fig
