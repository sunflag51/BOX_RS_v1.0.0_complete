from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
from pathlib import Path
from urllib.parse import urljoin
import zipfile
import re
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf
import requests
from bs4 import BeautifulSoup
import pandas_market_calendars as mcal
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from engine import clean, analyze, indicators, backtest, market_state, aligned_return, weekly, WINDOWS

VERSION='1.0.0'
BASE=Path(__file__).parent
JP_NAMES=['食品','エネルギー資源','建設・資材','素材・化学','医薬品','自動車・輸送機','鉄鋼・非鉄','機械','電機・精密','情報通信・サービスその他','電力・ガス','運輸・物流','商社・卸売','小売','銀行','金融（除く銀行）','不動産']
JP={f'{1617+i}.T':n for i,n in enumerate(JP_NAMES)}
US=dict(XLB='素材',XLC='通信サービス',XLE='エネルギー',XLF='金融',XLI='資本財',XLK='情報技術',XLP='生活必需品',XLRE='不動産',XLU='公益',XLV='ヘルスケア',XLY='一般消費財')
JPX='https://www.jpx.co.jp/markets/statistics-equities/misc/01.html'
JPX_FALLBACK='https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls'

@st.cache_data(ttl=3600,show_spinner=False)
def jpx_list(upload=None):
    if upload is None:
        resp=requests.get(JPX,timeout=20); resp.raise_for_status()
        soup=BeautifulSoup(resp.text,'html.parser')
        links=[urljoin(JPX,a.get('href','')) for a in soup.select('a[href]') if re.search(r'data_j\.xlsx?(?:\?|$)',a.get('href',''),re.I)]
        url=links[0] if links else JPX_FALLBACK
        r=requests.get(url,timeout=30); r.raise_for_status(); upload=r.content
    f=pd.read_excel(BytesIO(upload),dtype=str)
    f=f[f['市場・商品区分'].str.contains('内国株',na=False)].copy()
    f['ticker']=f['コード'].str.strip()+'.T'; f['name']=f['銘柄名']
    # Match JPX published 17-sector names, not guessed numeric codes.
    aliases={n.replace('・','').replace(' ','').replace('（','(').replace('）',')'):k for k,n in JP.items()}
    def map_sector(n):
        n=str(n).replace('・','').replace(' ','').replace('　','').replace('（','(').replace('）',')')
        return aliases.get(n,'')
    f['sector']=f['17業種区分'].map(map_sector)
    f['size']=pd.to_numeric(f['規模コード'],errors='coerce').fillna(9999) if '規模コード' in f else 9999
    if not f.sector.ne('').all():
        # Rows with no assigned industry are ineligible; unknown industry labels must not be silently remapped.
        unknown=f.loc[f.sector=='','17業種区分'].dropna().unique().tolist()
        if any(str(x) not in ('-','－','その他') for x in unknown): raise ValueError(f'未対応業種名: {unknown}')
    f=f[f.sector!=''].sort_values(['size','ticker'])
    if f.empty: raise ValueError('JPX業種分類の読み取り失敗')
    return f[['ticker','name','sector','size']].drop_duplicates('ticker'),str(f['日付'].iloc[0]) if '日付' in f else '不明'

@st.cache_data(ttl=1800,show_spinner=False)
def download(tickers,start,end):
    ans={}; fail={}
    for i in range(0,len(tickers),30):
        group=tickers[i:i+30]
        try:
            raw=yf.download(group,start=str(start),end=str(end),auto_adjust=True,repair=True,progress=False,threads=4,group_by='ticker',timeout=20)
            for t in group:
                try:
                    x=raw[t] if isinstance(raw.columns,pd.MultiIndex) else raw
                    ans[t]=clean(x)
                    if ans[t].empty: raise ValueError('有効価格なし')
                except Exception as e: fail[t]=str(e); ans.pop(t,None)
        except Exception as e:
            for t in group: fail[t]=str(e)
    return ans,fail

def csv_bytes(x): return x.to_csv(index=False).encode('utf-8-sig')

def zip_data(files):
    b=BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in files.items(): z.writestr(k,v)
    return b.getvalue()

