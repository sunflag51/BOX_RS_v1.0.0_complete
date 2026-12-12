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
from price_data import acquire, failure_guidance
from scan import scan
from bottom import screen as bottom_screen, display as bottom_display, EARLY, REBOUND, TREND, PULLBACK
from copy_ui import consultation
from market_detail import latest_closed, US_REFS, JP_REFS, get_vix
from market_ui import render as render_market
from market_box import history as box_history, figure as box_figure
from width_study import render_width, PROMPT as WIDTH_PROMPT
from nisa_ui import render as render_nisa
from sector_ui import render as render_members
from engine import clean, analyze, indicators, backtest, market_state, aligned_return, weekly, WINDOWS

VERSION='2.0.0'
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

st.set_page_config(page_title='BOX & RS v2.0.0',layout='wide')
st.title('BOX & RS v2.0.0')
st.caption('先人の基本ルール版｜研究用・自動発注なし。旧プログラムは別保存。独自判定は参考研究です。')
page=st.radio('分析画面を選択',['市場ステージ（基本）','全セクター構成株BOX比較','従来の独自個別株研究','NISA・オールカントリー長期管理'],horizontal=True,key='analysis_page')
if page=='NISA・オールカントリー長期管理':
    render_nisa(st)
    st.stop()
with st.expander('従来機能の番号付き操作ガイド',expanded=False):
    st.write('01番：分析 → 02番：市場・業種相談 → 06番：個別順位相談 → 07番：下限反発相談 → 21番：底値形成相談 → 08番：個別相談 → 09番：ZIP保存。取得不足なら13番で再取得、10番で診断相談。')
    st.write('23番：市場だけ分析（初心者はここから） → 24番：市場全体・経済ニュース総合相談 → 25番：市場ZIP保存 → 26番：BOX突破検証。27番：月別・週別ステージ研究。NISA画面は29番・30番。')
    st.write('31番：個別株BOX幅・詳細相談。32番：市場・全セクターBOX一覧相談 → 33番：ETFを選択してBOXグラフ・幅・計算根拠の相談。')
    st.write('34〜38番：全セクター構成株BOX比較（上の専用画面を選択）。39番：ダーバス参考・最終銘柄選別。')
    st.caption('15番・16番は過去検証、17番は分析診断。統合版と共通する機能には同じ番号を使用し、ない機能の番号は欠番です。')
st.info('形が良い銘柄と、今すぐ反発条件が揃った銘柄は別です。上限接近・下限割れ・比較不足は明示します。')
region=st.radio('市場',['日本株','米国株'],horizontal=True)
japan=region=='日本株'; sectors=JP if japan else US; benchmark='1306.T' if japan else 'SPY'
tz=ZoneInfo('Asia/Tokyo' if japan else 'America/New_York'); now=datetime.now(tz); today=now.date()
cal=mcal.get_calendar('JPX' if japan else 'NYSE')
default=latest_closed(cal.schedule(start_date=today-timedelta(days=15),end_date=today),now)
asof=st.date_input('基準日（確定日足のみ）',default,max_value=default,key='market_asof_'+region)
sessions=cal.valid_days(start_date=asof-timedelta(days=1100),end_date=asof+timedelta(days=10)).tz_localize(None).normalize(); expected=sessions[sessions<=pd.Timestamp(asof)][-1]
st.caption(f'予定最新確定日：{expected.date()}　取引所終了30分後から対象。配信遅延時は旧日を自動採用しません。')
if page=='全セクター構成株BOX比較':
    render_members(st,yf,region,sectors,benchmark,asof,expected,sessions,jpx_list,zip_data)
    st.stop()
refs=JP_REFS if japan else US_REFS
mkey=(region,str(asof),str(expected.date()))
st.subheader('まずは市場全体だけを確認（個別株取得不要）')
if st.button('23番｜市場全体だけ分析',type='primary'):
    st.session_state.pop('market_only',None); st.session_state.pop('only_events',None)
    with st.spinner('市場ETF・全業種ETF・主要指数ETFを取得中'):
        progress=st.empty()
        md,mf,ml=acquire(yf,benchmark,[*sectors,*[t for t in refs if t!=benchmark]],[],asof-timedelta(days=1050),asof+timedelta(days=1),expected,sessions,0,progress.write)
        progress.empty()
        vix,ve=get_vix(yf,asof-timedelta(days=1050),asof+timedelta(days=1),expected) if not japan and benchmark in md else (None,'')
        st.session_state['market_only']=(mkey,md,mf,ml,vix,ve)
