"""Selection only: a single listed market or sector ETF, no constituents."""

SINGLE_ETF_MODE = '市場指数・業種ETFを単独指定'


def etf_options(refs, sectors):
    return {**refs, **sectors}


def etf_selection(ticker, refs, sectors):
    """Use the same member identity as the existing all-ETF analysis."""
    options = etf_options(refs, sectors)
    if ticker not in options:
        raise ValueError('対象ETFを選択してください')
    return dict(ticker=ticker, name=options[ticker], sector=ticker,
                source_date='ETF指定', weight=None), ([ticker] if ticker in sectors else [])