def chart(d,a):
    ind=indicators(d); x=d.tail(90); ind=ind.reindex(x.index)
    fig=make_subplots(rows=4,cols=1,shared_xaxes=True,row_heights=[.53,.15,.16,.16],vertical_spacing=.035,subplot_titles=['日足・ボックス','出来高','CMF20','OBV（累積）'])
    fig.add_trace(go.Candlestick(x=x.index,open=x.Open,high=x.High,low=x.Low,close=x.Close,increasing_line_color='#d62828',decreasing_line_color='#16834b',name='株価'),row=1,col=1)
    for n,color in [(20,'#d29c25'),(50,'#3478b9'),(200,'#7859a6')]: fig.add_trace(go.Scatter(x=x.index,y=d.Close.rolling(n).mean().reindex(x.index),name=f'{n}日線',line=dict(color=color,width=1)),row=1,col=1)
    n=a['window']; idx=d.index[-n-1:]; offset=np.arange(-n,1)
    for key,sl,col,label in [('lower','ls','#16834b','下限'),('upper','hs','#d62828','上限')]:
        fig.add_trace(go.Scatter(x=idx,y=a[key]+a[sl]*offset,mode='lines',name=label,line=dict(color=col,dash='dash',width=2)),row=1,col=1)
    for key,col in [('target','#d62828'),('stop','#777')]: fig.add_hline(y=a[key],line_dash='dot',line_color=col,row=1,col=1)
    fig.add_trace(go.Bar(x=x.index,y=x.Volume,name='出来高',marker_color=np.where(x.Close>=x.Open,'#d62828','#16834b')),row=2,col=1)
    fig.add_trace(go.Scatter(x=x.index,y=ind.CMF,name='CMF20'),row=3,col=1); fig.add_hline(y=0,row=3,col=1,line_dash='dot')
    fig.add_trace(go.Scatter(x=x.index,y=ind.OBV,name='OBV'),row=4,col=1)
    fig.update_layout(template='plotly_white',height=800,margin=dict(l=10,r=10,t=45,b=15),xaxis_rangeslider_visible=False,legend=dict(orientation='h'),hovermode='x unified')
    for r in range(1,5): fig.update_xaxes(rangebreaks=[dict(bounds=['sat','mon'])],row=r,col=1)
    return fig

st.set_page_config(page_title='BOX & RS v1.0.0',layout='wide')
st.title('BOX & RS v1.0.0')
st.caption('強者押し目・ボックス売買総合研究版｜独立版｜自動発注なし')
st.info('形が良い銘柄と、今すぐ反発条件が揃った銘柄は別です。上限接近・下限割れ・比較不足は明示します。')
region=st.radio('市場',['日本株','米国株'],horizontal=True)
japan=region=='日本株'; sectors=JP if japan else US; benchmark='1306.T' if japan else 'SPY'
tz=ZoneInfo('Asia/Tokyo' if japan else 'America/New_York'); today=datetime.now(tz).date(); default=today-timedelta(days=1)
asof=st.date_input('基準日（確定日足のみ・当日は除外）',default,max_value=default)
cal=mcal.get_calendar('JPX' if japan else 'NYSE'); sessions=cal.valid_days(start_date=asof-timedelta(days=1100),end_date=asof+timedelta(days=10)).tz_localize(None).normalize(); expected=sessions[sessions<=pd.Timestamp(asof)][-1]
st.caption(f'予定最新確定日：{expected.date()}　当日足は保守的に除外。')
mode=st.radio('探索範囲',['登録銘柄（初回おすすめ）','JPX自動取得・業種別探索','CSV銘柄一覧'] if japan else ['登録銘柄（初回おすすめ）','CSV銘柄一覧'],horizontal=False)
base=pd.read_csv(BASE/('japan_watchlist.csv' if japan else 'us_watchlist.csv'))
source='同梱の代表銘柄（全銘柄ではない）'
if mode=='JPX自動取得・業種別探索':
    upl=st.file_uploader('自動取得に失敗した場合：JPX上場銘柄一覧 XLS/XLSX',type=['xls','xlsx'])
    chosen=st.multiselect('探索する業種（初期値：全17業種）',list(sectors),default=list(sectors),format_func=lambda x:sectors[x])
    limit=st.slider('1業種の探索上限（規模区分優先）',5,100,20,5)
    try:
        jpx,stamp=jpx_list(upl.getvalue() if upl else None); base=jpx[jpx.sector.isin(chosen)].groupby('sector',group_keys=False).head(limit)[['ticker','name','sector']]
        # Include reference tickers explicitly only if selected sector; do not grant special ranking.
        refs=pd.read_csv(BASE/'japan_watchlist.csv'); refs=refs[refs.ticker.isin(['9064.T','9861.T']) & refs.sector.isin(chosen)]
        base=pd.concat([base,refs]).drop_duplicates('ticker'); source=f'JPX上場銘柄一覧 {stamp}・規模優先（参照2銘柄を追加）'
    except Exception as e:
        st.error(f'JPX取得失敗：{e}。ファイルをアップロードするか登録銘柄へ変更してください。'); st.stop()