market_files={}
if 'market_only' in st.session_state and st.session_state['market_only'][0]==mkey:
    _,md,mf,ml,vix,ve=st.session_state['market_only']
    if benchmark not in md:
        st.error('市場ETFの最新確定データを取得できません。23番で再取得してください。')
        mlog=pd.DataFrame(ml); st.dataframe(mlog,hide_index=True)
        consultation(st,'24番｜市場取得失敗相談コピー',mlog.to_csv(index=False),'23番で再取得')
    else:
        market_files=render_market(st,md,mf,sectors,refs,benchmark,sessions,region,expected,VERSION,zip_data,csv_bytes,'only',vix,ve)
        with st.expander('市場専用の価格取得診断'): st.dataframe(pd.DataFrame(ml),hide_index=True)
        st.divider()
if page=='市場ステージ（基本）':
    st.stop()
st.subheader('従来の独自個別株BOX探索（基本判定ではない）')
mode=st.radio('探索範囲',['登録銘柄（初回おすすめ）','ヤマト・吉野家の2銘柄（動作確認）','JPX自動取得・業種別探索','CSV銘柄一覧'] if japan else ['登録銘柄（初回おすすめ）','CSV銘柄一覧'],horizontal=False)
base=pd.read_csv(BASE/('japan_watchlist.csv' if japan else 'us_watchlist.csv'))
source='同梱の代表銘柄（全銘柄ではない）'
if mode=='ヤマト・吉野家の2銘柄（動作確認）':
    base=base[base.ticker.isin(['9064.T','9861.T'])]; source='動作確認用2銘柄（9064.T・9861.T）'
elif mode=='JPX自動取得・業種別探索':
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
    st.download_button('18番｜CSV見本',csv_bytes(base),'watchlist_example.csv')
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
    stock_retries=st.slider('取得失敗した個別株の再取得上限',0,20,8)
    top=st.slider('ランキング表示数',20,100,20,10)
    bt_start=st.date_input('バックテスト開始',max(asof-timedelta(days=45),asof-timedelta(days=365)),max_value=asof)
    cost=st.number_input('片道コスト（bp）',0,200,10); hold=st.slider('最大保有営業日',3,20,10)
individual_only=st.checkbox('個別取得モード（一括取得に失敗する場合）', value=mode=='ヤマト・吉野家の2銘柄（動作確認）')
fetch_sectors=list(dict.fromkeys(base.sector)) if mode=='ヤマト・吉野家の2銘柄（動作確認）' else list(sectors)
if not windows: st.warning('期間を1つ以上選択'); st.stop()
st.write(f'候補元：{source}｜対象 {len(base)} 銘柄')
st.caption('過去日付に現時点の構成銘柄を使う場合、生存者バイアスがあります。ETF実保有一覧ではありません。')
key=(region,str(asof),mode,source,tuple(base.ticker),tuple(base.sector),windows,min_rr,strict,liquidity,stock_retries,individual_only)
if st.button('01番｜市場・セクター・個別株を一括分析',type='primary'):
    st.session_state.pop('result',None)
    st.session_state.pop('bt',None)
    st.session_state.pop('price_failure',None)
    st.session_state.pop('full_events',None)
    with st.spinner('価格取得・判定中'):
        progress=st.empty()
        data,fail,diagnostics=acquire(yf,benchmark,list(dict.fromkeys([*fetch_sectors,*refs])),list(base.ticker),asof-timedelta(days=900),asof+timedelta(days=1),expected,sessions,stock_retries,progress.write,individual_only=individual_only)
        progress.empty()
        m=data.get(benchmark)
        if m is None:
            st.session_state['price_failure']=(key,diagnostics)
        else:
            st.session_state['price_diagnostics']=diagnostics
            st.session_state['full_vix']=get_vix(yf,asof-timedelta(days=900),asof+timedelta(days=1),expected) if not japan else (None,'')
            table,details,scan_notes=scan(base,data,benchmark,windows,min_rr,sessions,strict,liquidity)
            st.session_state['result']=(key,data,fail,table,details,scan_notes)
