"""Sector breadth comparison, independently of trading candidate filters."""
from datetime import timedelta
from io import BytesIO
import pandas as pd
import numpy as np
from price_data import acquire
from sector_members import official_us, compare, summary
from market_box import figure
from copy_ui import consultation
from engine import WINDOWS
from width_study import render_width
from darvas_final_ui import render as render_final
import plotly.graph_objects as go
from plotly.subplots import make_subplots

def darvas_figure(h):
    f=make_subplots(rows=2,cols=1,shared_xaxes=True,row_heights=[.77,.23],vertical_spacing=.04)
    f.add_trace(go.Candlestick(x=h.index,open=h.Open,high=h.High,low=h.Low,close=h.Close,increasing_line_color="#d62828",decreasing_line_color="#16834b",name="日足"),row=1,col=1)
    for _,z in h.dropna(subset=["darvas_box_id"]).groupby("darvas_box_id"):
        start=z.index[0]; end=z.index[-1]; top=float(z.darvas_top.iloc[0]); bottom=float(z.darvas_bottom.iloc[0])
        f.add_shape(type="rect",x0=start,x1=end if end>start else start+pd.Timedelta(hours=12),y0=bottom,y1=top,line=dict(color="#2563eb",width=2),fillcolor="rgba(37,99,235,.12)",layer="below",row=1,col=1)
    f.add_trace(go.Scatter(x=h.index,y=h.darvas_protective_floor,name="参考床",line=dict(color="#9333ea",dash="dot"),connectgaps=False),row=1,col=1)
    f.add_trace(go.Bar(x=h.index,y=h.Volume,marker_color=np.where(h.Close>=h.Open,"#d62828","#16834b"),name="出来高"),row=2,col=1)
    f.update_layout(template="plotly_white",height=510,margin=dict(l=15,r=15,t=25,b=15),legend=dict(orientation="h")); f.update_xaxes(rangeslider_visible=False); return f

LABELS=dict(ticker='銘柄',name='名称',sector='業種',weight='保有比率%',source_date='構成一覧日',status='状態',kind='形状',close='終値',lower='床',upper='天井',floor_gap_pct='床からの距離%',width_pct='幅%',width_change_1d_pp='前日差pt',width_change_5d_pp='5日前差pt',width_state_1d='前日幅変化',width_state_5d='5日前幅変化',boundary_move_1d='天井・床の前日変化',fit_width_direction='計算線の幅傾斜',cmf='CMF20',obv20='OBV20%',rvol='RVOL',return20_pct='20日株価騰落%',rs20_market='対市場RS20%',rs20_sector='対業種RS20%',prior_floor_state='前日固定床との関係',darvas_status='ダーバス参考状態',darvas_intraday='日中突破参考',darvas_top='参考天井',darvas_bottom='参考床',darvas_stack='前BOXとの方向',reason='比較不可理由')

