from datetime import date
import pandas as pd
from copy_ui import consultation
from nisa import *

def render(st):
    st.header('NISA・オールカントリー｜長期資産形成専用')
    st.info('個別株のステージやBOX判定を、この画面の購入・売却・積み立て停止に連動させません。自動売買なし。')
    st.caption('円建て・入力は任意。証券会社の実績を転記してください。口座連携なし。入力は画面セッション内のみ。共有環境での入力・相談コピーに注意。')
    start=st.number_input('計画開始年',2024,2090,2026,step=1); years=st.number_input('積み立て計画年数',1,30,5,step=1)
    st.write('積み立て完了後は長期保有する計画。NISAの非課税保有期間は無期限です。')
    a,b=st.columns(2); prior_t=a.number_input('開始年前のつみたて取得額（円）',min_value=0,step=10000); prior_g=b.number_input('開始年前の成長取得額（円）',min_value=0,step=10000)
    st.caption('売却による翌年以降の枠再利用、他商品への投資、制度変更には自動対応しません。売却なし・他商品含む取得額管理の簡易モデルです。実績と未実行予定を二重計上しないでください。')
    base=pd.DataFrame({'年':list(range(start,start+years)),'つみたて実績':0,'成長実績':0,'つみたて予定':0,'成長予定':0})
    st.write('成人向け現行制度の年間上限：つみたて120万円／成長240万円。生涯上限1,800万円（うち成長1,200万円）。')
    table=st.data_editor(base,hide_index=True,disabled=['年'],key=f'nisa_plan_{start}_{years}',use_container_width=True)
    try:
        s=plan_summary(table,prior_t,prior_g); c=st.columns(3); c[0].metric('取得実績',f'{s["実績"]:,} 円'); c[1].metric('未使用枠',f'{s["残枠"]:,} 円'); c[2].metric('予定実行後残枠',f'{s["予定後残枠"]:,} 円'); st.progress(s['実績']/TOTAL); st.caption(f'成長投資枠の生涯残額：{s["成長残枠"]:,} 円'); st.bar_chart(table.set_index('年'))
    except ValueError as e: st.error(str(e)); s=None
    st.download_button('30番｜計画表CSV保存',table.to_csv(index=False).encode('utf-8-sig'),'nisa_plan.csv')
    st.subheader('毎月積み立てと一括購入の損益を分けて確認')
    a,b=st.columns(2); pos=[]
    for col,label in [(a,'つみたて投資枠'),(b,'成長投資枠')]:
        with col:
            st.write(label); cost=st.number_input('取得元本（円）',min_value=0,step=10000,key=label+'_cost'); val=st.number_input('現在評価額（円）',min_value=0,value=None,step=10000,key=label+'_val'); p,r=position(cost,val) if val is not None else (None,None)
            if cost>0 and val is not None: st.metric('評価損益',f'{p:+,.0f} 円',f'{r:+.2f}%')
            else: st.caption('取得元本と現在評価額を入力してください。')
            pos.append((label,cost,val,p,r))
    st.caption('評価額は同じ基準日で入力。元本と現在評価額が同じ商品・保有分であることを確認。損益の違いだけで手法の優劣は決まりません。')
    st.subheader('240万円を一括／分割した場合の比較（仮定の価格）')
    amt=st.number_input('比較金額（円）',min_value=0,value=2400000,step=100000); c=st.columns(3); prices=[c[i].number_input(f'{i+1}回目の基準価額（1万口・円）',min_value=1,value=v,step=100) for i,v in enumerate([30000,27000,33000])]
    comp=comparison(amt,prices); st.dataframe(comp.round(2),hide_index=True,use_container_width=True); st.caption('架空の3時点の価格を変更して比較。最終回にすべて評価。手数料・現金利息・分配金なし、端数口数を許容。最安値を事前に知ることはできません。')
    st.subheader('下落時にどの程度の評価損になるか（想定）')
    baseval=st.number_input('評価額の想定（円）',min_value=0,value=18000000,step=100000); st.dataframe(pd.DataFrame({'下落率%':[-10,-20,-30,-40,-50],'評価損（円）':[-baseval*x//100 for x in [10,20,30,40,50]],'下落後評価額（円）':[baseval*(100-x)//100 for x in [10,20,30,40,50]]}),hide_index=True)
    st.caption('資産配分・生活資金の確認用。将来の下落率を予測するものではありません。')
    report='【NISA・オールカントリー長期相談／個別株分析と分離】\n計画開始年 '+str(start)+'／年数 '+str(years)+'／完了後は長期保有想定\n'
    report+='元本・評価額の開示は任意。短期ステージで積立を停止・一括購入する判断をしない。日本円建ての全世界株式・為替・分散・生活資金のリスクを初心者向けに説明。最新制度・商品情報が必要なら一次資料を検索し、予測と事実を分ける。\n'
    if st.checkbox('相談コピーに入力した金額を含める（任意）'):
        report+=table.to_csv(index=False)+'\n'+str(s)+'\n'+str(pos)
    consultation(st,'29番｜NISA長期相談コピー',report,'ChatGPTへ貼り付け。個別株の相談とは別に送信。')
    st.markdown('[金融庁 NISA制度](https://www.fsa.go.jp/policy/nisa2/)')
