"""Independent BOX monitor: observation ordering, not a buy signal."""
import pandas as pd


def box_monitor(table):
    t=table.copy()
    # Keep engine status as the authority. Incomplete comparison and invalid
    # shape are not promoted to the near-support group.
    order={'反発候補':0,'下限接近・反発待ち':1,'中央・監視':2,
           '上限接近・利益余地小':3,'上限突破候補（別戦略）':4,
           '形状確認待ち・未成立':5,'週足下降警戒':6,'下限割れ警戒':7}
    t['_group']=t.status.map(order).fillna(8)
    t.loc[~t.eligible & (t._group<2),'_group']=5
    t['lower_distance_pct']=(t.close/t.lower-1)*100
    t=t.sort_values(['_group','eligible','lower_distance_pct'],ascending=[True,False,True],kind='stable')
    cols={'ticker':'銘柄','name':'名称','sector':'ETF','date':'分析日','analysis_class':'分析区分','status':'反発状態','signal':'研究条件成立','valid':'ボックス成立','window':'期間','kind':'ボックス型','close':'終値','lower':'下限','upper':'上限','position':'位置%','lower_distance_pct':'下限距離%','cmf':'CMF20','cmf5':'CMF5日差','obv20':'OBV20正規化%','obv5':'OBV5日差','rvol':'RVOL20','rr':'利益損失比','target':'目標参考','stop':'損失限定参考','warning':'不足・警戒理由'}
    return t[list(cols)].rename(columns=cols).reset_index(drop=True)
