"""Price acquisition with explicit validation and bounded fallback. Inject yf for offline tests."""
from datetime import timedelta
import pandas as pd
from engine import clean


def extract(raw, ticker, single=False):
    if raw is None or raw.empty:
        raise ValueError('配信元から価格データが返りませんでした')
    if isinstance(raw.columns, pd.MultiIndex):
        for level in range(raw.columns.nlevels):
            if ticker in raw.columns.get_level_values(level):
                x=raw.xs(ticker, axis=1, level=level)
                if isinstance(x.columns,pd.MultiIndex):
                    raise ValueError('未対応の価格列構造')
                return x
        raise ValueError(f'{ticker} の価格列なし')
    if not single:
        raise ValueError('複数銘柄取得なのに銘柄識別列なし')
    return raw


def validate(raw,ticker,start,end,expected,sessions,single=False):
    d=clean(extract(raw,ticker,single))
    d=d.loc[(d.index>=pd.Timestamp(start)) & (d.index<pd.Timestamp(end))]
    if d.empty: raise ValueError('指定期間の有効OHLCVなし')
    if d.index[-1]!=expected:
        raise ValueError(f'最新確定日不一致：期待 {expected.date()} / 取得 {d.index[-1].date()}')
    if len(d)<64: raise ValueError(f'有効日足不足：{len(d)}本（最低64本）')
    required=sessions[sessions<=expected][-64:]
    missing=required.difference(d.index)
    if len(required)<64 or len(missing):
        raise ValueError(f'直近64取引日の欠損：{len(missing)}日（'+', '.join(str(x.date()) for x in missing[-5:])+')')
    if (d.Close.pct_change().tail(63).abs()>.4).any():
        raise ValueError('直近64日内に40%超の価格急変（分割等を要確認）')
    return d


def individual(yf,ticker,start,end,expected,sessions,log):
    opts=dict(start=str(start),end=str(end),interval='1d',auto_adjust=True,timeout=15)
    attempts=[('個別history・修復あり',lambda: yf.Ticker(ticker).history(**opts,repair=True,raise_errors=True,actions=False)),
              ('個別history・修復なし',lambda: yf.Ticker(ticker).history(**opts,repair=False,raise_errors=True,actions=False)),
              ('単独download・修復なし',lambda: yf.download(ticker,**opts,repair=False,threads=False,progress=False,group_by='ticker',ignore_tz=True,multi_level_index=False))]
    for method,call in attempts:
        try:
            d=validate(call(),ticker,start,end,expected,sessions,True)
            log.append(dict(ticker=ticker,方法=method,結果='成功',詳細=f'{len(d)}本 / {d.index[-1].date()}'))
            return d
        except Exception as e:
            log.append(dict(ticker=ticker,方法=method,結果='失敗',詳細=f'{type(e).__name__}: {e}'))
            # Avoid hammering an explicit provider rate limit.
            if 'ratelimit' in type(e).__name__.lower() or 'too many requests' in str(e).lower() or '429' in str(e): break
    return None


def acquire(yf,benchmark,sectors,tickers,start,end,expected,sessions,stock_retries=8,progress=None):
    data={}; fail={}; log=[]
    def notify(msg):
        if progress: progress(msg)
    notify(f'市場ETF {benchmark} を個別取得中')
    m=individual(yf,benchmark,start,end,expected,sessions,log)
    if m is None:
        fail[benchmark]=log[-1]['詳細']; return data,fail,log
    data[benchmark]=m
    others=list(dict.fromkeys([*sectors,*tickers])); others=[t for t in others if t!=benchmark]
    opts=dict(start=str(start),end=str(end),interval='1d',auto_adjust=True,repair=True,progress=False,threads=2,group_by='ticker',ignore_tz=True,timeout=15)
    for i in range(0,len(others),15):
        group=others[i:i+15]; notify(f'業種・個別株を取得中 {i+1}〜{i+len(group)} / {len(others)}')
        try: raw=yf.download(group,**opts)
        except Exception as e:
            for t in group:
                fail[t]=f'{type(e).__name__}: {e}'; log.append(dict(ticker=t,方法='一括取得',結果='失敗',詳細=fail[t]))
            if 'ratelimit' in type(e).__name__.lower() or 'too many requests' in str(e).lower() or '429' in str(e):
                for t in others[i+len(group):]: fail[t]='配信元の取得制限のため未取得'
                return data,fail,log
            continue
        for t in group:
            try:
                d=validate(raw,t,start,end,expected,sessions,len(group)==1); data[t]=d
                log.append(dict(ticker=t,方法='一括取得',結果='成功',詳細=f'{len(d)}本 / {d.index[-1].date()}'))
            except Exception as e:
                fail[t]=f'{type(e).__name__}: {e}'; log.append(dict(ticker=t,方法='一括取得',結果='失敗',詳細=fail[t]))
    missing_sectors=[t for t in sectors if t in fail]
    missing_stocks=[t for t in others if t in fail and t not in sectors]
    for t in [*missing_sectors[:6],*missing_stocks[:stock_retries]]:
        notify(f'失敗した {t} を個別再取得中')
        d=individual(yf,t,start,end,expected,sessions,log)
        if d is not None: data[t]=d; fail.pop(t,None)
        else:
            fail[t]=log[-1]['詳細']
            if 'ratelimit' in fail[t].lower() or 'too many requests' in fail[t].lower() or '429' in fail[t]: break
    return data,fail,log
