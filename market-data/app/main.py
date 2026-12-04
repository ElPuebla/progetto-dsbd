from fastapi import Depends, FastAPI, HTTPException, Query, Response
from app.prices import fetch_history
from app.schemas import PriceOut, WatchlistIn, WatchlistOut, FollowOut
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session
from app.db import Base, engine, get_session
from app.models import Price, WatchlistItem   # importati: create_all crea le loro tabelle
from sqlalchemy import select

Base.metadata.create_all(bind=engine)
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


@app.post("/watchlist", response_model=FollowOut, status_code=201)
def follow_symbol(data: WatchlistIn, session: Session = Depends(get_session)):
    # 1. il simbolo esiste? Lo storico serve anche per la risposta
    try:
        rows = fetch_history(data.symbol, "1mo")
    except Exception:
        raise HTTPException(status_code=503, detail="price source not reachable")
    if not rows:
        raise HTTPException(status_code=404, detail="unknown symbol")

    # 2. aggiunge il simbolo alla watchlist; se lo segue già, non succede nulla (idempotente)
    session.execute(
        insert(WatchlistItem).values(email=data.email, symbol=data.symbol).prefix_with("IGNORE")
    )
    session.commit()
    return {"email": data.email, "symbol": data.symbol, "history": rows}
#dobbiamo sistemare il fatto che prende piu volte la stessa email

@app.get("/watchlist/{email}", response_model=list[WatchlistOut])
def read_watchlist(email: str, session: Session = Depends(get_session)):
    """I simboli seguiti da un utente, in ordine alfabetico. Lista vuota se non ne segue nessuno."""
    items = session.scalars(
        select(WatchlistItem).where(WatchlistItem.email == email).order_by(WatchlistItem.symbol)
    ).all()
    return items