elif mode=='CSV銘柄一覧':
    up=st.file_uploader('ticker,name,sector 列のCSV',type=['csv'])
    st.download_button('CSV見本',csv_bytes(base),'watchlist_example.csv')
    if up is None: st.stop()
    try: base=pd.read_csv(up,dtype=str); base=base[['ticker','name','sector']]; source='ユーザー提供CSV（所属は自己確認）'
    except Exception as e: st.error(str(e)); st.stop()
base=base.dropna(subset=['ticker','sector']).copy(); base['ticker']=base.ticker.astype(str).str.strip().str.upper(); base['sector']=base.sector.astype(str).str.strip().str.upper()
base=base[base.sector.isin(sectors)&base.ticker.str.match(r'^[A-Z0-9.\-]+$')].drop_duplicates('ticker')
if base.empty: st.error('有効な銘柄がありません'); st.stop()
with st.expander('詳細設定',expanded=False):
    windows=tuple(st.multiselect('ボックス期間（営業日）',list(WINDOWS),default=list(WINDOWS)))
    min_rr=st.slider('最低利益／損失比',1.,4.,2.,.25)
    strict=st.checkbox('セクター自身も市場より強いことを必須にする',False)
    liquidity=st.number_input('最低20日平均売買代金（円／ドル）',min_value=0,value=100000000 if japan else 1000000,step=1000000 if japan else 100000)
    top=st.slider('ランキング表示数',20,100,20,10)
    bt_start=st.date_input('バックテスト開始',max(asof-timedelta(days=45),asof-timedelta(days=365)),max_value=asof)
    cost=st.number_input('片道コスト（bp）',0,200,10); hold=st.slider('最大保有営業日',3,20,10)
if not windows: st.warning('期間を1つ以上選択'); st.stop()
st.write(f'候補元：{source}｜対象 {len(base)} 銘柄')
st.caption('過去日付に現時点の構成銘柄を使う場合、生存者バイアスがあります。ETF実保有一覧ではありません。')
key=(region,str(asof),mode,source,tuple(base.ticker),tuple(base.sector),windows,min_rr,strict,liquidity)
if st.button('市場・セクター・個別株を一括分析',type='primary'):
    with st.spinner('価格取得・判定中'):
        tickers=list(dict.fromkeys([benchmark,*sectors,*base.ticker])); data,fail=download(tickers,asof-timedelta(days=900),asof+timedelta(days=1))
        # Require exact scheduled date, exclude stale prices rather than forward-filling.
        for t in list(data):
            if data[t].index[-1]!=expected: fail[t]='最新確定日不一致'; del data[t]
        m=data.get(benchmark)
        if m is None or len(m)<64: st.error('市場ETF取得失敗。比較不能のため中止。'); st.stop()
        rows=[]; details={}
        for rec in base.itertuples(index=False):
            try:
                d=data[rec.ticker]
                if (d.Close*d.Volume).tail(20).mean()<liquidity: raise ValueError('流動性基準未満')
                if rec.sector not in data: raise ValueError('業種ETF比較不足')
                a,allb=analyze(d,m,data[rec.sector],windows,min_rr,sessions,strict)
                rows.append(dict(ticker=rec.ticker,name=rec.name,sector=rec.sector,**a)); details[rec.ticker]=allb
            except Exception as e: fail[rec.ticker]=str(e)
        table=pd.DataFrame(rows)
        if not table.empty: table=table.sort_values(['signal','valid','score'],ascending=False).reset_index(drop=True); table.insert(0,'rank',range(1,len(table)+1))
        st.session_state['result']=(key,data,fail,table,details)
