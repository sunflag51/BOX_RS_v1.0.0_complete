"""Primary structural results; research data is carried in consultation text."""
import pandas as pd
from darvas_final import select,summarize,BREAK,HIGHER,WAIT,REJECT,UNKNOWN,EXCLUDED,GROUPS
from copy_ui import consultation
COLS=['sector','ticker','name','weinstein_stage','darvas_final_group','darvas_final_reason','close','darvas_bottom','darvas_top','darvas_status','darvas_intraday','darvas_confirmed','darvas_stack','darvas_higher_confirmed','darvas_candidate_top','darvas_candidate_bottom','darvas_reference_top','darvas_protective_floor','darvas_last_break','darvas_break_rvol','darvas_new_high252','darvas_history_start','darvas_reason','source_date','weight','reason']
EXTRA=['legacy_stage','weinstein_reason','weinstein_gap','weinstein_ma_change','weinstein_resistance','weinstein_support','weinstein_week_rvol','weinstein_resistance_break','extra_close_rvol_15','rvol','cmf','obv20','rs20_market','rs20_sector','status','kind','lower','upper','width_pct','width_change_1d_pp','width_change_5d_pp','prior_floor_state']
LABELS=dict(sector='業種',ticker='銘柄',name='名称',weinstein_stage='ステージ形状候補',darvas_final_group='BOX基本分類',darvas_final_reason='理由',close='終値',darvas_bottom='固定床',darvas_top='固定天井',darvas_status='ダーバス状態',darvas_intraday='日中突破',darvas_confirmed='BOX確認日',darvas_stack='前BOXとの関係',darvas_candidate_top='天井候補',darvas_candidate_bottom='床候補',darvas_reference_top='過去突破天井',darvas_protective_floor='参考リスク床',darvas_last_break='最終上限突破日',darvas_break_rvol='当日突破時RVOL',darvas_history_start='計算開始日',darvas_reason='ダーバス比較不可理由',source_date='構成一覧日',weight='保有比率%',reason='元の比較不可理由')
PROMPT='\n【相談の指示】先人の基本分類は上書きしない。ステージ形状候補とベース抵抗突破・出来高・市場業種の確認を区別。ダーバスの日中突破と終値定着、上位BOXの確認を区別。独自のCMF・OBV・RS・傾斜BOX・RVOL1.5倍・旧±1%ステージは補助研究として説明。判断不能は推測しない。候補0件なら無理に選ばない。研究用・売買指示ではない。\n'

def render(st,table,prefix,k,zip_data,expected):
    st.header('39番｜先人の基本ルールによる選別')
    st.caption('ワインスタインのステージ形状とダーバスの固定BOXは独立表示。RVOL1.5倍・終値突破・RS等は基本分類を変更しません。日足近似であり売買指示ではありません。')
    allrows=select(table); agg=summarize(allrows)
    a=allrows[allrows.darvas_final_group.eq(BREAK)]; b=allrows[allrows.darvas_final_group.eq(HIGHER)]
    c,d=st.columns(2); c.metric('日中天井突破（基本候補）',len(a)); d.metric('上位BOX確認／維持',len(b))
    if a.empty and b.empty: st.info('基本候補は0件です。無理に選びません。')
    st.dataframe(agg,hide_index=True,use_container_width=True)
    display=['ticker','name','weinstein_stage','darvas_status','close','darvas_top','darvas_bottom','darvas_candidate_top','darvas_protective_floor','darvas_final_reason']
    for group in GROUPS:
        g=allrows[allrows.darvas_final_group.eq(group)]
        with st.expander(f'{group}｜{len(g)}件',expanded=group in (BREAK,HIGHER)):
            st.dataframe(g.reindex(columns=display).rename(columns=LABELS).round(4),hide_index=True,use_container_width=True)
    text=prefix+'39番 基本分類（RVOL等の独自条件なし）\n'+agg.to_csv(index=False)+'\n'
    candidates=allrows[allrows.darvas_final_group.isin([BREAK,HIGHER])].reindex(columns=COLS+EXTRA)
    # All records, including waiting and failures, available for clipboard even when no candidates.
    ordered=pd.concat([allrows[allrows.darvas_final_group.isin([BREAK,HIGHER])],allrows[~allrows.darvas_final_group.isin([BREAK,HIGHER])]])
    blocks=max(1,(len(ordered)+19)//20)
    block=st.selectbox('全判定の相談分割（20件ずつ）',list(range(blocks)),format_func=lambda i:f'{i+1}/{blocks}',key=k+'finalblock')
    part=ordered.iloc[block*20:(block+1)*20]
    consultation(st,'39番｜基本判定・独自指標相談コピー',text+f'全件 {block+1}/{blocks}\n【基本ルールの結果】\n'+part.reindex(columns=COLS).round(5).to_csv(index=False)+'\n【独自の補助研究】\n'+part.reindex(columns=['sector','ticker']+EXTRA).round(5).to_csv(index=False)+PROMPT,'37番で個別グラフ。0件なら無理に選ばない')
    st.download_button('39番｜全判定理由ZIP保存',zip_data({'darvas_final_all.csv':allrows.reindex(columns=COLS+EXTRA).to_csv(index=False).encode('utf-8-sig'),'darvas_final_candidates.csv':candidates.to_csv(index=False).encode('utf-8-sig'),'darvas_final_summary.csv':agg.to_csv(index=False).encode('utf-8-sig'),'study.txt':text+PROMPT}),f'box200_basic_{expected.date()}.zip',key=k+'finalzip')
