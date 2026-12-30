"""BOX & RS v2.1.14 — basic-only analysis, custom consultation on demand."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from io import BytesIO
import zipfile
import hashlib
import re
import pandas as pd
import streamlit as st
import yfinance as yf
import pandas_market_calendars as mcal
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from universe_sources import JP,US,jpx_list
from market_detail import latest_closed,US_REFS,JP_REFS
from sector_members import official_us
from price_data import acquire, diagnose_actions
from darvas_final import nonstock,BREAK,HIGHER,EXCLUDED
from basic_core import evaluate,counts
from sector_ui import darvas_figure
from mobile_chart218 import chart_html
from beginner_chart2210 import beginner_chart_html
from small_box2212 import small_box_text
from streamlit.components.v1 import html as embed_chart
from copy_ui import consultation
from reference214 import needs_reference, fetch_reference, reference_text
from basic_display import display_group, week_items, box_view, plain
from etf_target import SINGLE_ETF_MODE, etf_options, etf_selection
from sector_rank2214 import render as render_sector_rank

VERSION='2.1.14'

def pack(files):
    b=BytesIO()
    with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as z:
        for name,v in files.items(): z.writestr(name,v)
    return b.getvalue()

def csv(d,index=False): return d.to_csv(index=index).encode('utf-8-sig')

def weekly_chart(w):
    f=make_subplots(rows=2,cols=1,shared_xaxes=True,row_heights=[.8,.2],vertical_spacing=.03)
    f.add_trace(go.Candlestick(x=w.Actual,open=w.Open,high=w.High,low=w.Low,close=w.Close,increasing_line_color='#d62828',decreasing_line_color='#16834b',name='確定週足'),row=1,col=1)
    f.add_trace(go.Scatter(x=w.Actual,y=w.MA30,name='30週線',line=dict(color='#2563eb',width=2)),row=1,col=1)
    f.add_trace(go.Bar(x=w.Actual,y=w.Volume,name='週出来高'),row=2,col=1)
    f.update_layout(template='plotly_white',height=460,xaxis_rangeslider_visible=False,margin=dict(l=12,r=12,t=20,b=12),legend=dict(orientation='h'))
    return f

st.set_page_config(page_title='BOX & RS v2.1.14',layout='wide')
st.title('BOX & RS v2.1.14')
st.caption('先人の基本形状候補と独自研究（④相談・⑤先物回復監視）を分離。研究用・自動発注なし。')
st.markdown('**00 操作案内**：03 ETFまたは銘柄指定 → 01 分析 → 07 取得確認 → 06 銘柄選択 → 08 相談文作成 → 09 コピー（11 TXT保存も可）。業種内全構成株を選ぶと32 ランキング（01分析後）。02 基本結果、31 BOXチャート（31-1 画像コピー・31-2 PNG保存）、10 全データZIP保存。')
region=st.radio('市場',['米国株','日本株'],horizontal=True)
japan=region=='日本株'; sectors=JP if japan else US; refs=JP_REFS if japan else US_REFS; benchmark='1306.T' if japan else 'SPY'
now=datetime.now(ZoneInfo('Asia/Tokyo' if japan else 'America/New_York')); today=now.date(); cal=mcal.get_calendar('JPX' if japan else 'NYSE')
latest=latest_closed(cal.schedule(start_date=today-timedelta(days=20),end_date=today),now)
asof=st.date_input('基準日（確定日足）',latest,max_value=latest,key='asof'+region)
sessions=cal.valid_days(start_date=asof-timedelta(days=1100),end_date=asof+timedelta(days=10)).tz_localize(None).normalize(); expected=sessions[sessions<=pd.Timestamp(asof)][-1]
mode=st.radio('分析対象',['市場・全セクター',SINGLE_ETF_MODE,'業種内の全構成株','個別銘柄を直接指定'],horizontal=True)
chosen=[]; upload=None
if mode=='業種内の全構成株':
    chosen=st.multiselect('対象業種（全選択可）',list(sectors),default=['1626.T' if japan else 'XLK'],format_func=lambda t:f'{t} {sectors[t]}')
    upload=st.file_uploader('構成銘柄CSV（任意：ticker,name,sector,source_date,weight）',type=['csv'])
    st.caption('CSVなし：米国は公式ETF保有一覧、日本はJPX全内国株17業種分類。日本はETF実保有一覧ではありません。全業種は処理負荷が大きいため1業種ずつ推奨。01分析後、32-1で強い銘柄を抽出できます。')
direct=None
if mode==SINGLE_ETF_MODE:
    options=etf_options(refs,sectors)
    st.markdown('**03 市場指数・業種ETFを1本だけ指定**')
    selected_etf=st.selectbox('03 相談対象ETF（構成株の指定は不要）',list(options),index=list(options).index('1626.T' if japan else 'XLK'),format_func=lambda t:f'{t} ｜ {options[t]}',key='single_etf2211_'+region)
    direct,chosen=etf_selection(selected_etf,refs,sectors)
    st.info(f'単独相談対象：{selected_etf} ｜ {options[selected_etf]}（構成株は分析しません）')
    st.caption(f'比較用に市場ETF {benchmark} も取得しますが、基本件数・06の相談対象は選択したETFの1件だけです。')
if mode=='個別銘柄を直接指定':
    watch=pd.read_csv('japan_watchlist.csv' if japan else 'us_watchlist.csv',dtype=str)
    st.markdown('**03 銘柄指定：所属業種 → 銘柄選択**')
    sec=st.selectbox('所属業種（先に選択）',list(sectors),index=list(sectors).index('1629.T' if japan else 'XLK'),format_func=lambda x:f'{x} ｜ {sectors[x]}',key='direct_sec219_'+region)
    watch=watch.loc[watch.sector.eq(sec)].dropna(subset=['ticker','name']).drop_duplicates('ticker')
    names_watch=watch.set_index('ticker').name.to_dict()
    st.caption(f'{sectors[sec]}：登録済み主要銘柄候補 {len(watch)} 件。時価総額順位・最新の全構成銘柄一覧ではありません。')
    if not watch.empty:
        with st.expander('主要銘柄コード・名称一覧',expanded=True):
            st.dataframe(watch[['ticker','name']].rename(columns={'ticker':'銘柄コード','name':'銘柄名'}),hide_index=True,use_container_width=True)
    opts=['選択してください','手入力']+watch.ticker.tolist()
    pick=st.selectbox('03 銘柄指定（コード・名称で検索）',opts,format_func=lambda x:f'{x} ｜ {names_watch[x]}' if x in names_watch else x,key='direct_pick219_'+region+'_'+sec)
    ticker=name=''
    if pick=='手入力':
        ticker=st.text_input('銘柄コード',key='direct_ticker219_'+region+'_'+sec).strip().upper()
        if japan and ticker.isdigit(): ticker+='.T'
        name=st.text_input('銘柄名',key='direct_name219_'+region+'_'+sec).strip()
    elif pick in names_watch:
        ticker,name=pick,names_watch[pick]
    if re.fullmatch(r'[A-Z0-9.\-]+',ticker) and name and sec in sectors:
        direct=dict(ticker=ticker,name=name,sector=sec,source_date='登録一覧・利用者指定（未照合）',weight=None); chosen=[sec]
        st.info(f'対象：{ticker} ｜ {name} ／ {sectors[sec]}')

raw=upload.getvalue() if upload else None
key=(region,str(expected),mode,tuple(chosen),tuple(direct.items()) if direct else (),hashlib.sha256(raw).hexdigest() if raw else '')
st.caption(f'株価基準日 {expected.date()}（取引所終了30分後から対象）。株価は調整価格、基本検査のみ・独立照合なし。')
if st.button('01 分析する',type='primary',disabled=(mode=='業種内の全構成株' and not chosen) or (mode in ('個別銘柄を直接指定',SINGLE_ETF_MODE) and direct is None)):
    st.session_state.pop('sector_rank2214',None); st.session_state.pop('basic_result',None); st.session_state.pop('copy_result',None); st.session_state.pop('recovery215',None)
    issues=[]; omitted=[]; parts=[]
    if mode=='市場・全セクター':
        for t,n in {**refs,**sectors}.items(): parts.append(pd.DataFrame([dict(ticker=t,name=n,sector=t,source_date='ETF指定',weight=None)]))
    elif direct is not None:
        parts.append(pd.DataFrame([direct]))
    else:
        try:
            if raw:
                f=pd.read_csv(BytesIO(raw),dtype=str); f=f[['ticker','name','sector']+[c for c in ('source_date','weight') if c in f]].copy()
                for c in ('ticker','sector'): f[c]=f[c].str.strip().str.upper()
                if not f.ticker.str.fullmatch(r'[A-Z0-9.\-]+').fillna(False).all() or f.duplicated(['ticker','sector']).any(): raise ValueError('無効・重複銘柄あり')
                if 'source_date' not in f: f['source_date']='不明'
                if 'weight' not in f: f['weight']=None
                f['weight']=pd.to_numeric(f.weight,errors='coerce')
            elif japan:
                f,stamp=jpx_list(); f=f.assign(source_date=stamp,weight=None)
            else: f=None
            for sec in chosen:
                try:
                    if f is not None: a=f[f.sector==sec].copy()
                    else:
                        a,ex=official_us(sec); omitted.extend((sec,n) for n in ex)
                    if a.empty: raise ValueError('該当なし')
                    mask=a.name.map(nonstock); omitted.extend((sec,n) for n in a.loc[mask,'name']); a=a.loc[~mask]
                    if a.empty: raise ValueError('株式銘柄なし')
                    parts.append(a)
                except Exception as e: issues.append((sec,str(e)))
        except Exception as e: issues.append(('一覧',str(e)))
    if not parts: st.error('銘柄一覧を取得できませんでした。'+str(issues)); st.stop()
    members=pd.concat(parts,ignore_index=True)
    progress=st.empty()
    data,fail,log=acquire(yf,benchmark,list(sectors) if mode=='市場・全セクター' else chosen,members.ticker.tolist(),asof-timedelta(days=1050),asof+timedelta(days=1),expected,sessions,20,progress.write)
    progress.empty()
    table,weeks,boxes=evaluate(members,data,fail,expected,sessions)
    st.session_state['basic_result']=(key,table,weeks,boxes,data,issues,omitted,log)
    st.session_state.pop('reference214',None)
    if needs_reference(japan,table,data):
        with st.spinner('1330.T 参考判定を取得中'):
            st.session_state['reference214']=(key,fetch_reference(yf,asof-timedelta(days=1050),asof+timedelta(days=1),expected,sessions))
result=st.session_state.get('basic_result')
from futures215_ui import render as render_futures215
render_futures215(st,yf,mcal,region,sectors,benchmark,expected,sessions,result,key,latest)
if not result or result[0]!=key:
    st.info('07 取得状況：現在の条件は未分析です。01 分析するを押してください。')
    st.stop()
_,table,weeks,boxes,data,issues,omitted,log=result
def sector_label(t): return f'{t} ｜ {sectors.get(t,refs.get(t,t))}'
st.header('02 基本判定の結果')
if issues: st.warning('構成一覧の取得不足：'+str(issues))
if mode=='業種内の全構成株' and any(str(v)!=str(expected.date()) for v in table.source_date): st.warning('構成一覧日と株価基準日は別です。過去当時の構成とは限りません。')
st.caption('対象 '+str(len(table))+'件／非株式等除外 '+str(len(omitted))+'件。判定保留・比較不可も表示します。')
a,b=counts(table); c1,c2=st.columns(2); c1.metric('日中天井突破候補',int(table.darvas_final_group.eq(BREAK).sum())); c2.metric('上位BOX確認・維持',int(table.darvas_final_group.eq(HIGHER).sum()))
if not table.darvas_final_group.isin([BREAK,HIGHER]).any(): st.info('基本BOX候補0件。無理に選びません。')
with st.expander('業種別の件数',expanded=True):
    st.write('ステージ'); st.dataframe(a.rename(index=sector_label),use_container_width=True); st.write('ダーバス'); st.dataframe(b.rename(index=sector_label,columns=display_group),use_container_width=True)
    st.caption('警戒にはBOXの下降方向と床割れなどが含まれます。個別グラフの理由を確認してください。')
labels=dict(ticker='銘柄',name='名称',sector='業種',close='終値',weinstein_stage='ステージ形状候補',darvas_status='固定BOXの状態',darvas_final_group='BOX基本分類',darvas_top='固定天井',darvas_bottom='固定床',darvas_stack='前BOXとの関係',darvas_final_reason='判定理由')
view=table.reindex(columns=list(labels)).copy()
view['sector']=view['sector'].map(sector_label)
view['darvas_final_group']=view['darvas_final_group'].map(display_group)
st.dataframe(view.rename(columns=labels).round(3),hide_index=True,use_container_width=True)
st.caption('ステージは30週線と価格による形状候補。原典の抵抗・支持・出来高・市場・業種・相対強さの裁量判断は別途確認。BOXは日足近似の固定境界。実注文の約定を保証しません。')
with st.expander('07 データ取得状況を確認',expanded=True):
    status=table[['ticker','name','date','reason']].copy()
    status['取得状況']=status.ticker.map(lambda x:'取得済み・価格検査通過' if x in data and not data[x].empty and data[x].index[-1]==expected else '取得不可・価格検査未通過')
    status['週足']=status.ticker.map(lambda x:'あり' if x in weeks and len(weeks[x]) else 'なし')
    status['BOX履歴']=status.ticker.map(lambda x:'あり' if x in boxes and len(boxes[x]) else 'なし')
    st.dataframe(status.rename(columns={'ticker':'コード','name':'名称','date':'株価日','reason':'理由'}),hide_index=True)
    st.caption('一覧にない銘柄は今回の個別分析対象外。直接指定して01を押してください。')
if mode=='業種内の全構成株':
    render_sector_rank(st,table,data,benchmark,expected,sessions,key,sectors,issues,raw,consultation)
st.header('06 相談対象一覧・グラフ')
choices=table.ticker.unique().tolist(); names=table.drop_duplicates('ticker').set_index('ticker').name.to_dict(); t=st.selectbox('06 相談する銘柄',choices,format_func=lambda x:f'{x} ｜ {names.get(x,x)}',key='consult_target2211_'+region+'_'+mode)
if mode==SINGLE_ETF_MODE: st.caption('ETF単独分析のため、選択したETFだけが相談対象です。')
part=table[table.ticker==t]
r=part.iloc[0]
unit='円' if japan else '米ドル'
st.subheader(f'{t} ｜ {plain(r.get("name"))}')
st.caption(f'日足と確定週足を区別します。価格単位：{unit}。調整株価・独立照合なし。')
st.markdown('**ワインスタインの基本形状候補（週足）**')
st.write(plain(r.get('weinstein_stage')))
st.write('判定理由：'+plain(r.get('weinstein_reason')))
st.table(pd.DataFrame(week_items(r,weeks.get(t)),columns=['確認項目','数値・状態']).set_index('確認項目'))
st.caption('1週間の変化を基本判定に使用。4週間の変化は参考表示のみで、独自ステージ判定を実行しません。')
st.markdown('**ダーバスの基本形状候補（日足）**')
v=box_view(r)
st.write(v['group'])
st.write('判定理由：'+v['reason'])
st.table(pd.DataFrame([
    ('BOXの方向（前BOXとの比較）',v['direction']),('当日の終値の位置',v['position']),
    ('固定天井突破',v['ceiling']),('固定床割れ',v['floor']),('過去の突破後の参考床',v['reference']),
    ('固定BOXの状態',v['status']),('日足終値',v['close']),('固定天井',v['top']),('固定床',v['bottom']),('BOX確定日',v['confirmed']),
],columns=['確認項目','数値・状態']).set_index('確認項目'))
st.info(v['summary'])
st.caption('当日の未発生は過去に一度も割れていないという意味ではありません。警戒分類は下降方向だけでも成立します。')
st.caption('独自ステージ・日足補助判定・CMF等は④の相談文作成時に計算します。32の独自ランキングでも必要な資金指標を計算します。基本判定を上書きしません。')
if t in weeks and len(weeks[t]):
    embed_chart(chart_html(weeks[t],unit,weekly=True),height=620,scrolling=True)
    with st.expander('従来の週足チャート（比較用）'):
        st.plotly_chart(weekly_chart(weeks[t].tail(60)),use_container_width=True)
    with st.expander('週別の基本ステージ履歴'):
        st.dataframe(weeks[t][['Actual','Close','MA30','MAChange1','Stage','StageReason']].tail(60).rename(columns={'Actual':'確定週日付','Close':'週終値','MA30':'30週線','MAChange1':'30週線1週変化%','Stage':'基本ステージ候補','StageReason':'判定理由'}).round(4),hide_index=True)
st.subheader('31 BOXチャート（初心者向け）')
if t in boxes and len(boxes[t]):
    embed_chart(beginner_chart_html(boxes[t],unit,ticker=t,name=plain(r.get("name"))),height=1150,scrolling=True)
    st.caption('①足元を拡大（候補の両境界がある場合は初期5営業日、それ以外は10営業日）と②大きな流れを切替。紫の破線＝新BOX候補（未確定）、橙枠＝高安の参考範囲、水色＝基本固定BOX。候補は現境界がそろった日以降のみ描画。基本・独自判定の計算には不使用。')
    with st.expander('従来のスマホ固定BOX（比較用）'):
        embed_chart(chart_html(boxes[t],unit),height=620,scrolling=True)
    with st.expander('従来の固定BOXチャート（比較用）'):
        st.plotly_chart(darvas_figure(boxes[t].tail(100)),use_container_width=True)
else: st.info('固定BOXグラフなし（比較不可の場合もあります）。')
st.header('価格品質・分割診断')
selected_log=pd.DataFrame([row for row in log if row.get('ticker')==t])
st.dataframe(selected_log,hide_index=True)
st.caption('同じ配信元の Close（分割調整済みの場合あり）と Adj Close、分割記録を比較します。独立照合ではなく、診断だけで価格を修正しません。')
dk=(key,t)
if st.button('選択銘柄の価格・分割情報を確認'):
    try:
        diagnostic=diagnose_actions(yf,t,asof-timedelta(days=1050),asof+timedelta(days=1),expected,sessions)
        st.session_state['action_diag']=(dk,diagnostic)
    except Exception as e:
        st.session_state.pop('action_diag',None); st.error(str(e))
diag=st.session_state.get('action_diag')
if diag and diag[0]==dk:
    st.dataframe(diag[1],use_container_width=True)
    st.download_button('価格診断CSV',csv(diag[1],True),f'{t}_diagnostic.csv')
if t not in data: st.warning('価格検査未通過。分割記録だけで解除しません。再分析で有効な調整価格を取得できるまで保留します。')
st.subheader('独立価格照合・参考ETF（診断専用）')
st.caption('外部CSVは別の配信元から取得した同一銘柄・同一調整基準の Date,Close 列。出所は利用者が確認。自動修正・保留解除は行いません。')
external=st.file_uploader('外部価格CSV（選択銘柄）',type=['csv'],key='external'+t)
source=st.text_input('外部価格の出所・調整基準',key='source'+t)
comparison=None
if external and source.strip() and diag and diag[0]==dk:
    try:
        from independent_check import compare_prices
        comparison=compare_prices(diag[1],pd.read_csv(external))
        st.dataframe(comparison); st.download_button('照合CSV',csv(comparison,True),f'{t}_comparison.csv')
    except Exception as e: st.error(str(e))
elif external: st.info('出所を入力し、先に価格・分割情報を確認してください。')
ref_result=st.session_state.get('reference214')
if japan and t=='1321.T' and st.button('1330.T 日経225連動ETFの参考判定（再取得）'):
    ref_result=(key,fetch_reference(yf,asof-timedelta(days=1050),asof+timedelta(days=1),expected,sessions))
    st.session_state['reference214']=ref_result
    st.session_state.pop('copy_result',None)
ref_current=ref_result[1] if ref_result and ref_result[0]==key else None
if ref_current is not None:
    st.subheader('1330.T ｜ 日経225連動ETF（参考）')
    st.caption('別銘柄・同じ配信元。1321.Tの独立照合や代替価格ではなく、基本件数に加算しません。')
    st.dataframe(pd.DataFrame(ref_current[1]))
    if ref_current[0] is not None: st.dataframe(ref_current[0])
    else: st.warning('参考判定も取得不可')
st.header('08 ChatGPTへ相談・保存')
st.caption('個別の独自判定はここで相談文を作成したときに計算します。32のランキングは別機能です。基本結果・分類・保存CSVを変更しません。')
topic=st.radio('08 相談テーマ',['総合','週足・ステージ','固定BOX・突破','市場・業種との比較','価格品質・取得確認'],horizontal=True)
choice=st.radio('相談範囲',['選択銘柄','全件（20件ずつ）'],horizontal=True)
block=st.selectbox('分割番号',list(range((len(table)+19)//20)),format_func=lambda i:f'{i+1}/{(len(table)+19)//20}') if choice.startswith('全件') else 0
p=part if choice=='選択銘柄' else table.iloc[block*20:(block+1)*20]
ck=(key,choice,block,t if choice=='選択銘柄' else '',topic)
if st.button('08 相談文を作成（基本＋独自比較）'):
    from consult_only import payload
    header=f'【BOX & RS v{VERSION}】{region}｜{expected.date()}｜調整株価・独立照合なし\n一覧不足={issues}／非株式除外={len(omitted)}\n構成一覧日と株価日を区別。\n旧警戒分類「警戒・下方向／参考床割れ」は下降方向だけでも成立。実際の床割れはdarvas_status・darvas_intraday・価格で区別。\n【基本件数】\n'+a.rename(index=sector_label).to_csv()+'\n'+b.rename(index=sector_label).to_csv()
    if mode==SINGLE_ETF_MODE:
        header+='\n【分析範囲】市場指数・業種ETF単独：'+t+' ｜ '+names[t]+'。構成株の集計ではない。市場ETFは比較用に取得し、基本件数には加えない。対業種RSが自己比較の場合は0であり、強弱判定には使わない。市場ETF自身の対市場RSも同様。'
    text=payload(p,data,benchmark,sessions,header)
    from evidence217 import evidence
    text+='\n【相談テーマ】'+topic+'\n【追加確認資料・基本判定には不使用】\n'+evidence(p,data,weeks,boxes,benchmark).to_csv(index=False,float_format='%.5f')
    text+='\n【解説依頼】基本判定と相談上の見立てを分け、未取得・不足は明記。12週・252日・出来高比較期間は研究用の目安で原典の固定条件ではない。次に必要な操作を番号で案内：03 銘柄指定、01 分析、07 取得確認、06 銘柄選択、08 相談文作成、09 コピー、10 ZIP保存、11 TXT保存、31 BOXチャート、32 セクター内ランキング（全構成株モード）。'
    if choice=='選択銘柄' and t in weeks: text+='\n【確定週足・直近40週】\n'+weeks[t].tail(40).to_csv()
    text+='\n【価格取得診断】\n'+pd.DataFrame([row for row in log if row.get('ticker') in set(p.ticker)]).to_csv(index=False)
    if choice=='選択銘柄' and diag and diag[0]==dk: text+='\n【同一配信元の価格・分割診断】\n'+diag[1].to_csv()
    if choice=='選択銘柄' and t in data:
        text+='\n【実際の日足・直近40本】\n'+data[t].tail(40).to_csv()
        if t in boxes:
            text+=small_box_text(boxes[t])
            text+='\n【固定BOX履歴】\n'+boxes[t].tail(40).to_csv()
        else:
            text+=small_box_text(None)
    if choice=='選択銘柄' and comparison is not None: text+='\n【外部CSV照合・出所自己申告】'+source+'\n'+comparison.to_csv()
    text+=reference_text(ref_current)
    st.session_state['copy_result']=(ck,text)
cr=st.session_state.get('copy_result')
if cr and cr[0]==ck: consultation(st,'09 相談用コピー',cr[1],'ChatGPTへ貼り付け。基本判定と独自判定を別に解説')
if cr and cr[0]==ck:
    st.download_button('11 相談文TXT保存',cr[1].encode('utf-8-sig'),f'consult_{t}_{expected.date()}.txt')
files={'basic.csv':csv(table),'stage_counts.csv':csv(a,True),'box_counts.csv':csv(b,True),'price_log.csv':csv(pd.DataFrame(log)),'source_issues.csv':csv(pd.DataFrame(issues,columns=['sector','reason'])),'excluded.csv':csv(pd.DataFrame(omitted,columns=['sector','name'])),'readme.txt':f'v{VERSION} {region} {expected.date()}｜基本判定のみ、調整株価・独立照合なし。旧警戒分類は下降方向だけでも成立し、床割れの発生を意味しません。画面の日本語表示のみ変更、CSV分類名は互換性のため維持。'}
if ref_current is not None:
    files['reference_1330/price_log.csv']=csv(pd.DataFrame(ref_current[1]))
    if ref_current[0] is not None: files['reference_1330/basic_reference.csv']=csv(ref_current[0])
for ticker,d in data.items(): files['prices/'+ticker+'.csv']=csv(d,True)
for ticker,w in weeks.items(): files['weekly/'+ticker+'.csv']=csv(w,True)
for ticker,h in boxes.items(): files['boxes/'+ticker+'.csv']=csv(h,True)
st.download_button('10 基本分析・価格履歴ZIP保存',pack(files),f'box2214_basic_{expected.date()}.zip')