def render(st,yf,region,sectors,benchmark,asof,expected,sessions,jpx_list,zip_data):
    st.header('34番｜全セクター・構成銘柄 BOX 比較研究')
    st.caption('売買候補で絞らず、取得対象をすべて表示。従来の傾斜BOXとダーバス参考水平BOXは別判定。')
    japan=region=='日本株'; k='members_'+region
    chosen=st.multiselect('対象業種（全選択可）',list(sectors),default=['1626.T'] if japan else ['XLC'],format_func=lambda t:f'{t} {sectors[t]}',key=k+'chosen')
    source=st.radio('構成銘柄の取得元',['JPX全内国株・17業種分類（ETF実保有ではない）','CSV実保有一覧（利用者確認）'] if japan else ['運用会社の公式ETF保有一覧','CSV実保有一覧（利用者確認）'],key=k+'source')
    up=st.file_uploader('ticker,name,sector,weight,source_date のCSV（後ろ2列は任意）',type=['csv'],key=k+'up') if source.startswith('CSV') else None
    if japan and not source.startswith('CSV'):
        jup=st.file_uploader('JPX一覧の手動指定（任意）',type=['xls','xlsx'],key=k+'jpup')
    else: jup=None
    with st.expander('独自BOXの研究設定（基本分類に影響しない）'):
        n=st.selectbox('独自BOX期間',WINDOWS,index=2,key=k+'n'); flat=st.checkbox('独自研究の水平帯モード',key=k+'flat')
        days=st.selectbox('独自BOX履歴の表示日数',[20,40,60],index=1,key=k+'days')
    retries=st.number_input('個別再取得上限（全選択業種合計）',0,500,20,key=k+'retry')
    st.caption('日本株全業種は数千銘柄になり得ます。通信制限・実行時間を考慮し、まず1業種ずつ。取得失敗も対象数に残ります。構成一覧日と株価基準日が異なる場合は当時の構成を保証しません。')
    key=(region,str(asof),tuple(chosen),source,n,flat,days,retries,up.getvalue() if up else None,jup.getvalue() if jup else None)
    if st.button('34番｜構成銘柄を取得して一括比較',key=k+'run',disabled=not chosen):
        st.session_state.pop(k+'result',None)
        chunks=[]; issues=[]; omitted=[]
        if source.startswith('CSV'):
            try:
                if up is None: raise ValueError('CSVを指定してください')
                f=pd.read_csv(BytesIO(up.getvalue()),dtype=str)
                f=f[['ticker','name','sector']+[c for c in ['weight','source_date'] if c in f]].copy()
                for c in ['ticker','sector']: f[c]=f[c].str.strip().str.upper()
                f=f[f.sector.isin(chosen)]
                if not f.ticker.str.fullmatch(r'[A-Z0-9.\-]+').fillna(False).all() or f.duplicated(['ticker','sector']).any(): raise ValueError('無効・重複銘柄あり')
                if 'weight' not in f: f['weight']=np.nan
                if 'source_date' not in f: f['source_date']='不明'
                f['weight']=pd.to_numeric(f.weight,errors='coerce')
                for sec in chosen:
                    a=f[f.sector==sec].copy()
                    if a.empty: issues.append((sec,'CSV内の該当銘柄なし')); continue
                    if a.weight.isna().any() or not 80<=a.weight.sum()<=105 or (a.weight<0).any(): a['weight']=np.nan
                    chunks.append(a)
            except Exception as e: issues.append(('CSV',str(e)))
        elif japan:
            try:
                f,stamp=jpx_list(jup.getvalue() if jup else None)
                for sec in chosen:
                    a=f[f.sector==sec][['ticker','name','sector']].copy()
                    if a.empty: issues.append((sec,'該当銘柄なし')); continue
                    a['weight']=np.nan; a['source_date']=stamp; chunks.append(a)
            except Exception as e: issues.append(('JPX',str(e)))
        else:
            for sec in chosen:
                try:
                    a,ex=official_us(sec); chunks.append(a); omitted.extend((sec,v) for v in ex)
                except Exception as e: issues.append((sec,str(e)))
        if chunks:
            members=pd.concat(chunks,ignore_index=True)
            progress=st.empty()
            with st.spinner('価格取得・全銘柄の共通条件BOX計算'):
                data,fail,log=acquire(yf,benchmark,chosen,members.ticker.tolist(),asof-timedelta(days=1050),asof+timedelta(days=1),expected,sessions,int(retries),progress.write)
                table,hist=compare(members,data,fail,benchmark,expected,sessions,n,flat,days)
            progress.empty()
        else: table=pd.DataFrame(); hist={}; log=[]
        st.session_state[k+'result']=(key,table,hist,issues,omitted,log)
    result=st.session_state.get(k+'result')
    if not result or result[0]!=key: return
    _,table,hist,issues,omitted,log=result
    if issues: st.warning('一覧取得不足：全業種の比較完了ではありません。'); st.dataframe(pd.DataFrame(issues,columns=['業種','理由']),hide_index=True)
    if table.empty: st.error('構成銘柄を取得できませんでした'); return
    if 'source_date' in table:
        st.write('構成一覧日：'+ '、'.join(str(x) for x in table.source_date.fillna('不明').unique()))
        if any(str(x)!=str(expected.date()) for x in table.source_date.fillna('不明').unique()): st.warning('構成一覧日が基準日と異なる、または不明です。当時の全構成銘柄としては扱えません。')
    prefix=f'【BOX & RS v2.0.0 基本ルール研究】{region}｜株価基準日 {expected.date()}｜{source}｜独立価格照合なし\n取得不足 {issues} 非株式等除外 {len(omitted)}\n構成一覧日と株価日を区別。\n'
    render_final(st,table,prefix,k,zip_data,expected)
    st.subheader('37番｜固定ダーバスBOX・実際の日足')
    choices=[t for t in table.ticker.unique() if 'darvas:'+t in hist]
    if choices:
        t0=st.selectbox('基本BOXを確認する銘柄',choices,key=k+'basic_stock')
        hh=hist['darvas:'+t0].tail(100)
        st.plotly_chart(darvas_figure(hh),use_container_width=True,key=k+'basic_graph')
        st.caption('青いBOXは確定日以後だけ描画。突破当日の旧BOXを残す。破線は過去突破後の参考床。')
        consultation(st,'基本BOX個別相談コピー',prefix+t0+'\n'+table[table.ticker==t0].to_csv(index=False)+'\n【日足・確定BOX履歴】\n'+hh.tail(40).to_csv()+'\n先人の基本判定と独自指標を区別。','固定床・天井と形成過程を確認')
    with st.expander('従来の独自BOX研究を表示（基本分類には使わない）'):
        _legacy_render(st,table,hist,issues,omitted,log,region,expected,n,source,sectors,k,zip_data)