if 'result' not in st.session_state or st.session_state['result'][0]!=key: st.stop()
_,data,fail,table,details=st.session_state['result']; m=data[benchmark]
st.header('1. 市場と全セクター')
state=market_state(m,sessions); st.subheader(state)
st.caption('週足の30週線などによる簡易分類。セリングクライマックスの確定・第1/3の厳密識別ではありません。')
sectorrows=[]
for t,n in sectors.items():
    if t not in data or len(data[t])<64: sectorrows.append(dict(ETF=t,業種=n,状態='取得不足')); continue
    d=data[t]; r=d.Close.pct_change(); mr=m.Close.pct_change().reindex(d.index); mask=mr.tail(63)<=-.01
    sectorrows.append(dict(ETF=t,業種=n,状態=market_state(d,sessions),RS5=aligned_return(d,m,5),RS20=aligned_return(d,m,20),RS63=aligned_return(d,m,63),下落耐性pt=(r.tail(63)[mask]-mr.tail(63)[mask]).mean()*100,市場下落日数=int(mask.sum())))
sect=pd.DataFrame(sectorrows).sort_values('RS20',ascending=False) if any('RS20' in r for r in sectorrows) else pd.DataFrame(sectorrows)
st.dataframe(sect.round(2),hide_index=True,use_container_width=True)
st.text_area('市場・業種の相談用コピー',f'BOX & RS {VERSION}｜{region}｜{expected.date()}｜{state}\n'+sect.to_csv(index=False),height=100)
st.header('2. 初心者向け総合ランキング')
st.caption(f'要求 {len(base)} / 価格取得 {sum(t in data for t in base.ticker)} / 分析成功 {len(table)} / 除外 {len(base)-len(table)}。形状点は勝率ではありません。')
if table.empty: st.error('分析できる銘柄がありません'); st.dataframe(pd.DataFrame(list(fail.items()),columns=['ticker','理由'])); st.stop()
view=table[['rank','ticker','name','sector','status','signal','kind','window','close','lower','upper','position','width_pct','rs20','sector_rs20','rr','score']].copy()
view.columns=['順位','コード','銘柄名','ETF','現在の状況','研究条件成立','ボックス型','期間','終値','下限','上限','位置%','幅%','対市場RS20%','対業種RS20%','利益損失比','独自点']
st.dataframe(view.head(top).round(2),hide_index=True,use_container_width=True)
st.text_area('ランキング相談用コピー（上位）',f'BOX & RS {VERSION}｜{expected.date()}｜{source}\n'+view.head(top).round(3).to_csv(index=False),height=150)
st.header('3. 個別株の詳しい分析')
t=st.selectbox('銘柄選択',table.ticker.tolist(),format_func=lambda t:f'{t} {table.loc[table.ticker==t,"name"].iloc[0]}'); a=table[table.ticker==t].iloc[0].to_dict(); d=data[t]
st.subheader(f'{a["name"]}｜{a["status"]}')
c1,c2=st.columns(2); c1.metric('現在の位置（0=下限、100=上限）',f'{a["position"]:.1f}%'); c2.metric('ボックス幅',f'{a["width_pct"]:.2f}%')
c1.metric('支持線候補',f'{a["lower"]:,.2f}'); c2.metric('抵抗線候補',f'{a["upper"]:,.2f}')
c1.metric('利益確保仮説',f'{a["target"]:,.2f}'); c2.metric('損切り仮説',f'{a["stop"]:,.2f}')
st.write('研究条件成立' if a['signal'] else '研究条件未成立・監視のみ'); st.write(a['warning']); st.caption('決算・ニュース・実際の注文価格は未確認。調整株価と実際の取引価格の差に注意。')
st.plotly_chart(chart(d,a),use_container_width=True)
st.caption('配当・分割調整価格。上限下限は直前期間で固定した候補、当日足は判定のみ。OBV20は20日符号付き出来高／20日総出来高（%）で、従来版OBV変化率とは別指標。')
rsfig=go.Figure()
for ref,label in [(m,'対市場RS'),(data[a['sector']],'対業種RS')]:
    z=(d.Close/ref.Close.reindex(d.index)).tail(90).dropna()
    if not z.empty: rsfig.add_trace(go.Scatter(x=z.index,y=z/z.iloc[0]*100,name=label))
