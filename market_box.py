"""Market/sector ETF BOX research; same engine as individual shares."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from engine import box, indicators, aligned_return, WINDOWS
from copy_ui import consultation
from width_study import annotate, render_width, PROMPT


def history(d, n, days, sessions=None, flat=False):
    """Each row uses only earlier n bars; assessment bar never fits boundaries."""
    ind=indicators(d)
    rows=[]
    for i in range(max(0,len(d)-days-5),len(d)):
        dt=d.index[i]; r=d.iloc[i]; result=None; why=''
        if i<n: why='計算履歴不足'
        elif sessions is not None and len(sessions[(sessions>=d.index[i-n])&(sessions<=dt)].difference(d.index[i-n:i+1])): why='計算期間に取引日欠損'
        elif d.Close.iloc[i-n:i+1].pct_change().abs().max()>.40: why='価格急変・要確認'
        else:
            result=box(d.iloc[i-n:i+1],n,flat)
            if result is None: why='上下限計算不可'
        row=dict(date=dt.date().isoformat(),open=r.Open,high=r.High,low=r.Low,close=r.Close,volume=r.Volume,cmf=ind.CMF.iloc[i],obv20=ind.OBV20.iloc[i],rvol=ind.RVOL.iloc[i])
        if result is None: row.update(status=why,valid=None)
        else:
            row.update(result,fit_start=d.index[i-n].date().isoformat(),fit_end=d.index[i-1].date().isoformat())
            row['status']='未成立' if not result['valid'] else '上限超え' if result['position']>100 else '下限割れ' if result['position']<0 else '成立・範囲内'
        rows.append(row)
    return annotate(pd.DataFrame(rows)).tail(days).reset_index(drop=True)


def overview(data,names,benchmark,expected,n,sessions,flat=False):
    rows=[]; histories={}
    for t,name in names.items():
        row=dict(ETF=t,名称=name)
        d=data.get(t)
        if d is None or d.empty or d.index[-1]!=pd.Timestamp(expected):
            rows.append(dict(row,status='未取得・基準日不一致')); continue
        h=history(d,n,1,sessions,flat); histories[t]=h
        row.update(h.iloc[-1].to_dict())
        row['RS20']=aligned_return(d,data.get(benchmark),20) if t!=benchmark else 0.
        rows.append(row)
    return pd.DataFrame(rows),histories


def figure(h,selected,show_unformed=True,fitted=False):
    fig=go.Figure(); x=h.date.tolist()
    if fitted and pd.notna(selected.get('lower')) and (selected.get('valid') or show_unformed):
        n=int(selected['window']); idx=x[-n-1:]; off=np.arange(-len(idx)+1,1)
        color='#2563eb' if selected['valid'] else '#9ca3af'
        fill='rgba(37,99,235,.15)' if selected['valid'] else 'rgba(156,163,175,.22)'
        lo=selected['lower']+selected['ls']*off; hi=selected['upper']+selected['hs']*off
        fig.add_trace(go.Scatter(x=idx,y=lo,mode='lines',line=dict(color=color,width=2),name='計算した床'))
        fig.add_trace(go.Scatter(x=idx,y=hi,mode='lines',line=dict(color=color,width=2),fill='tonexty',fillcolor=fill,name='計算した天井'))
    elif not fitted:
        seen=set()
        for i,r in h.iterrows():
            if pd.isna(r.get('lower')) or pd.isna(r.get('valid')): continue
            valid=bool(r['valid'])
            if not valid and not show_unformed: continue
            label='成立BOX' if valid else '未成立BOX'; color='#2563eb' if valid else '#9ca3af'
            fig.add_trace(go.Bar(x=[r.date],y=[r.upper-r.lower],base=[r.lower],width=.86,marker=dict(color='rgba(37,99,235,.20)' if valid else 'rgba(156,163,175,.22)',line=dict(color=color,width=1)),name=label,legendgroup=label,showlegend=label not in seen,hovertemplate='床 %{base:.2f}<br>幅 %{y:.2f}<extra></extra>')); seen.add(label)
    fig.add_trace(go.Candlestick(x=x,open=h.open,high=h.high,low=h.low,close=h.close,increasing_line_color='#dc2626',decreasing_line_color='#15803d',name='日足'))
    fig.update_layout(template='plotly_white',height=510,margin=dict(l=10,r=12,t=20,b=20),legend=dict(orientation='h',y=-.16),barmode='overlay',xaxis_rangeslider_visible=False)
    fig.update_xaxes(type='category',categoryorder='array',categoryarray=x,nticks=7); fig.update_yaxes(title='ETF価格',autorange=True)
    return fig


def render(st,data,sectors,refs,benchmark,sessions,region,expected,version,namespace,csv_bytes):
    st.subheader('32番｜市場・全セクター BOX 一覧相談')
    st.caption('個別株と同じBOX計算。市場・業種ETFには個別株のRS売買条件を適用しません。基準日当日の足は天井・床の計算に含めません。')
    k=namespace+'_marketbox_'; n=st.selectbox('BOX計算期間（営業日）',list(WINDOWS),index=2,key=k+'n')
    flat=st.checkbox('水平帯モデルで計算（通常は傾き判定）',key=k+'flat')
    names={benchmark:'市場代表・'+refs.get(benchmark,benchmark),**sectors,**{t:v for t,v in refs.items() if t!=benchmark and t not in sectors}}
    table,available=overview(data,names,benchmark,expected,n,sessions,flat)
    cols=['ETF','名称','status','kind','close','lower','upper','width_pct','width_change_1d_pp','width_state_1d','width_change_5d_pp','width_state_5d','boundary_move_1d','position','box_score','cmf','obv20','rvol','RS20']
    labels=dict(status='状態',kind='形状',close='終値',lower='床',upper='天井',width_pct='幅%',width_change_1d_pp='前日差pt',width_state_1d='前日幅変化',width_change_5d_pp='5日前差pt',width_state_5d='5日前幅変化',boundary_move_1d='天井・床の前日変化',position='位置%',box_score='形状点',cmf='CMF20',obv20='OBV20%',rvol='RVOL',RS20='対市場RS20%')
    view=table.reindex(columns=cols).rename(columns=labels)
    st.dataframe(view.round(3),hide_index=True,use_container_width=True)
    states=table.reindex(columns=['ETF','width_state_1d','width_state_5d']); sector_states=states.loc[states.ETF.isin(sectors)]
    for col,label in [('width_state_1d','前日比'),('width_state_5d','5営業日前比')]:
        counts=sector_states[col].fillna('比較不可').value_counts(); st.write(label+'｜全業種の幅：'+' ／ '.join(f'{a} {counts.get(a,0)}業種' for a in ['拡大','縮小','ほぼ横ばい','比較不可']))
    prefix=f'【BOX & RS v{version} 市場・業種BOX研究】\n{region}｜基準日 {expected.date()}｜{n}営業日｜'+('水平帯' if flat else '傾き判定')+'｜調整株価・独立照合なし\n'
    report=prefix+'【市場・全業種・主要指数ETF】\n'+table.round(6).to_csv(index=False)+'\n市場代表と各業種の成立・未成立・上限超え・下限割れを区別し、回復の広がりを初心者向けに説明してください。未取得は判定しない。研究用・売買指示ではない。'+PROMPT
    consultation(st,'32番｜市場・全セクターBOX相談コピー',report,'33番でETFを選んで詳細相談')
    files={'market_box_overview.csv':csv_bytes(table),'market_box_overview_consultation.txt':report}
    if not available: return files
    st.subheader('33番｜市場・セクター BOX グラフと詳細相談')
    t=st.selectbox('市場・業種・主要指数ETFを選択',list(available),format_func=lambda t:f'{t}｜{names[t]}',key=k+'ticker')
    days=st.selectbox('グラフ・相談履歴の営業日数',[20,40,60,100],index=1,key=k+'days')
    show=st.checkbox('未成立BOXも表示（薄い灰色）',value=True,key=k+'show')
    d=data[t]; h=history(d,n,max(days,n+1),sessions,flat); choices=h.date.tail(days).tolist()[::-1]
    date=st.selectbox('拡大・計算根拠を確認する判定日',choices,key=k+'date')
    selected=h.loc[h.date==date].iloc[0].to_dict(); fit_data=history(d.loc[:pd.Timestamp(date)],n,n+1,sessions,flat)
    st.plotly_chart(figure(h.tail(days).reset_index(drop=True),selected,show),use_container_width=True,key=k+'daily')
    st.caption('日別の青・灰色の帯はその日に計算した床と天井。')
    render_width(st,h.tail(days),selected,k+'width')
    st.plotly_chart(figure(fit_data,selected,show,True),use_container_width=True,key=k+'fit')
    st.caption('下図は選択判定日から過去に延長した計算線。過去当時の成立を意味しません。青＝成立、灰＝未成立、赤＝陽線、緑＝陰線。')
    checks=['kind','width_pct','low_touches','high_touches','alternations','inside','box_score','status','fit_start','fit_end']
    st.write('選択日：'+date+'｜'+str(selected.get('status','判定不可')))
    st.dataframe(pd.DataFrame([selected]).reindex(columns=checks).round(4),hide_index=True,use_container_width=True)
    raw=d.loc[:pd.Timestamp(date)].tail(n+1).reset_index(names='date')
    # Include selected fitting window even when selected date is earlier than shown history.
    detail=prefix+f'ETF {t}｜{names[t]}｜選択判定日 {date}\n【判定日の計算結果】\n'+pd.DataFrame([selected]).round(8).to_csv(index=False)+'\n【日別BOX・日足・指標履歴】\n'+h.tail(days).round(8).to_csv(index=False)+'\n【判定日の計算用日足（最後の1本は判定のみ）】\n'+raw.round(8).to_csv(index=False)+'\n日足に日別BOXを重ね、成立は青、未成立は薄灰、陽線は赤、陰線は緑で表示してください。選択日の計算線も過去の足に重ね、幅・接触回数・交互訪問・終値の許容範囲内比率を説明してください。上限超えと新しいBOXの定着は別。研究用・売買指示ではない。'+PROMPT
    consultation(st,'33番｜市場・セクターBOX詳細グラフ相談コピー',detail,'ChatGPTへ貼り付けて図と解説を相談')
    files.update({'market_box_selected_history.csv':csv_bytes(h.tail(days)),'market_box_selected_fit_ohlcv.csv':csv_bytes(raw),'market_box_selected_consultation.txt':detail})
    return files
