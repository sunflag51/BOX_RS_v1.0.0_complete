"""Streamlit market panel; independently callable without scanning individual shares."""
from datetime import timedelta
import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from market_detail import *
from copy_ui import consultation
from market_box import render as render_market_box
from macro_consult import market_news_request
from recovery import direction, stage_history, counts, lead_table
from darvas_study import checked_history
from sector_ui import darvas_figure

COLORS={S1:'#e3b44c',S2:'#d62828',S3:'#dd8b36',S4:'#16834b',UNKNOWN:'#a3a3a3'}

def style(fig,height=340):
    fig.update_layout(template='plotly_white',height=height,margin=dict(l=12,r=12,t=35,b=12),legend=dict(orientation='h',y=-.18),hovermode='x unified',xaxis_rangeslider_visible=False)
    return fig

def pricefig(d,w,days):
    x=d.tail(days); c=d.Close
    fig=make_subplots(rows=2,cols=1,shared_xaxes=True,row_heights=[.72,.28],vertical_spacing=.06,subplot_titles=['日足と移動平均線','市場ETFのCMF20（売買圧力の参考）'])
    fig.add_trace(go.Candlestick(x=x.index,open=x.Open,high=x.High,low=x.Low,close=x.Close,increasing_line_color='#d62828',decreasing_line_color='#16834b',name='市場ETF'),row=1,col=1)
    for n,color in [(20,'#d29c25'),(50,'#3478b9'),(200,'#7859a6')]:
        fig.add_trace(go.Scatter(x=x.index,y=c.rolling(n).mean().reindex(x.index),name=f'{n}日線',line=dict(color=color,width=1.5)),row=1,col=1)
    hi=c.shift().rolling(20).max().reindex(x.index); lo=c.shift().rolling(20).min().reindex(x.index)
    fig.add_trace(go.Scatter(x=x.index,y=hi,name='直前20日終値高値',line=dict(dash='dot',color='#bd4242')),row=1,col=1)
    fig.add_trace(go.Scatter(x=x.index,y=lo,name='直前20日終値安値',line=dict(dash='dot',color='#16834b')),row=1,col=1)
    fig.add_trace(go.Scatter(x=x.index,y=indicators(d).CMF.reindex(x.index),name='CMF20',line=dict(color='#3478b9')),row=2,col=1); fig.add_hline(y=0,line_dash='dot',row=2,col=1)
    fig.update_xaxes(rangeslider_visible=False); return style(fig,540)

def weekfig(w,weeks):
    x=w.tail(weeks); fig=make_subplots(rows=2,cols=1,shared_xaxes=True,row_heights=[.72,.28],vertical_spacing=.08,subplot_titles=['確定週足・30週線・ステージ','30週線の4週変化率（%）'])
    fig.add_trace(go.Candlestick(x=x.Actual,open=x.Open,high=x.High,low=x.Low,close=x.Close,increasing_line_color='#d62828',decreasing_line_color='#16834b',name='確定週足'),row=1,col=1)
    fig.add_trace(go.Scatter(x=x.Actual,y=x.MA30,name='30週線',line=dict(color='#3478b9',width=2)),row=1,col=1)
    for label,color in COLORS.items():
        z=x[x.Stage==label]; fig.add_trace(go.Scatter(x=z.Actual,y=z.Close,mode='markers',marker=dict(color=color,size=8),name=label),row=1,col=1)
    fig.add_trace(go.Bar(x=x.Actual,y=x.Slope,marker_color=[COLORS[s] for s in x.Stage],name='30週線傾き'),row=2,col=1)
    for y in [0]: fig.add_hline(y=y,line_dash='dot',row=2,col=1)
    fig.update_xaxes(rangeslider_visible=False); return style(fig,560)

def comparefig(data,names,benchmark,days=63,relative=False):
    m=data[benchmark].Close.tail(days+1); fig=go.Figure()
    for t,name in names.items():
        if t not in data: continue
        c=data[t].Close.reindex(m.index); z=c/m if relative else c
        if z.isna().any() or z.empty: continue
        fig.add_trace(go.Scatter(x=z.index,y=z/z.iloc[0]*100,name=name))
    fig.add_hline(y=100,line_dash='dot'); return style(fig,360)

def breadth_history(data,names,benchmark):
    m=data[benchmark].Close; frames=[]
    for t in names:
        if t not in data: continue
        c=data[t].Close.reindex(m.index)
        frames.append((c>c.rolling(50).mean()).where(c.rolling(50).count()==50).rename(t))
    if not frames: return pd.DataFrame(index=m.index,columns=['率','有効'])
    a=pd.concat(frames,axis=1); return pd.DataFrame({'率':a.astype(float).mean(axis=1)*100,'有効':a.count(axis=1)})