if 'price_failure' in st.session_state and st.session_state['price_failure'][0]==key:
    log=pd.DataFrame(st.session_state['price_failure'][1])
    st.error(f'市場ETF {benchmark} の有効なデータが取得できません。RSを誤計算しないため分析を中止しました。')
    st.write(f'予定最新確定日：{expected.date()}｜yfinance {yf.__version__}')
    st.dataframe(log,hide_index=True,use_container_width=True)
    consultation(st,'10番｜取得エラー相談コピー',f'【BOX & RS {VERSION} 取得エラー相談】\n{region} / 期待日 {expected.date()} / yfinance {yf.__version__} / pandas {pd.__version__} / 個別取得 {individual_only}\n'+log.to_csv(index=False),'01番で再取得、または10番の結果をChatGPTに送信')
    st.download_button('19番｜取得診断CSV保存',csv_bytes(log),'price_diagnostics.csv',mime='text/csv')
    advice=failure_guidance(st.session_state['price_failure'][1],benchmark,expected,sessions)
    if advice['sklearn_missing']:
        st.warning('株価修復用の scikit-learn が不足しています。v2.0.0 の requirements.txt を含め全ファイルを更新し、Streamlit の再構築・再起動を確認してください。')
    if advice['last_observed']:
        st.warning(f"予定日は {expected.date()} ですが、受信した最終日は {advice['last_observed']} です。配信遅延などの可能性があります。旧日の価格を最新として採用していません。")
        st.info(f"最新日を再取得する場合は上の一括分析ボタンを押してください。過去日で研究する場合だけ、基準日を {advice['last_observed']} に手動変更して再分析してください（全銘柄を再検査します）。")
    else:
        st.info('一時的な取得失敗なら上の一括分析ボタンを再度押してください。失敗データはキャッシュしていません。')
    st.stop()
if 'result' not in st.session_state or st.session_state['result'][0]!=key: st.stop()
_,data,fail,table,details,scan_notes=st.session_state['result']; m=data[benchmark]
missing=[t for t in fetch_sectors if t not in data]
if missing:
    st.warning(f'業種取得 {len(fetch_sectors)-len(missing)}/{len(fetch_sectors)}（全市場 {len(sectors)} 業種）｜不足：'+ '、'.join(f'{t} {sectors[t]}' for t in missing))
    st.caption('取得済み価格を維持し、不足業種だけを再取得します。配信制限が明示された場合は中止します。')
    if st.button('13番｜不足業種だけ再取得',key='retry_sectors'):
        with st.spinner('不足業種を再取得中'):
            progress=st.empty()
            recovered,failed_again,new_log=acquire(yf,benchmark,missing,[],asof-timedelta(days=900),asof+timedelta(days=1),expected,sessions,0,progress.write,individual_only=True,existing={benchmark:m})
            progress.empty()
        for t in missing:
            if t in recovered: data[t]=recovered[t]; fail.pop(t,None)
            else: fail[t]=failed_again.get(t,'再取得できませんでした')
        st.session_state['price_diagnostics']+=new_log
        table,details,scan_notes=scan(base,data,benchmark,windows,min_rr,sessions,strict,liquidity)
        st.session_state['result']=(key,data,fail,table,details,scan_notes)
        st.session_state.pop('bt',None)
        st.rerun()
else:
    st.success(f'要求業種取得 {len(fetch_sectors)}/{len(fetch_sectors)}（全市場 {len(sectors)} 業種）')
coverage=f'全市場 {sum(t in data for t in sectors)}/{len(sectors)} 業種｜要求 {len(fetch_sectors)} 業種｜不足 {len(missing)} 業種'
if any(t not in data for t in sectors): st.warning('業種の全市場比較は暫定です。未取得業種を弱い業種として扱いません。')
st.caption('価格品質：基本検査済（独立照合なし）。同一分析日以外のデータは混在させません。')
with st.expander('株価取得診断（取得方法・失敗理由）'):
    diag=pd.DataFrame(st.session_state.get('price_diagnostics',[]))
    st.dataframe(diag,hide_index=True,use_container_width=True)
    st.download_button('19番｜取得診断CSV保存',csv_bytes(diag),'price_diagnostics.csv')
    consultation(st,'10番｜取得診断相談コピー',f'【BOX & RS {VERSION} 取得診断】\n{region}｜{expected.date()}｜yfinance {yf.__version__}\n'+diag.to_csv(index=False),'不足業種があれば13番、またはChatGPTに相談')