def _legacy_render(st,table,hist,issues,omitted,log,region,expected,n,source,sectors,k,zip_data):
    agg=summary(table); st.write('**業種ごとの広がり・形状・床割れ**'); st.dataframe(agg.round(3),hide_index=True,use_container_width=True)
    st.caption('20日株価騰落プラスと、対市場・対業種RSプラスを別に集計。RSプラスでも株価は下がり得ます。')
    st.caption('保有比率は元の一覧に対する合計（再正規化なし）。不明は空欄。未成立は成立BOXの床割れ件数に含めない。比較不可は分母から黙って外さない。')
    st.caption('ダーバス参考＝3日確認した水平境界を固定し日中・終値突破を別表示する近似。連続252日以上を必要とし、取得済み連続履歴の先頭から順次計算。原典の売買・銘柄選択を完全再現しない。')
    prefix=f'【BOX & RS v2.0.0 構成株比較】{region}｜株価基準日 {expected.date()}｜{n}日共通｜{source}｜独立価格照合なし\n取得不足 {issues}\n構成一覧日と株価日を区別。\n'
    consultation(st,'35番｜全業種集計相談コピー',prefix+agg.to_csv(index=False)+'\n床割れと未成立、件数と保有比率、ダーバス参考と独自BOXを分けて解説。','36番で対象業種の個別株を比較')
    sec=st.selectbox('詳細比較する業種',agg.sector.tolist(),format_func=lambda t:f'{t} {sectors[t]}',key=k+'detail')
    sub=table[table.sector==sec].copy(); view=sub.reindex(columns=LABELS).rename(columns=LABELS)
    st.dataframe(view.round(3),hide_index=True,use_container_width=True)
    # Split copy to avoid oversized mobile clipboard. Full CSV in ZIP.
    block=st.selectbox('相談用の分割（20銘柄ずつ、全件収録）',list(range((len(sub)+19)//20)),format_func=lambda i:f'{i+1} / {(len(sub)+19)//20}',key=k+'block')
    consultation(st,'36番｜業種内の個別BOX比較相談コピー',prefix+f'{sec}｜{block+1}/{(len(sub)+19)//20}分割\n'+sub.iloc[block*20:(block+1)*20].reindex(columns=LABELS).round(5).to_csv(index=False)+'\n形状・幅・前日固定床・RS・CMF/OBV・比較不可を区別。','37番で個別グラフ')
    available=[t for t in sub.ticker if t in hist and not hist[t].empty]
    if available:
        st.subheader('37番｜個別BOXグラフ（横並び・詳細）')
        show=st.multiselect('並べて見る銘柄（最大6）',available,default=available[:min(4,len(available))],max_selections=6,key=k+'charts')
        for i in range(0,len(show),2):
            cols=st.columns(2)
            for col,t in zip(cols,show[i:i+2]):
                h=hist[t]; fig=figure(h,h.iloc[-1]); fig.update_layout(title=t,height=340); fig.update_yaxes(title='株価'); col.plotly_chart(fig,use_container_width=True,key=k+'grid'+t)
        t=st.selectbox('詳細銘柄',available,key=k+'stock'); h=hist[t]; a=h.iloc[-1]
        st.plotly_chart(figure(h,a),use_container_width=True,key=k+'day'); render_width(st,h,a,k+'width')
        st.plotly_chart(figure(h,a,True,True),use_container_width=True,key=k+'fit')
        consultation(st,'37番｜個別詳細相談コピー',prefix+t+'\n'+sub[sub.ticker==t].to_csv(index=False)+'\n'+h.to_csv(index=False),'床・天井と反発を確認')
    files={'sector_summary.csv':agg.to_csv(index=False).encode('utf-8-sig'),'sector_members.csv':table.to_csv(index=False).encode('utf-8-sig'),'source_failures.csv':pd.DataFrame(issues,columns=['sector','reason']).to_csv(index=False).encode('utf-8-sig'),'source_exclusions.csv':pd.DataFrame(omitted,columns=['sector','name']).to_csv(index=False).encode('utf-8-sig'),'price_log.csv':pd.DataFrame(log).to_csv(index=False).encode('utf-8-sig'),'study.txt':prefix}
    for t,h in hist.items(): files['history/'+t.replace(':','_')+'.csv']=h.to_csv(index=t.startswith('darvas:')).encode('utf-8-sig')
    st.download_button('38番｜全銘柄の比較結果ZIP保存',zip_data(files),f'box200_members_{expected.date()}.zip',key=k+'zip')

