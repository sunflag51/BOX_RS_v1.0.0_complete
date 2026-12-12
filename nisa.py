"""NISA contribution planning, separate from market timing. No external data or orders."""
import pandas as pd
ANNUAL_T=1_200_000; ANNUAL_G=2_400_000; TOTAL=18_000_000; G_TOTAL=12_000_000

def plan_summary(table,prior_t=0,prior_g=0):
    t=pd.to_numeric(table['つみたて実績'],errors='raise'); g=pd.to_numeric(table['成長実績'],errors='raise')
    pt=pd.to_numeric(table['つみたて予定'],errors='raise'); pg=pd.to_numeric(table['成長予定'],errors='raise')
    if any(x.isna().any() or (x<0).any() for x in [t,g,pt,pg]) or min(prior_t,prior_g)<0: raise ValueError('金額は0以上で入力してください')
    if (t+pt>ANNUAL_T).any() or (g+pg>ANNUAL_G).any(): raise ValueError('年ごとの各投資枠を超過しています')
    actual=prior_t+prior_g+t.sum()+g.sum(); growth=prior_g+g.sum(); planned=pt.sum()+pg.sum()
    if actual+planned>TOTAL or growth+pg.sum()>G_TOTAL: raise ValueError('生涯投資枠または成長投資枠の上限を超過しています')
    return {'実績':int(actual),'予定':int(planned),'残枠':int(TOTAL-actual),'予定後残枠':int(TOTAL-actual-planned),'成長残枠':int(G_TOTAL-growth)}

def position(cost,value):
    return (value-cost,100*(value/cost-1)) if cost>0 else (None,None)

def comparison(amount,prices):
    if amount<0 or len(prices)!=3 or any(p<=0 for p in prices): raise ValueError('金額・基準価額を確認してください')
    # NAV is JPY per 10,000 units. Fractional units for educational comparison.
    rows=[]
    for name,weights in [('初回一括',[1,0,0]),('3回均等',[1/3]*3),('最終回一括',[0,0,1])]:
        units=sum(amount*w/p*10000 for w,p in zip(weights,prices)); value=units*prices[-1]/10000
        rows.append({'方法':name,'取得口数（概算）':units,'最終評価額（円）':value,'損益（円）':value-amount})
    return pd.DataFrame(rows)