st.header('1. 市場と全セクター')
if not market_files:
    vix,ve=st.session_state.get('full_vix',(None,''))
    market_files=render_market(st,data,fail,sectors,refs,benchmark,sessions,region,expected,VERSION,zip_data,csv_bytes,'full',vix,ve,stocks=dict(zip(base.ticker,base.name)))
state=market_state(m,sessions); st.subheader('従来の個別株BOX用簡易市場判定：'+state)
st.caption('週足の30週線などによる簡易分類。セリングクライマックスの確定・第1/3の厳密識別ではありません。')
sectorrows=[]
for t,n in sectors.items():
    if t not in data or len(data[t])<64: sectorrows.append(dict(ETF=t,業種=n,状態='取得不足' if t in fetch_sectors else '動作確認モード・未要求',取得理由=fail.get(t,'未要求' if t not in fetch_sectors else '有効日足不足'),取得日='',日足本数=0)); continue
    d=data[t]; r=d.Close.pct_change(); mr=m.Close.pct_change().reindex(d.index); mask=mr.tail(63)<=-.01
    sectorrows.append(dict(ETF=t,業種=n,状態=market_state(d,sessions),取得理由='基本検査済（独立照合なし）',取得日=str(d.index[-1].date()),日足本数=len(d),RS5=aligned_return(d,m,5),RS20=aligned_return(d,m,20),RS63=aligned_return(d,m,63),下落耐性pt=(r.tail(63)[mask]-mr.tail(63)[mask]).mean()*100,市場下落日数=int(mask.sum())))
sect=pd.DataFrame(sectorrows).sort_values('RS20',ascending=False) if any('RS20' in r for r in sectorrows) else pd.DataFrame(sectorrows)
st.dataframe(sect.round(2),hide_index=True,use_container_width=True)
consultation(st,'02番｜市場・業種相談コピー',f'BOX & RS {VERSION}｜独立版｜{region}｜{expected.date()}｜{state}\n{coverage}\n価格品質：基本検査済（独立照合なし）\n'+sect.to_csv(index=False),'13番で不足業種を再取得（不足時）、または06番で個別順位相談')
st.header('2. 初心者向け総合ランキング')
counts=scan_notes['区分'].value_counts().to_dict()
summary=f'要求 {len(base)} / 価格取得 {sum(t in data for t in base.ticker)} / 通常分析 {counts.get("通常分析",0)} / 参考分析 {counts.get("参考分析",0)} / 価格未取得 {counts.get("価格未取得",0)} / 形状計算不可 {counts.get("形状計算不可",0)}'
st.write(summary)
st.caption('形状点は勝率ではありません。参考分析は順位を付けず、売買研究条件も成立させません。')
errors=pd.DataFrame(list(fail.items()),columns=['ticker','理由'])
report=(f'【BOX & RS {VERSION} 分析診断相談】\n{region}｜基準日 {asof}｜予定確定日 {expected.date()}｜yfinance {yf.__version__}｜pandas {pd.__version__}\n{source}｜個別取得 {individual_only}｜期間 {windows}｜最低売買代金 {liquidity}\n{summary}\n【銘柄別診断】\n'+scan_notes.to_csv(index=False)+'\n【最終取得失敗】\n'+errors.to_csv(index=False))
consultation(st,'17番｜分析診断相談コピー',report,'10番で価格取得診断、または13番で不足業種再取得')
with st.expander('銘柄別の分析診断',expanded=table.empty): st.dataframe(scan_notes,hide_index=True,use_container_width=True)
if table.empty:
    st.error('ボックスを計算できる銘柄がありません。上の相談文をコピーしてください。')
    st.info('価格未取得が多い場合は、2銘柄の動作確認モードと個別取得を試してください。形状計算不可は診断の理由をご確認ください。')
    st.download_button('09番｜診断ZIP保存（分析できない場合）',zip_data({'analysis_diagnostics.csv':csv_bytes(scan_notes),'price_diagnostics.csv':csv_bytes(diag),'failures.csv':csv_bytes(errors),'consultation.txt':report,**market_files}),f'box_rs_diagnostics_{expected.date()}.zip',mime='application/zip')
    st.stop()
