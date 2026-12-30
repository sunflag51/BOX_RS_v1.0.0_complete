"""Independent sector comparison; never modifies the basic table or classifications."""
import numpy as np
import pandas as pd
from engine import indicators, aligned_return
from darvas_final import extra, EXCLUDED, REJECT, UNKNOWN

STAGE2='第2ステージ候補（上昇）'
STRONG='上昇・相対強さ候補'
RELATIVE='業種より強い・条件確認待ち'
WEAK='業種を上回らない'
MISSING='比較不可'


def ranking(table,data,benchmark,expected,sessions):
    """Rank only valid comparisons, using the same 21 exchange sessions for all."""
    expected=pd.Timestamp(expected).normalize()
    window=pd.DatetimeIndex(sessions).tz_localize(None).normalize()
    window=window[window<=expected][-21:]
    def valid(d):
        if d is None or len(window)!=21 or window[-1]!=expected or d.empty or d.index[-1]!=expected or not d.index.is_unique:
            return False
        c=pd.to_numeric(d.Close.reindex(window),errors='coerce')
        return bool(np.isfinite(c).all() and (c>0).all())
    rows=[]
    for r in table.to_dict('records'):
        t,s=r['ticker'],r['sector']; d=data.get(t); sec=data.get(s); market=data.get(benchmark)
        z={k:r.get(k) for k in ('ticker','name','sector','source_date','date','close','weinstein_stage','darvas_stack','darvas_status','darvas_final_group')}
        z.update(rs20_sector=np.nan,rs20_market=np.nan,return20=np.nan,cmf=np.nan,obv20=np.nan,rvol=np.nan,break15='比較不可／未確認',label=MISSING,reason='')
        if t in (s,benchmark) or r.get('darvas_final_group')==EXCLUDED:
            z['reason']='指数・ETF自身または非株式候補は順位対象外'
        elif not valid(d) or str(r.get('date'))[:10]!=str(expected.date()):
            z['reason']='基準日または直近21営業日の株価不足'
        else:
            z['return20']=100*(d.Close.loc[window[-1]]/d.Close.loc[window[0]]-1)
            if valid(market): z['rs20_market']=aligned_return(d.loc[window],market,20)
            if valid(sec): z['rs20_sector']=aligned_return(d.loc[window],sec,20)
            # Exact calendar window; no skipped trading days in indicator calculations.
            try:
                q=d.loc[window]; a=indicators(q).iloc[-1]
                z.update(cmf=a.CMF,obv20=a.OBV20,rvol=a.RVOL,break15=extra({**r,'rvol':a.RVOL}))
            except (KeyError,ValueError,IndexError,TypeError): pass
            if not np.isfinite(z['rs20_sector']): z['reason']='業種ETFの比較価格不足'
            elif z['rs20_sector']<=0: z.update(label=WEAK,reason='対業種RS20が0以下')
            else:
                checks=[(r.get('weinstein_stage')==STAGE2,'第2ステージ未確認'),(z['return20']>0,'株価20日上昇なし'),(z['rs20_market']>0,'対市場RS20プラス未確認'),(z['cmf']>0,'CMFプラス未確認'),(z['obv20']>0,'OBVプラス未確認'),(r.get('darvas_stack')=='上方','BOX上方未確認'),(r.get('darvas_final_group') not in (REJECT,UNKNOWN,EXCLUDED,None),'BOX警戒・比較不可')]
                unmet=[why for ok,why in checks if not ok]
                z.update(label=RELATIVE if unmet else STRONG,reason='／'.join(unmet) or '上昇・相対強さ・資金指標・BOX方向の研究条件を確認')
        rows.append(z)
    out=pd.DataFrame(rows)
    if out.empty: return out
    out['rank']=pd.Series(pd.NA,index=out.index,dtype='Int64')
    for _,g in out.groupby('sector',sort=False):
        good=g.rs20_sector.notna()
        if good.sum()>=2:
            out.loc[g.index[good],'rank']=g.loc[good,'rs20_sector'].rank(method='min',ascending=False).astype('Int64')
    return out.sort_values(['sector','rank','ticker'],na_position='last').reset_index(drop=True)


def coverage(g):
    return int(g.rs20_sector.notna().sum()),len(g)


LABELS={'rank':'業種内順位','ticker':'コード','name':'名称','sector':'業種','source_date':'構成一覧日','date':'株価日','close':'終値','weinstein_stage':'基本ステージ','darvas_stack':'基本BOX方向','darvas_status':'基本BOX状態','darvas_final_group':'基本BOX分類','rs20_sector':'対業種RS20%','rs20_market':'対市場RS20%','return20':'株価20日騰落%','cmf':'CMF20','obv20':'OBV20正規化','rvol':'RVOL','break15':'終値突破＋出来高1.5倍','label':'独自監視区分','reason':'理由'}


