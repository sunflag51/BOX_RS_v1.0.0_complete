from datetime import datetime,timedelta,timezone
import pandas as pd
from futures215 import FUTURES,CONTEXT,quote,cash_anchor,cash_is_open,direction,recovery_table,iso,bar_closes
from price_data import extract
from copy_ui import consultation


def render(st,yf,mcal,region,sectors,benchmark,expected,sessions,result,key,latest):
    with st.container(border=True):
        st.subheader('⑤ 先物・セクター回復監視（独自研究／基本判定とは別）')
        st.caption('先物は予告、現物日足は結果、確定週足は大きな方向。購入判定・発注には使用しません。')
        if region!='米国株':
            st.info('米国先物は日本市場への外部参考です。日本株との直接の一致判定は行いません。')
        if st.button('⑤-A 米国先物・現物の5分足を取得',key='fetch215'):
            st.session_state.pop('futures215',None)
            try:
                from universe_sources import US
                cash={'SPY':'S&P500 ETF',**US}
                names={**FUTURES,**CONTEXT,**cash}
                with st.spinner('5分足を取得中（Yahoo Finance、遅延あり）'):
                    raw=yf.download(list(names),period='5d',interval='5m',auto_adjust=False,prepost=False,threads=True,progress=False,ignore_tz=False,group_by='ticker',timeout=15)
                    now=pd.Timestamp(datetime.now(timezone.utc)); et=now.tz_convert('America/New_York').date()
                    schedule=mcal.get_calendar('NYSE').schedule(start_date=et-timedelta(days=15),end_date=et+timedelta(days=1))
                    anchor=cash_anchor(schedule,now); opened=cash_is_open(schedule,now)
                    rows=[]; series={}
                    for t,n in names.items():
                        try: frame=extract(raw,t,False)
                        except Exception: frame=None
                        r=quote(frame,now,anchor,t,n)
                        if t in cash and not opened:
                            r.update({'状態':'現物通常取引時間外・比較保留','基準比%':float('nan'),'60分騰落%':float('nan')})
                        rows.append(r)
                        if t in FUTURES and r['状態']=='有効（参考）':
                            s=bar_closes(frame,now).loc[anchor:]; series[t]=100*(s/s.iloc[0]-1)
                    st.session_state['futures215']=(now,anchor,opened,pd.DataFrame(rows),series)
            except Exception as e: st.error('取得・計算保留：'+str(e))
        snapshot=st.session_state.get('futures215'); notes=[]; raw_series={}
        if snapshot:
            now,anchor,opened,allrows,raw_series=snapshot
            current=pd.Timestamp(datetime.now(timezone.utc))
            stale=current-now>pd.Timedelta(minutes=20)
            if not stale:
                et=current.tz_convert('America/New_York').date()
                try:
                    schedule=mcal.get_calendar('NYSE').schedule(start_date=et-timedelta(days=15),end_date=et+timedelta(days=1))
                    stale=cash_anchor(schedule,current)!=anchor or cash_is_open(schedule,current)!=opened
                except Exception:
                    stale=True
            allrows=allrows.copy()
            if not stale:
                ages=(current-pd.to_datetime(allrows['最新足終了JST'],utc=True)).dt.total_seconds()/60
                allrows['最新足遅れ分']=ages
                expired=allrows['状態'].eq('有効（参考）') & (ages>20)
                allrows.loc[expired,'状態']='保留：最新足が20分超前'
                allrows.loc[expired,['基準比%','60分騰落%','変化bp']]=float('nan')
            futures=allrows[allrows.ticker.isin(FUTURES)].copy(); context=allrows[allrows.ticker.isin(CONTEXT)].copy(); cash=allrows[~allrows.ticker.isin({**FUTURES,**CONTEXT})].copy()
            label='保存時点の結果のみ・再取得必要' if stale else direction(futures)
            st.write('取得時刻（日本時間）：'+iso(now)); st.write('共通基準：直近の米国現物通常取引終了時刻 '+iso(anchor)+' の先物等5分足終値（清算値ではない）')
            if stale: st.warning('取得から20分超経過、取引状態変化、または時刻確認不能。現在の状態として扱わず再取得してください。')
            st.subheader(label); st.dataframe(futures.round(3),hide_index=True,use_container_width=True)
            st.caption('±0.10%以内は横ばい。60分前の足がない場合は不明。限月交代・祝日・配信遅延・休場には注意。連続先物の限月交代は自動検証していません。')
            if raw_series:
                chart=pd.concat(raw_series,axis=1).sort_index(); chart.index=chart.index.tz_convert('Asia/Tokyo')
                st.line_chart(chart)
            st.write('VIX・10年債利回り（参考）'); st.dataframe(context.round(3),hide_index=True,use_container_width=True)
            st.caption('VIXは指数値、^TNXは利回り%。変化bpは利回りの差×100。配信時刻は先物と異なり得ます。')
            st.write('現物市場・全11業種ETF（通常取引中のみ比較）'); st.dataframe(cash.round(3),hide_index=True,use_container_width=True)
            valid=cash[cash['状態'].eq('有効（参考）')].set_index('ticker')
            confirmed=[]
            for t in cash.ticker:
                if t=='SPY': continue
                if not stale and t in valid.index and 'SPY' in valid.index:
                    a=valid.loc[t]; b=valid.loc['SPY']; times=pd.to_datetime([a['最新足終了JST'],b['最新足終了JST']],utc=True)
                    if abs(times[0]-times[1])<=pd.Timedelta(minutes=5):
                        relative=100*((1+a['基準比%']/100)/(1+b['基準比%']/100)-1)
                        confirmed.append({'ticker':t,'現物基準比%':a['基準比%'],'現物対SPY相対変化%':relative,'現物参考状態':'絶対・相対とも上昇' if a['基準比%']>0 and relative>0 else '両方上昇ではない'})
            if confirmed: st.dataframe(pd.DataFrame(confirmed).round(3),hide_index=True)
            elif opened: st.info('同時刻の現物比較は未確認')
            notes.append(f'取得JST={iso(now)} 基準JST={iso(anchor)} 保存時点の集計={label} 現物通常取引中={opened}\n'+allrows.to_csv(index=False)+'\n現物同時刻比較\n'+pd.DataFrame(confirmed).to_csv(index=False))
            st.download_button('先物・現物スナップショットCSV',allrows.to_csv(index=False).encode('utf-8-sig'),'futures215_snapshot.csv')
        st.markdown('**⑤-B 確定日足のセクター回復ランキング（独自）**')
        st.caption('4条件：5日騰落プラス、RS20の5日変化プラス、直近5日安値の切り上げ、20日線より上。各1点。同点はRS改善幅順。未検証の研究条件です。CMF・OBVは参考のみ。')
        if result and result[0]==key:
            if st.button('⑤-B 日足回復候補を計算',key='recovery215'):
                st.session_state['recovery215']=(key,id(result[1]),recovery_table(result[4],result[1],benchmark,sectors,expected,sessions))
            rr=st.session_state.get('recovery215')
            if rr and rr[0]==key and rr[1]==id(result[1]):
                f=rr[2]; st.dataframe(f.round(3),hide_index=True,use_container_width=True)
                if expected.date()!=latest: st.warning('過去の確定日足を選択中。現在の先物と同日の分析ではありません。')
                st.caption('第4候補でも日足が反発することがあります。基本週足・BOXの判定は変えません。個別株モードでは未取得業種が保留になります。')
                notes.append('確定日足回復研究（先物と日付を混同しない）\n'+f.to_csv(index=False))
                st.download_button('回復候補CSV',f.to_csv(index=False).encode('utf-8-sig'),'recovery215.csv')
        else: st.info('①で「市場・全セクター」を分析後、⑤-Bを実行してください。⑤-Aは単独でも実行できます。')
        if notes:
            text='【BOX & RS v2.1.5 先物・回復相談】独自研究／Yahoo Finance・独立照合なし\n'+region+' 確定日足選択='+str(expected.date())+'\n'+'\n'.join(notes)+'\n【相談】先物は予告として扱い、現物・RS・確定週足と分けて説明。第3・第4での反発と回復兆候を区別し、データ遅延・限月交代・取得不足を指摘。必要なら金利・経済指標・決算のニュースと発表時刻を独立に確認。売買指示ではない。'
            consultation(st,'⑤ 先物・回復相談用コピー',text,'ChatGPTへ貼り付け、XLK等の回復兆候を初心者向けに解説')