view=table[['rank','ticker','name','sector','analysis_class','status','signal','kind','window','close','lower','upper','position','width_pct','rs20','sector_rs20','rr','score']].copy()
view.columns=['順位','コード','銘柄名','ETF','分析区分','現在の状況','研究条件成立','ボックス型','期間','終値','下限','上限','位置%','幅%','対市場RS20%','対業種RS20%','利益損失比','独自点']
normal=view[view['分析区分']=='通常分析']; reference=view[view['分析区分']=='参考分析']
if normal.empty: st.warning('通常ランキング対象なし。以下は比較不足・流動性不足の参考分析です。')
else: st.dataframe(normal.head(top).round(2),hide_index=True,use_container_width=True)
if not reference.empty:
    st.subheader('参考分析（順位なし・売買研究条件未成立）')
    st.dataframe(reference.head(top).round(2),hide_index=True,use_container_width=True)
consultation(st,'06番｜個別株ランキング相談コピー',f'BOX & RS {VERSION}｜{expected.date()}｜{source}\n{coverage}\n{summary}\n【通常】\n'+normal.head(top).round(3).to_csv(index=False)+'\n【参考】\n'+reference.head(top).round(3).to_csv(index=False),'07番でボックス下限・反発相談')
st.header('3. ボックス下限・反発状況（研究用）')
st.caption('反発候補と下限接近を優先。購入推奨順位ではありません。下限割れ・上限接近・形状未成立は別の状態として表示。')
from monitor import box_monitor
monitor=box_monitor(table)
st.dataframe(monitor.head(top).round(3),hide_index=True,use_container_width=True)
consultation(st,'07番｜ボックス下限・反発相談コピー',f'【BOX & RS {VERSION}｜独立版｜ボックス下限・反発】\n{region}｜{expected.date()}｜{state}\n{source}\n{coverage}\n表示 {min(top,len(monitor))}/{len(monitor)} 銘柄（未分析銘柄を含まない）\n監視順位は研究条件成立とは別。\n'+monitor.head(top).round(3).to_csv(index=False),'21番で底値形成相談、または08番で個別相談')
st.header('3-B. 底値形成・早期発見ランキング（新機能）')
st.caption('従来順位とは独立。下限から20%以内・CMF負圏で改善・OBV改善を早期候補とします。市場警戒中も監視のみ、従来の研究条件は変えません。')
bc1,bc2=st.columns(2)
near=bc1.slider('早期候補の下限からの位置上限（%）',5,30,20,5)
rv_min=bc2.slider('反発確認時のRVOL下限（倍）',1.0,2.0,1.2,0.1)
bottom=bottom_screen(table,data,state,near,rv_min)
bottom_counts=bottom.bottom_stage.value_counts()
st.write(f'早期候補 {bottom_counts.get(EARLY,0)} 件｜反発確認 {bottom_counts.get(REBOUND,0)} 件｜週足移行 {bottom_counts.get(TREND,0)} 件｜別枠押し目 {bottom_counts.get(PULLBACK,0)} 件')
st.caption('各区分内はCMF5日差 → OBV5日差 → 下限への近さの順。条件は研究仮説であり、順位は勝率・購入推奨ではありません。')
if state in ('急落警戒','下降型（第4候補）'): st.warning('市場警戒：候補は観察専用。反発条件がそろっても週足移行区分は成立させません。')
options=['全候補',EARLY,REBOUND,TREND,PULLBACK,'全分析銘柄（対象外含む）']
choice=st.selectbox('底値研究の表示区分',options)
if choice=='全候補': selected_bottom=bottom[bottom.bottom_rank.notna()]
elif choice==options[-1]: selected_bottom=bottom
else: selected_bottom=bottom[bottom.bottom_stage==choice]
bottom_view=bottom_display(selected_bottom)
if bottom_view.empty: st.info('この区分に該当する銘柄はありません。条件を無理に緩めないでください。')
else: st.dataframe(bottom_view.head(top).round(3),hide_index=True,use_container_width=True)
bottom_report=(f'【BOX & RS {VERSION} 底値形成・早期発見相談】\n{region}｜{expected.date()}｜{state}\n{source}\n{coverage}\n位置上限 {near}%｜反発RVOL {rv_min:.1f}倍｜表示 {choice} {min(top,len(bottom_view))}/{len(bottom_view)} 銘柄\n区分件数 {bottom_counts.to_dict()}\n研究用・従来シグナルと独立・価格の独立照合なし\n'+bottom_view.head(top).round(4).to_csv(index=False))
consultation(st,'21番｜底値形成・早期発見相談コピー',bottom_report,'銘柄を選択して08番で個別相談、または09番で保存')
st.download_button('22番｜底値研究全銘柄CSV保存',csv_bytes(bottom),'bottom_ranking.csv',mime='text/csv')
st.header('4. 個別株の詳しい分析')
t=st.selectbox('銘柄選択',table.ticker.tolist(),format_func=lambda t:f'{t} {table.loc[table.ticker==t,"name"].iloc[0]}'); a=table[table.ticker==t].iloc[0].to_dict(); d=data[t]
st.subheader(f'{a["name"]}｜{a["status"]}')
ba=bottom.loc[bottom.ticker==t].iloc[0].to_dict()
st.write('底値研究：'+ba['bottom_stage']+' ／ '+ba['bottom_market_gate'])
with st.expander('底値形成の不足条件（新機能）'):
    st.write('早期候補：'+ba['bottom_early_missing']); st.write('反発確認：'+ba['bottom_rebound_missing']); st.write('週足移行：'+ba['bottom_weekly_missing'])
