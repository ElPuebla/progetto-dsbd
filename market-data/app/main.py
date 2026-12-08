from fastapi import Depends, FastAPI, HTTPException, Query, Response
from app.prices import fetch_history
from app.schemas import PriceOut, WatchlistIn, WatchlistOut, FollowOut
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session
from app.db import Base, engine, get_session
from app.models import Price, WatchlistItem   # importati: create_all crea le loro tabelle
from sqlalchemy import select
import yfinance as yf                 # opzione 1, in cima a main.py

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




@app.get("/price/{symbol}")
def current_price(symbol: str):
    """Prezzo attuale di un simbolo; a mercato chiuso è l'ultima chiusura."""
    try:
        price = yf.Ticker(symbol.upper()).fast_info["last_price"]
    except KeyError:                               # Yahoo non conosce il simbolo
        raise HTTPException(status_code=404, detail="no data for this symbol")
    except Exception as exc:                       # rete assente, Yahoo che limita le richieste, ecc.
        raise HTTPException(status_code=503, detail=f"price source not reachable: {exc}")
    if not price:
        raise HTTPException(status_code=404, detail="no data for this symbol")
    return {"symbol": symbol.upper(), "price_cents": round(price * 100)}




@app.post("/watchlist", response_model=FollowOut, status_code=201)
def follow_symbol(data: WatchlistIn, session: Session = Depends(get_session)):

    #il simbolo esiste? Lo storico serve anche per la risposta
    try:
        rows = fetch_history(data.symbol, "1mo")
    except Exception:
        raise HTTPException(status_code=503, detail="price source not reachable")
    if not rows:
        raise HTTPException(status_code=404, detail="unknown symbol")
     # 2. l'utente segue già questo simbolo? Basta che esista una riga per (email, symbol)
    already = session.scalar(
        select(WatchlistItem.email)
        .where(WatchlistItem.email == data.email, WatchlistItem.symbol == data.symbol)
    )
    if already is not None:
        raise HTTPException(status_code=409, detail="symbol already in watchlist")
    #salva ogni giornata; le righe già presenti vengono saltate (idempotente)
    for row in rows:
        session.execute(
            insert(WatchlistItem).values(
                email=data.email,
                symbol=data.symbol,
                day=row["day"],
                open_cents=row["open_cents"],
                high_cents=row["high_cents"],
                low_cents=row["low_cents"],
                close_cents=row["close_cents"],
                volume=row["volume"],
            ).prefix_with("IGNORE")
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

@app.get("/watchlist/{symbol}/last")
def read_last_close(symbol: str):
    rows = fetch_history(symbol, "5d")
    if not rows:
        raise HTTPException(status_code=404, detail="unknown symbol")
    last = rows[-1]
    return {"symbol": last["symbol"], "day": last["day"], "close_cents": last["close_cents"]}


@app.get("/watchlist/{symbol}/average")
def read_average(symbol: str, n: int = Query(..., ge=1)):
    rows = fetch_history(symbol, "3mo")
    if not rows:
        raise HTTPException(status_code=404, detail="unknown symbol")
    closes = [r["close_cents"] for r in rows[-n:]]
    return {"symbol": symbol.upper(), "n": n, "average_cents": round(sum(closes) / len(closes))}

#cancellazione watchlist
"""@app.delete("/watchlist/{email}", status_code=204)
def delete_user_watchlist(email: str, session: Session = Depends(get_session)):
    Cancella la watchlist di un utente. Idempotente: 204 anche se è già vuota.
    session.execute(delete(WatchlistItem).where(WatchlistItem.email == email.lower()))
    session.commit()
    return Response(status_code=204)"""

#cancellazione watchlist
@app.delete("/watchlist/{email}", status_code=204)
def delete_user_watchlist(email: str, session: Session = Depends(get_session)):
    """Cancella la watchlist di un utente. Idempotente: 204 anche se è già vuota."""
    items = session.scalars(
        select(WatchlistItem).where(WatchlistItem.email == email.lower())
    ).all()
    for item in items:
        session.delete(item)          # segna ogni riga per la cancellazione
    session.commit()                  # una sola transazione: DELETE di tutte le righe
    return Response(status_code=204)