def render(st,table,data,benchmark,expected,sessions,key,sectors,issues,raw,copy_func):
    st.header('32 セクター内・強い銘柄ランキング（独自研究）')
    st.caption('先人の基本判定は読み取りのみ。対業種RS20の高い順。同率は同順位。購入条件ではありません。')
    if st.button('32-1 強い銘柄を抽出する',type='primary'):
        st.session_state.pop('sector_rank2214',None)
        with st.spinner('取得済み価格から相対強さを比較中'):
            st.session_state['sector_rank2214']=(key,ranking(table,data,benchmark,expected,sessions))
    cached=st.session_state.get('sector_rank2214')
    if not cached or cached[0]!=key: return
    allr=cached[1]
    if allr.empty: st.info('比較対象なし'); return
    sec=st.selectbox('32-2 ランキングの業種',allr.sector.unique().tolist(),format_func=lambda x:f'{x} ｜ {sectors.get(x,x)}',key='rank_sec2214_'+str(key[0]))
    g=allr[allr.sector.eq(sec)].copy(); n,total=coverage(g)
    st.caption(f'株価基準日 {expected.date()} ／ 比較可能 {n}/{total}件 ／ 構成一覧日 '+', '.join(map(str,g.source_date.unique())))
    if raw: st.warning('利用者CSVの範囲内順位です。全構成銘柄の網羅は未確認。')
    if issues or n<total: st.warning(f'一覧・価格に不足あり。取得済み範囲の順位です。 一覧不足: {issues}')
    if n<2: st.warning('比較可能な銘柄が2件未満なので、順位は付けません。')
    if str(key[0])=='日本株': st.caption('日本株はJPXの17業種分類。ETF実保有一覧ではありません。')
    else: st.caption('米国株は取得時点の公式ETF保有一覧（CSV指定時を除く）。過去時点の構成を保証しません。')
    st.caption('対業種RS20がプラスでも株価は下落している場合があります。基準は研究用。出来高1.5倍は突破確認の参考で、通常の監視候補には必須ではありません。')
    scope=st.radio('32-3 表示範囲',['上昇・相対強さ候補','対業種RSプラス全件','全件（比較不可含む）'],index=1,horizontal=True)
    limit=st.selectbox('表示件数',[5,10,20,50,'全件'],index=1)
    shown=g[g.label.eq(STRONG)] if scope=='上昇・相対強さ候補' else g[g.rs20_sector.gt(0)] if scope=='対業種RSプラス全件' else g
    if limit!='全件': shown=shown.head(limit)
    if shown.empty: st.info('該当なし。無理に候補を選びません。')
    cols=['rank','ticker','name','label','close','weinstein_stage','rs20_sector','rs20_market','return20','cmf','obv20','rvol','darvas_stack','darvas_status','break15','reason']
    st.dataframe(shown[cols].rename(columns=LABELS).round(3),hide_index=True,use_container_width=True)
    st.caption('詳しい条件：第2候補、株価20日プラス、対市場・対業種RS20プラス、CMF・OBVプラス、基本BOX上方かつ警戒・比較不可なし。その他は相対強さのみの監視枠。')
    if not shown.empty:
        pick=st.selectbox('32-4 詳しく見る銘柄',shown.ticker.tolist(),format_func=lambda x:f'{x} ｜ {shown.loc[shown.ticker.eq(x),"name"].iloc[0]}')
        if st.button('32-5 06の個別相談にセット'):
            st.session_state['consult_target2211_'+str(key[0])+'_'+str(key[2])]=pick
            st.session_state.pop('copy_result',None)
            st.info(f'{pick} を06に設定しました。下の06をご覧ください。')
    report=f'【BOX & RS v2.1.14 セクター内ランキング・独自研究】{key[0]}｜{sec}｜株価日 {expected.date()}｜比較可能 {n}/{total}件｜一覧不足={issues}｜利用者CSV={bool(raw)}\n構成一覧日と株価日は別。日本株はJPX業種分類、米国株は取得時点のETF保有一覧（CSV指定時を除く）。取得済み範囲の順位、基本判定は上書きしない。表示条件={scope}、表示件数={limit}。\n'+shown.rename(columns=LABELS).to_csv(index=False,float_format='%.5f')+'\n【相談指示】相対的な強さと実際の株価上昇を区別し、初心者向けに監視候補と不足を解説。売買指示ではない。'
    copy_func(st,'32-6 ランキング相談用コピー',report,'ChatGPTへ貼り付け。業種内の強い銘柄を比較')
    st.download_button('32-7 業種内全件CSV保存',g.rename(columns=LABELS).to_csv(index=False).encode('utf-8-sig'),f'sector_rank_{sec}_{expected.date()}.csv')