c1,c2=st.columns(2); c1.metric('現在の位置（0=下限、100=上限）',f'{a["position"]:.1f}%'); c2.metric('ボックス幅',f'{a["width_pct"]:.2f}%')
c1.metric('支持線候補',f'{a["lower"]:,.2f}'); c2.metric('抵抗線候補',f'{a["upper"]:,.2f}')
c1.metric('利益確保仮説',f'{a["target"]:,.2f}'); c2.metric('損切り仮説',f'{a["stop"]:,.2f}')
st.write('研究条件成立' if a['signal'] else '研究条件未成立・監視のみ'); st.write(a['warning']); st.caption('決算・ニュース・実際の注文価格は未確認。調整株価と実際の取引価格の差に注意。')
st.plotly_chart(chart(d,a),use_container_width=True)
st.caption('配当・分割調整価格。上限下限は直前期間で固定した候補、当日足は判定のみ。OBV20は20日符号付き出来高／20日総出来高（%）で、従来版OBV変化率とは別指標。')
rsfig=go.Figure()
for ref,label in [(m,'対市場RS'),(data.get(a['sector']),'対業種RS')]:
    if ref is None: continue
    z=(d.Close/ref.Close.reindex(d.index)).tail(90).dropna()
    if not z.empty: rsfig.add_trace(go.Scatter(x=z.index,y=z/z.iloc[0]*100,name=label))
