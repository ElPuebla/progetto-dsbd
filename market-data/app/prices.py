import yfinance as yf


def fetch_history(symbol: str, period: str = "1mo") -> list[dict]:
    """Scarica l'OHLCV giornaliero di un simbolo. Prezzi in centesimi interi."""
    hist = yf.Ticker(symbol).history(period=period, interval="1d")
    rows = []
    for day, r in hist.iterrows():
        rows.append({
            "symbol": symbol.upper(),
            "day": day.date(),                    # "day", non "date": come in PriceOut
            "open_cents": round(r["Open"] * 100),
            "high_cents": round(r["High"] * 100),
            "low_cents": round(r["Low"] * 100),
            "close_cents": round(r["Close"] * 100),
            "volume": int(r["Volume"]),
        })
    return rows          # lista vuota: simbolo inesistente o nessun dato