rsfig.update_layout(template='plotly_white',height=300,title='相対強さ（期間初=100）'); st.plotly_chart(rsfig,use_container_width=True)
st.dataframe(pd.DataFrame(details[t]).drop(columns=['ls','hs']).round(3),hide_index=True,use_container_width=True)
w=weekly(d,sessions); wfig=go.Figure(); wfig.add_trace(go.Candlestick(x=w.index[-65:],open=w.Open.tail(65),high=w.High.tail(65),low=w.Low.tail(65),close=w.Close.tail(65),increasing_line_color='red',decreasing_line_color='green',name='確定週足')); wfig.add_trace(go.Scatter(x=w.index[-65:],y=w.Close.rolling(30).mean().tail(65),name='30週線')); wfig.update_layout(template='plotly_white',height=330,xaxis_rangeslider_visible=False); st.plotly_chart(wfig,use_container_width=True)
st.text_area('個別株相談用コピー',f'【BOX & RS {VERSION} 個別相談】\n'+pd.Series(a).to_string(),height=260)
st.header('4. 週間バックテスト（選択銘柄）')
st.caption('シグナル翌営業日始値、固定利確・損切り、同日両到達は損切り優先。個別銘柄・資金配分なし。決算回避、税、為替は未実装。')
btkey=(key,t,str(bt_start),cost,hold)
if st.button('選択銘柄の過去売買を検証'):
    with st.spinner('過去の各日を順番に検証中'):
        trades,openpos=backtest(d,m,data.get(a['sector']),bt_start,asof,windows,min_rr,cost,hold,sessions,strict)
        st.session_state['bt']=(btkey,trades,openpos)
trades=None; weekly_result=None
if 'bt' in st.session_state and st.session_state['bt'][0]==btkey:
    _,trades,openpos=st.session_state['bt']; st.write(f'決済済み {len(trades)} 件／未決済 {int(openpos is not None)} 件')
    if not trades.empty:
        ret=trades.return_pct; st.write(f'勝率 {(ret>0).mean():.1%}｜平均 {ret.mean():.2f}%｜連続全額再投資の仮定 {(np.prod(1+ret/100)-1)*100:.2f}%')
        trades['week']=pd.to_datetime(trades.exit_date).dt.to_period('W-FRI').astype(str); weekly_result=trades.groupby('week').return_pct.agg(件数='size',平均損益率='mean',合計損益率='sum').reset_index(); st.dataframe(weekly_result.round(3)); st.dataframe(trades.round(3))
    else: st.info('決済済み取引なし。条件を無理に緩めないでください。')
    if openpos: st.write('未決済ポジション（確定利益に含めない）',openpos)
st.header('5. 全データ出力')
errors=pd.DataFrame(list(fail.items()),columns=['ticker','理由']); st.dataframe(errors,hide_index=True)
files={'ranking.csv':csv_bytes(table),'sectors.csv':csv_bytes(sect),'failures.csv':csv_bytes(errors),'selected_box_windows.csv':csv_bytes(pd.DataFrame(details[t])),'summary.txt':f'BOX & RS {VERSION}\n{region} {expected.date()}\n{source}\n{state}\n{a["name"]}\n'+pd.Series(a).to_string()}
if trades is not None: files['trades.csv']=csv_bytes(trades)
if weekly_result is not None: files['weekly.csv']=csv_bytes(weekly_result)
st.download_button('全結果ZIP（相談・保存用）',zip_data(files),f'box_rs_{region}_{expected.date()}.zip',mime='application/zip')
st.download_button('ランキングCSV',csv_bytes(table),'ranking.csv',mime='text/csv')
