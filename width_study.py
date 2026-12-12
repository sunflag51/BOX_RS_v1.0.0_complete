"""Independent width diagnostics for rolling BOXes; no signal changes."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go

EPS_PP = 0.10  # percentage points, descriptive research threshold


def annotate(h):
    """Rows must be chronological and consecutive observed sessions.
    Missing calculations break comparisons; unformed but computable boxes count.
    """
    h = h.copy()
    for c in ('lower','upper','width_pct','ls','hs'):
        if c not in h: h[c] = np.nan
    lo, hi, pct = [pd.to_numeric(h[c], errors='coerce') for c in ('lower','upper','width_pct')]
    good = np.isfinite(lo)&np.isfinite(hi)&np.isfinite(pct)&(lo>0)&(hi>lo)
    lo,hi,pct = lo.where(good),hi.where(good),pct.where(good)
    h['width_price'] = hi-lo
    for k in (1,5):
        # Require every intervening calculation to be available (do not bridge gaps).
        ok = good.rolling(k+1).sum().eq(k+1)
        h[f'width_change_{k}d_pp'] = pct.diff(k).where(ok)
        h[f'width_price_change_{k}d'] = (hi-lo).diff(k).where(ok)
        h[f'lower_change_{k}d'] = lo.diff(k).where(ok)
        h[f'upper_change_{k}d'] = hi.diff(k).where(ok)
        delta=h[f'width_change_{k}d_pp']
        h[f'width_state_{k}d'] = np.select([delta>EPS_PP,delta<-EPS_PP,delta.notna()],['拡大','縮小','ほぼ横ばい'],default='比較不可')
    def move(v):
        return '上昇' if v>1e-9 else '下降' if v<-1e-9 else '横ばい'
    h['boundary_move_1d'] = [f'天井{move(u)}・床{move(l)}' if np.isfinite(u) and np.isfinite(l) else '比較不可' for u,l in zip(h.upper_change_1d,h.lower_change_1d)]
    slope=(pd.to_numeric(h.hs,errors='coerce')-pd.to_numeric(h.ls,errors='coerce')).where(good)
    h['fit_width_change_per_bar']=slope
    h['fit_width_direction']=np.select([slope>1e-9,slope<-1e-9,slope.notna()],['広がる傾斜','狭まる傾斜','平行'],default='計算不可')
    return h


def width_figure(h):
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=h.date,y=h.width_pct,mode='lines+markers',name='日別BOX幅%',connectgaps=False,line=dict(color='#64748b'),marker=dict(color=['#2563eb' if v is True or v==True else '#9ca3af' for v in h.valid])))
    fig.add_hline(y=3,line_dash='dash',line_color='#b45309',annotation_text='成立幅の下限 3%')
    fig.add_hline(y=25,line_dash='dot',line_color='#9ca3af',annotation_text='成立幅の上限 25%')
    fig.update_layout(template='plotly_white',height=300,margin=dict(l=10,r=15,t=20,b=30),yaxis_title='幅（%）',showlegend=False)
    fig.update_xaxes(type='category',categoryorder='array',categoryarray=h.date.tolist(),nticks=8)
    # Avoid compressing small widths with a distant threshold; y range includes actual data and 3%.
    mx=pd.to_numeric(h.width_pct,errors='coerce').max()
    fig.update_yaxes(range=[0,max(3.5,float(mx)*1.12) if pd.notna(mx) else 3.5])
    return fig


def summary(r):
    def fmt(k,unit='',signed=False):
        v=r.get(k,np.nan)
        return '比較不可' if pd.isna(v) else f'{v:+.2f}{unit}' if signed else f'{v:.2f}{unit}'
    return (f"幅 {fmt('width_pct','%')} ／ 前日比 {fmt('width_change_1d_pp','pt',True)}（{r.get('width_state_1d','比較不可')}）／ 5営業日前比 {fmt('width_change_5d_pp','pt',True)}（{r.get('width_state_5d','比較不可')}）\n"
            f"{r.get('boundary_move_1d','比較不可')}｜天井 {fmt('upper_change_1d','',True)}、床 {fmt('lower_change_1d','',True)}｜価格幅の前日差 {fmt('width_price_change_1d','',True)}\n"
            f"選択日の計算線：{r.get('fit_width_direction','計算不可')}（1本当たり価格幅の変化 {fmt('fit_width_change_per_bar','',True)}）")


def render_width(st,h,selected,key):
    st.markdown('**BOX幅の変化｜広がる・狭まる**')
    st.text(summary(selected))
    st.plotly_chart(width_figure(h),use_container_width=True,key=key)
    st.caption('青＝成立、薄灰＝未成立。幅%＝(天井−床)÷床×100。前日・5営業日前との差はパーセントポイント（pt）。±0.10pt以内をほぼ横ばいとする研究上の目安。価格幅の変化と幅%の変化は別。日々の再計算と、選択日1本の計算線の傾斜も別。未成立の幅は候補であり、拡大・縮小は売買や方向の保証ではありません。')

PROMPT='幅%の前日・5営業日前との差（pt）、価格幅、天井と床それぞれの変化、選択日の計算線の幅の傾斜を区別し、拡大・縮小と成立判定・株価の方向は別として初心者向けに解説してください。比較不可は推測しない。'