def render(st,data,fail,sectors,refs,benchmark,sessions,region,expected,version,zip_data,csv_bytes,namespace,vol=None,vol_error='',stocks=None):
    m=data[benchmark]; w=weekly_regime(m,sessions); s=stats(m); lab=w.Stage.iloc[-1] if len(w) else UNKNOWN
    sector=universe(data,sectors,benchmark); ref=universe(data,refs,benchmark); b=breadth(sector); risk=risk_status(m,w,sector)
    st.header('市場の健康診断｜なぜ今このステージなのか')
    st.caption(f'{region}｜確定日 {expected.date()}｜市場代表ETF {benchmark}｜調整株価・基本検査済（独立照合なし）')
    st.subheader(lab)
    c1,c2=st.columns(2); c1.metric('当日騰落率',f'{s["1日%"]:+.2f}%'); c2.metric('20日騰落率',f'{s["20日%"]:+.2f}%'); c1.metric('252日終値高値から',f'{s["252日高値乖離%"]:+.2f}%'); c2.metric('50日線から',f'{s["50日線乖離%"]:+.2f}%')
    explanation={S1:'下降後、30週線の水平化・底固め候補。',S2:'確定週の価格と30週線の方向から上昇形と判断。抵抗線・出来高の確認は別途必要です。',S3:'上昇後、30週線が水平化・失速する候補。',S4:'確定週終値が30週線より下で30週線も下降方向。',UNKNOWN:'履歴不足、または価格と30週線の方向が混在。チャート確認が必要です。'}
    st.write(explanation[lab]); st.caption('ワインスタイン原典の考え方に基づく機械的な形状候補。抵抗・支持の裁量判断を完全再現しません。独自±1%は基本判定に使いません。')
    if len(w):
        r=w.iloc[-1]; c1,c2=st.columns(2); c1.metric('確定週終値',f'{r.Close:,.2f}'); c2.metric('30週線',f'{r.MA30:,.2f}'); c1.metric('週終値と30週線の距離',f'{r.Gap:+.2f}%'); c2.metric('30週線の前週変化',f'{r.MAChange1:+.3f}%')
        st.write(f'最終確定週：{r.Actual.date()}｜基本判定理由：{r.StageReason}')
        reason=pd.DataFrame([['週終値と30週線の距離%',r.Gap],['30週線前週変化%',r.MAChange1],['30週線4週変化%（補助）',r.Slope],['直前12週高値（機械的参考抵抗）',r.Resistance12],['直前12週安値（機械的参考支持）',r.Support12],['週出来高比（前4週平均）',r.WeeklyRVOL]],columns=['確認項目','実測値'])
        st.dataframe(reason.round(3),hide_index=True,use_container_width=True)
        st.caption('抵抗・支持の12週、出来高の4週平均は参考の実装設定。第2形状候補と実際のベース突破・出来高確認は別。')
    else: reason=pd.DataFrame()
    phase,signals=direction(m,w,sector,vol)
    with st.expander('独自の補助研究（基本判定には不使用）'):
        st.write('旧±1%判定：'+(str(w.LegacyStage.iloc[-1]) if len(w) else UNKNOWN)); st.write(phase)
        st.dataframe(signals.round(3),hide_index=True,use_container_width=True)
        st.write('日足警戒（独自）: '+risk)
    days=st.selectbox('グラフ期間（営業日）',[63,126,252,504],index=2,key=namespace+'_days')
    st.plotly_chart(pricefig(m,w,days),use_container_width=True,key=namespace+'_daily')
    if not w.empty: st.plotly_chart(weekfig(w,max(40,days//5)),use_container_width=True,key=namespace+'_weekly')
    if len(w):
        with st.expander('新旧判定の週別比較（旧判定は相談用）'):
            st.dataframe(w[['Actual','Close','MA30','MAChange1','Slope','Gap','ResistanceBreak','WeeklyRVOL','Stage','LegacyStage','StageReason']].tail(max(40,days//5)).round(3),hide_index=True,use_container_width=True)
    st.caption('週足の色付き点が確定週ごとの市場ステージ。赤＝上昇候補、橙＝失速候補、緑＝下降候補、黄＝底固め候補。日足の20日高安は単純な終値高安で、個別BOX上限とは別。')
    st.subheader('市場全体に上昇が広がっているか')
    st.dataframe(b.round(2),hide_index=True,use_container_width=True)
    row=b.iloc[0]; st.write(f'当日上昇は {row["成立"]}/{row["有効"]} 有効業種（全 {len(sectors)} 業種）。未取得は下落として数えません。これは業種ETFの比率であり、全上場株の騰落銘柄数ではありません。')
    bh=breadth_history(data,sectors,benchmark).tail(days); fig=go.Figure(); fig.add_trace(go.Scatter(x=bh.index,y=bh['率'].where(bh['有効']==len(sectors)),name='全業種比較可能日の50日線上比率',line=dict(color='#3478b9'))); fig.add_trace(go.Scatter(x=bh.index,y=bh['率'].where(bh['有効']!=len(sectors)),name='部分取得・参考',line=dict(dash='dot',color='#999'))); fig.add_hline(y=50,line_dash='dot'); fig.update_yaxes(range=[0,100]); st.plotly_chart(style(fig,300),use_container_width=True,key=namespace+'_breadth')
    st.dataframe(sector.round(2),hide_index=True,use_container_width=True)
    st.plotly_chart(comparefig(data,sectors,benchmark,63,True),use_container_width=True,key=namespace+'_sector')
    st.caption('63営業日前=100の対市場RS。100より上でも実際の株価が下落する場合があります。')
    st.subheader('市場・全業種のダーバス固定BOX（基本）')
    fixed=[]; fixed_hist={}
    for code,name in {benchmark:refs.get(benchmark,benchmark),**sectors,**refs}.items():
        try:
            hh=checked_history(data.get(code),sessions,expected); fixed_hist[code]=data[code].join(hh,how='inner')
            a=hh.iloc[-1]; fixed.append({'ETF':code,'名称':name,'終値':data[code].Close.iloc[-1],**a.to_dict()})
        except Exception as e: fixed.append({'ETF':code,'名称':name,'darvas_status':'比較不可','理由':str(e)})
    fixed_table=pd.DataFrame(fixed)
    st.dataframe(fixed_table.reindex(columns=['ETF','名称','終値','darvas_status','darvas_top','darvas_bottom','darvas_stack','darvas_candidate_top','darvas_protective_floor','理由']).round(3),hide_index=True,use_container_width=True)
    if fixed_hist:
        chosen=st.selectbox('固定BOXのETF',list(fixed_hist),key=namespace+'_fixed_etf')
        st.plotly_chart(darvas_figure(fixed_hist[chosen].tail(100)),use_container_width=True,key=namespace+'_fixed_chart')
    with st.expander('従来の独自市場BOX・幅研究（基本判定とは別）'):
        box_files=render_market_box(st,data,sectors,refs,benchmark,sessions,region,expected,version,namespace,csv_bytes)
    box_files['darvas_market.csv']=csv_bytes(fixed_table)
    for code,hh in fixed_hist.items(): box_files['darvas_market_history_'+code+'.csv']=csv_bytes(hh.reset_index(names='date'))
    st.subheader('主要指数の比較（連動ETF）')
    st.dataframe(ref.round(2),hide_index=True,use_container_width=True)
    st.plotly_chart(comparefig(data,refs,benchmark,63),use_container_width=True,key=namespace+'_ref')
    st.caption('主要指数の連動ETFの配当・分割調整価格を使用。厳密な指数値とは異なります。日本は4種、米国は4種＋均等加重S&P500。')
    if vol is not None and len(vol):
        v=vol.iloc[-1]; st.metric('VIX（米国・日次確定値）',f'{v:.2f}',f'{v-vol.iloc[-2]:+.2f} pt（前回取得値比）' if len(vol)>1 else None); st.write('警戒目安：'+('30以上・強い不安' if v>=30 else '23以上・警戒' if v>=23 else '20以上・注意' if v>=20 else '20未満・相対的に低い'))
        vf=go.Figure(go.Scatter(x=vol.tail(days).index,y=vol.tail(days),name='VIX')); vf.add_hline(y=23,line_dash='dot'); vf.add_hline(y=30,line_dash='dot'); st.plotly_chart(style(vf,280),use_container_width=True,key=namespace+'_vix')
    elif region=='米国株': st.warning('VIX未取得：'+(vol_error or '市場専用分析で取得できます。'))
    else: st.caption('日本の恐怖指数（日経平均VI）はこの版では自動取得しません。公式値は https://indexes.nikkei.co.jp/nkave/index/profile?idx=nk225vi で確認できます。米国VIXを日本市場の判定に流用しません。')
    if stocks is not None and len(stocks):
        st.subheader('探索対象の個別株の広がり（全市場ではない）')
        stock_b=breadth(universe(data,stocks,benchmark)); st.dataframe(stock_b.round(2),hide_index=True,use_container_width=True)
    hist_table,hist_detail=stage_history(data,{benchmark:refs.get(benchmark,benchmark),**sectors},benchmark,sessions)
    leaders=lead_table(hist_table,benchmark,sectors)
    st.subheader('27番｜全業種の週別・月別ステージと先行回復')
    st.caption('同じ基本形状候補ルールを業種にも適用。第3でも先行して第2になる業種を表示。初回・欠損直後の第2は新規移行と断定しません。')
    st.dataframe(leaders,hide_index=True,use_container_width=True)
    monthly=hist_table.groupby(hist_table.index.to_period('M')).tail(1)
    if len(monthly):
        hist_period=st.selectbox('比較期間（月）',[6,12,24],index=1,key=namespace+'_stage_months')
        st.dataframe(monthly.tail(hist_period).replace({S1:'第1・底固め',S2:'第2・上昇',S3:'第3・方向転換',S4:'第4・下降'}),use_container_width=True)
        st.caption('各月の最終確定週。選択基準日が月途中の場合は途中月。取得不足は判定保留。')
    sc=counts(hist_table.drop(columns=[benchmark])); fig=go.Figure()
    for col in ['第2銘柄数','新規第2移行数','有効銘柄数']:
        fig.add_trace(go.Scatter(x=sc.tail(52).index,y=sc[col].tail(52),name=col))
    st.plotly_chart(style(fig,330),use_container_width=True,key=namespace+'_stage_counts')
    stock_counts=None; stock_detail=None
    if stocks is not None and len(stocks):
        if st.checkbox('探索対象個別株の週別第2移行数も計算（処理負荷あり）',key=namespace+'_stock_stage'):
            with st.spinner('個別株の確定週履歴を計算中'):
                stk,stock_detail=stage_history(data,stocks,benchmark,sessions); stock_counts=counts(stk)
            st.line_chart(stock_counts[['第2銘柄数','新規第2移行数','有効銘柄数']].tail(52))
            st.dataframe(stock_counts.tail(12),use_container_width=True)
            st.caption('取得済みの探索対象のみ。業種と同じ補助週足ルールであり、従来の個別BOX判定とは異なります。現在の銘柄一覧を過去に適用するため生存者バイアスがあります。')
    consultation(st,'28番｜ステージ方向・先行業種相談コピー',f'【{region}｜{expected.date()}｜{lab}】\n補助判定 {phase}\n'+signals.round(3).to_csv(index=False)+'\n【先行業種】\n'+leaders.to_csv(index=False)+'\n【直近12週】\n'+hist_table.tail(12).to_csv()+'\n確定週判定と日足補助判定を分け、回復の広がりと下落リスクを初心者向けに説明してください。売買指示ではありません。','ChatGPTへ貼り付け')
    st.subheader('独自研究｜ステージ別20日水平帯突破（ダーバスとは別）')
    current_box=box(m,20,True)
    if current_box and current_box['valid']:
        st.write(f"現在の市場ETF水平BOX：下限 {current_box['lower']:,.2f} ／ 上限 {current_box['upper']:,.2f} ／ 現在位置 {current_box['position']:.1f}%（0=下限、100=上限）")
    else: st.info('現在の市場ETFは従来の水平20日BOXの有効条件を満たしていません。無理にBOX上限を決めません。')
    st.write('従来の水平型20日BOXが有効で、当日終値が直前20日から計算した固定上限を初めて超えた日を集計します。10営業日後の終値が固定上限より上かを調べます。市場ETFと業種ETFの研究であり、個別株の勝率ではありません。')
    histkey=namespace+'_events'; signature=(region,str(expected),tuple(sorted(data)),tuple((t,len(data[t])) for t in sorted(data)))
    years=st.selectbox('検証期間（営業日）',[126,252,504],index=1,key=namespace+'_histdays')
    if st.button('26番｜ステージ別BOX突破を検証',key=namespace+'_run'):
        with st.spinner('市場・業種ETFの過去BOXを検証中'):
            events=box_events(data,{benchmark:refs.get(benchmark,benchmark),**sectors},benchmark,sessions,years)
            st.session_state[histkey]=(signature,years,events)
    events=None; es=None
    if histkey in st.session_state and st.session_state[histkey][:2]==(signature,years):
        events=st.session_state[histkey][2]; es=event_summary(events); st.dataframe(es.round(2),hide_index=True,use_container_width=True)
        st.caption('100ETF日あたり突破件数で、各ステージの継続期間と取得対象数の差を補正します（観測ETF日数＝有効な直前20日を含む日数、同一ETFの10日内再突破は重複除外）。20件未満は特に不確実。10日後未到来・欠損は分母に入れません。イベント同士には相関があり、売買コスト・約定は評価していません。')
        with st.expander('突破事例一覧'): st.dataframe(events.round(3),hide_index=True,use_container_width=True)
    report=f'【BOX & RS v{version} 市場全体相談】\n{region}｜確定日 {expected.date()}｜{benchmark}\n基本ステージ形状候補 {lab}\n独自日足警戒（相談用） {risk}\n{explanation[lab]}\n'+pd.Series(s).round(4).to_string()+'\n【週足条件】\n'+reason.to_csv(index=False)+'\n【業種の広がり】\n'+b.round(3).to_csv(index=False)+'\n【主要指数ETF】\n'+ref.round(3).to_csv(index=False)+'\n【業種ETF】\n'+sector.round(3).to_csv(index=False)+'\n【VIX】\n'+(str(vol.tail(5)) if vol is not None and len(vol) else vol_error or '対象外／未取得')+'\n【取得不足】\n'+str(fail)
    report+='\n【ダーバス基本BOX】\n'+fixed_table.round(4).to_csv(index=False)
    report+='\n【独自判定・相談専用】旧±1%判定：'+(str(w.LegacyStage.iloc[-1]) if len(w) else UNKNOWN)+'\n基本ステージと混同せず、抵抗突破・出来高・RS・CMF・OBVや日足警戒を補足解説。\n【直近週の新旧比較】\n'+w[['Actual','Close','MA30','MAChange1','Slope','Gap','Resistance12','Support12','WeeklyRVOL','Stage','LegacyStage','StageReason']].tail(26).to_csv(index=False)
    report+='\n【第3方向補助判定】\n'+phase+'\n'+signals.round(3).to_csv(index=False)+'\n【先行業種】\n'+leaders.to_csv(index=False)
    if es is not None: report+='\n【BOX検証】\n'+es.round(3).to_csv(index=False)
    # Both the clipboard and saved ZIP carry the same research request.
    previous=m.index[-2].date() if len(m)>1 else None
    news_report=market_news_request(region,expected.date(),previous,report)
    st.subheader('経済ニュースと市場の値動きを一緒に相談')
    st.info('24番で市場データと国別ニュース調査依頼を一括コピーできます。ChatGPTへ貼り付けると、ウェブ検索が利用できる場合に金融政策・経済指標・金利・為替・ニュースを照合します。このPythonアプリ自体はニュースを取得しません。')
    consultation(st,'24番｜市場全体・経済ニュース総合相談コピー',news_report,'ChatGPTへ貼り付け。26番で過去検証、25番で市場ZIP保存')
    files={'market_report.txt':report,'market_news_consultation.txt':news_report,'market_conditions.csv':csv_bytes(reason),'market_breadth.csv':csv_bytes(b),'market_sectors.csv':csv_bytes(sector),'market_indices.csv':csv_bytes(ref),'market_weekly.csv':csv_bytes(w.reset_index(names='週末ラベル')),'market_daily.csv':csv_bytes(m.reset_index(names='日付')),'breadth_history.csv':csv_bytes(bh.reset_index(names='日付'))}
    files.update({'direction.csv':csv_bytes(signals),'sector_stage_weekly.csv':csv_bytes(hist_table.reset_index()),'sector_stage_monthly.csv':csv_bytes(monthly.reset_index()),'sector_stage_detail.csv':csv_bytes(hist_detail),'sector_stage_counts.csv':csv_bytes(sc.reset_index()),'sector_stage_leaders.csv':csv_bytes(leaders)})
    if stock_counts is not None: files.update({'stock_stage_counts.csv':csv_bytes(stock_counts.reset_index()),'stock_stage_detail.csv':csv_bytes(stock_detail)})
    if es is not None: files.update({'box_events.csv':csv_bytes(events),'box_summary.csv':csv_bytes(es)})
    if vol is not None: files['vix.csv']=csv_bytes(vol.rename('VIX').rename_axis('日付').reset_index())
    files.update(box_files)
    st.download_button('25番｜市場全体結果ZIP保存',zip_data(files),f'market_{"JP" if region=="日本株" else "US"}_{expected.date()}.zip',mime='application/zip',key=namespace+'_download')
    return files
