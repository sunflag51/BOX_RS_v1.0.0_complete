"""Read-only diagnostics. External CSV must contain Date,Close for the same ETF."""
import pandas as pd
import numpy as np
from price_data import individual

def compare_prices(primary, external):
    a=primary.copy(); a.index=pd.to_datetime(a.index).tz_localize(None).normalize()
    b=external.copy(); b['Date']=pd.to_datetime(b['Date']).dt.normalize(); b['Close']=pd.to_numeric(b['Close'],errors='raise')
    if b.Date.duplicated().any() or not np.isfinite(b.Close).all() or (b.Close<=0).any(): raise ValueError('外部CSVの重複・無効価格')
    c='Adj Close' if 'Adj Close' in a else 'Close'
    out=pd.concat([a[c].rename('配信元価格'),b.set_index('Date').Close.rename('外部価格')],axis=1).sort_index()
    out['価格比']=out['配信元価格']/out['外部価格']; out['配信元変化率%']=out['配信元価格'].pct_change(fill_method=None)*100; out['外部変化率%']=out['外部価格'].pct_change(fill_method=None)*100
    out['変化率差pt']=out['配信元変化率%']-out['外部変化率%']
    out['約100倍・1/100の疑い']=out['配信元変化率%'].map(lambda x: bool(pd.notna(x) and (x>=7900 or -99.2<=x<=-98.75)))
    return out.loc[a.index].sort_index()

def reference(yf,start,end,expected,sessions):
    log=[]; d=individual(yf,'1330.T',start,end,expected,sessions,log)
    return d,log