rsfig.update_layout(template='plotly_white',height=300,title='相対強さ（期間初=100）'); st.plotly_chart(rsfig,use_container_width=True)
st.dataframe(pd.DataFrame(details[t]).drop(columns=['ls','hs']).round(3),hide_index=True,use_container_width=True)
w=weekly(d,sessions); wfig=go.Figure(); wfig.add_trace(go.Candlestick(x=w.index[-65:],open=w.Open.tail(65),high=w.High.tail(65),low=w.Low.tail(65),close=w.Close.tail(65),increasing_line_color='red',decreasing_line_color='green',name='確定週足')); wfig.add_trace(go.Scatter(x=w.index[-65:],y=w.Close.rolling(30).mean().tail(65),name='30週線')); wfig.update_layout(template='plotly_white',height=330,xaxis_rangeslider_visible=False); st.plotly_chart(wfig,use_container_width=True)
consultation(st,'08番｜個別株相談コピー',f'【BOX & RS {VERSION} 個別相談】\n{region}｜{expected.date()}\n'+pd.Series(a).to_string()+'\n【底値形成研究】\n'+pd.Series({k:v for k,v in ba.items() if k.startswith('bottom_')}).to_string()+'\n【期間別ボックス】\n'+pd.DataFrame(details[t]).round(4).to_csv(index=False),'07番で他銘柄比較、または09番で保存')
st.subheader('31番｜個別株BOX幅・詳細グラフ相談')
st.caption('固定期間・同一モデルで日々比較します。従来の自動選択BOX・売買研究条件は変更しません。')
wn=st.selectbox('個別BOX計算期間（営業日）',list(WINDOWS),index=2,key='width_ind_n')
wf=st.checkbox('個別BOXを水平帯で計算',key='width_ind_flat')
wdays=st.selectbox('個別BOX表示・相談日数',[20,40,60,100],index=1,key='width_ind_days')
wh=box_history(d,wn,max(wdays,wn+1),sessions,wf); wview=wh.tail(wdays)
seldate=st.selectbox('個別BOX判定日',wview.date.tolist()[::-1],key='width_ind_date')
ws=wh.loc[wh.date==seldate].iloc[0].to_dict()
show_ind=st.checkbox('個別株の未成立BOXも表示',value=True,key='width_ind_show')
st.plotly_chart(box_figure(wview,ws,show_ind),use_container_width=True,key='width_ind_daily')
fit=box_history(d.loc[:pd.Timestamp(seldate)],wn,wn+1,sessions,wf)
st.plotly_chart(box_figure(fit,ws,show_ind,True),use_container_width=True,key='width_ind_fit')
render_width(st,wview,ws,'width_ind_graph')
raw_width=d.loc[:pd.Timestamp(seldate)].tail(wn+1).reset_index(names='date')
width_report=f'【BOX & RS v{VERSION} 個別株BOX幅研究】\n{region}｜{t}｜{wn}営業日｜判定日 {seldate}｜調整株価・独立照合なし\n【判定日の結果】\n'+pd.DataFrame([ws]).round(8).to_csv(index=False)+'\n【日別BOX・日足・指標履歴】\n'+wview.round(8).to_csv(index=False)+'\n【計算用日足・最終足は判定のみ】\n'+raw_width.round(8).to_csv(index=False)+'\n成立は青、未成立は薄灰、陽線は赤、陰線は緑。日別BOXと選択日の計算線を別に表示。'+WIDTH_PROMPT+'研究用・売買指示ではない。'
consultation(st,'31番｜個別株BOX幅・詳細相談コピー',width_report,'ChatGPTへ貼り付けて図と解説を相談')
st.header('5. 週間バックテスト（選択銘柄）')
st.caption('シグナル翌営業日始値、固定利確・損切り、同日両到達は損切り優先。個別銘柄・資金配分なし。決算回避、税、為替は未実装。')
btkey=(key,t,str(bt_start),cost,hold)
if not a['eligible']: st.warning('比較不足または流動性不足のため、売買検証は無効です。')
if st.button('15番｜選択銘柄の過去売買を検証',disabled=not a['eligible']):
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
    consultation(st,'16番｜週間バックテスト相談コピー',f'【BOX & RS {VERSION} バックテスト】\n{t}｜{bt_start}〜{asof}｜片道 {cost}bp｜保有上限 {hold}日\n決済 {len(trades)}件｜未決済 {openpos}\n'+trades.to_csv(index=False),'09番で結果保存')
st.header('6. 全データ出力')
errors=pd.DataFrame(list(fail.items()),columns=['ticker','理由']); st.dataframe(errors,hide_index=True)
files={'analysis_diagnostics.csv':csv_bytes(scan_notes),'consultation.txt':report,'price_diagnostics.csv':csv_bytes(diag),'ranking.csv':csv_bytes(table),'box_monitor.csv':csv_bytes(monitor),'sectors.csv':csv_bytes(sect),'failures.csv':csv_bytes(errors),'selected_box_windows.csv':csv_bytes(pd.DataFrame(details[t])),'summary.txt':f'BOX & RS {VERSION}\n{region} {expected.date()}\n{source}\n{state}\n{a["name"]}\n'+pd.Series(a).to_string()}
files.update(market_files)
files['individual_box_width_history.csv']=csv_bytes(wview)
files['individual_box_width_consultation.txt']=width_report
files['individual_box_width_fit_ohlcv.csv']=csv_bytes(raw_width)
files['bottom_ranking.csv']=csv_bytes(bottom)
files['bottom_consultation.txt']=bottom_report
if trades is not None: files['trades.csv']=csv_bytes(trades)
if weekly_result is not None: files['weekly.csv']=csv_bytes(weekly_result)
st.download_button('09番｜全結果ZIP保存',zip_data(files),f'box_rs_{region}_{expected.date()}.zip',mime='application/zip')
st.download_button('20番｜ランキングCSV保存',csv_bytes(table),'ranking.csv',mime='text/csv')
