"""Additive Streamlit research view; no data acquisition or existing rule changes."""
from darvas_final import select,summarize,BREAK,HIGHER,WAIT,REJECT,UNKNOWN,EXCLUDED,GROUPS
from copy_ui import consultation

COLS=['sector','ticker','name','darvas_final_group','darvas_final_reason','close','darvas_bottom','darvas_top','darvas_status','darvas_intraday','darvas_confirmed','darvas_stack','rvol','cmf','obv20','rs20_market','rs20_sector','status','kind','source_date','weight','reason']
LABELS=dict(sector='業種',ticker='銘柄',name='名称',darvas_final_group='最終判定',darvas_final_reason='理由',close='終値',darvas_bottom='固定床',darvas_top='固定天井',darvas_status='ダーバス参考状態',darvas_intraday='日中突破',darvas_confirmed='BOX確認日',darvas_stack='前BOXとの関係',rvol='RVOL',cmf='CMF20',obv20='OBV20指標値',rs20_market='対市場RS20%',rs20_sector='対業種RS20%',status='独自BOX状態',kind='独自BOX形状',source_date='構成一覧日',weight='保有比率%',reason='元の比較不可理由')


def render(st,table,prefix,k,zip_data,expected):
    st.header('39番｜ダーバス参考・最終銘柄選別（全選択業種）')
    st.caption('34〜38番の結果は変更しません。原典の考え方に沿った日足近似の水平BOXのみで最終選別。CMF・OBV・RS・傾斜BOXは参考表示のみ。')
    rv=float(st.number_input('終値上限突破の追加出来高基準（RVOL倍）',min_value=1.0,max_value=5.0,value=1.5,step=0.1,key=k+'final_rvol'))
    st.caption('1.5倍は独自の初期設定で、ダーバス原典の固定数値ではありません。新しい上位BOXの確認・維持は別枠。過去の突破時の出来高は確認していません。')
    allrows=select(table,rv); agg=summarize(allrows)
    a=allrows[allrows.darvas_final_group.eq(BREAK)]; b=allrows[allrows.darvas_final_group.eq(HIGHER)]
    c,d=st.columns(2); c.metric('終値突破＋出来高',len(a)); d.metric('上位BOX確認／維持',len(b))
    if a.empty and b.empty: st.info('今回の設定では最終候補は0件です。無理に候補を選びません。')
    st.dataframe(agg,hide_index=True,use_container_width=True)
    for group in GROUPS:
        g=allrows[allrows.darvas_final_group.eq(group)]
        with st.expander(f'{group}｜{len(g)}件',expanded=group in (BREAK,HIGHER)):
            st.dataframe(g.reindex(columns=COLS).rename(columns=LABELS).round(4),hide_index=True,use_container_width=True)
    st.caption('取得失敗・比較不可・非株式候補も分母に残します。下限割れは終値または日中安値で判定。上下両方の突破は順序不明として比較不可。売買指示・収益保証ではありません。')
    text=prefix+f'39番 最終選別｜RVOL基準 {rv:.2f}倍（独自追加条件）\n'+agg.to_csv(index=False)+'\n'
    candidates=allrows[allrows.darvas_final_group.isin([BREAK,HIGHER])].reindex(columns=COLS)
    blocks=max(1,(len(candidates)+19)//20)
    block=st.selectbox('最終候補の相談分割（20件ずつ）',list(range(blocks)),format_func=lambda i:f'{i+1}/{blocks}',key=k+'finalblock')
    consultation(st,'39番｜最終選別相談コピー',text+f'候補 {block+1}/{blocks}\n'+candidates.iloc[block*20:(block+1)*20].round(5).to_csv(index=False),'37番で選別銘柄のグラフ確認。0件なら無理に選ばない')
    st.download_button('39番｜最終選別・全判定理由ZIP保存',zip_data({'darvas_final_all.csv':allrows.reindex(columns=COLS).to_csv(index=False).encode('utf-8-sig'),'darvas_final_candidates.csv':candidates.to_csv(index=False).encode('utf-8-sig'),'darvas_final_summary.csv':agg.to_csv(index=False).encode('utf-8-sig'),'study.txt':text}),f'box113_darvas_final_{expected.date()}.zip',key=k+'finalzip')
