from io import BytesIO
from urllib.parse import urljoin
import re
import requests
import pandas as pd
from bs4 import BeautifulSoup
JP_NAMES=['食品','エネルギー資源','建設・資材','素材・化学','医薬品','自動車・輸送機','鉄鋼・非鉄','機械','電機・精密','情報通信・サービスその他','電力・ガス','運輸・物流','商社・卸売','小売','銀行','金融（除く銀行）','不動産']
JP={f'{1617+i}.T':n for i,n in enumerate(JP_NAMES)}
US=dict(XLB='素材',XLC='通信サービス',XLE='エネルギー',XLF='金融',XLI='資本財',XLK='情報技術',XLP='生活必需品',XLRE='不動産',XLU='公益',XLV='ヘルスケア',XLY='一般消費財')
JPX='https://www.jpx.co.jp/markets/statistics-equities/misc/01.html'
JPX_FALLBACK='https://www.jpx.co.jp/markets/statistics-equities/misc/tvdivq0000001vg2-att/data_j.xls'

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

