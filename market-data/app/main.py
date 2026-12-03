from fastapi import FastAPI, HTTPException, Query

from app.prices import fetch_history
from app.schemas import PriceOut

app = FastAPI(title="market-data")


@app.get("/fetch/{symbol}", response_model=list[PriceOut])
def fetch_from_yahoo(symbol: str, period: str = Query("1mo", pattern="^(5d|1mo|3mo|6mo|1y)$")):
    """Prova: scarica da Yahoo l'OHLCV giornaliero e lo restituisce, senza salvarlo."""
    try:
        rows = fetch_history(symbol, period)
    except Exception as exc:                       # rete assente, Yahoo che limita le richieste, ecc.
        raise HTTPException(status_code=503, detail=f"price source not reachable: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="no data for this symbol")
    return rows