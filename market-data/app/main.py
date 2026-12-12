from fastapi import Depends, FastAPI, HTTPException, Query, Response
from app.schemas import PriceOut, WatchlistIn, WatchlistOut, FollowOut
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.orm import Session
from app.db import Base, engine, get_session
from app.models import Price, WatchlistItem   
from sqlalchemy import select
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from contextlib import asynccontextmanager
from datetime import datetime
from zoneinfo import ZoneInfo
import pandas_market_calendars as mcal
import yfinance as yf              
import logging


def fetch_history(symbol: str, period: str = "1mo") -> list[dict]:
    hist = yf.Ticker(symbol).history(period=period, interval="1d")
    rows = []
    for day, r in hist.iterrows():
        rows.append({
            "symbol": symbol.upper(),
            "day": day.date(),                   
            "open_cents": round(r["Open"] * 100),
            "high_cents": round(r["High"] * 100),
            "low_cents": round(r["Low"] * 100),
            "close_cents": round(r["Close"] * 100),
            "volume": int(r["Volume"]),
        })
    return rows          

NEW_YORK = ZoneInfo("America/New_York")
log = logging.getLogger(__name__)
nyse = mcal.get_calendar("NYSE")


Base.metadata.create_all(bind=engine)

def collect_prices(email: str | None = None):
    now = datetime.now(NEW_YORK)
    today = now.date()
    schedule = nyse.schedule(start_date=today, end_date=today)
    if schedule.empty or now < schedule.iloc[0]["market_open"]:
        return                         

    sessions = get_session()
    session = next(sessions)
    try:
        query = select(WatchlistItem.email, WatchlistItem.symbol).distinct()
        if email is not None:
            query = query.where(WatchlistItem.email == email)
        pairs = session.execute(query).all()

        for symbol in {p.symbol for p in pairs}:
            try:
                price = current_price(symbol)["price_cents"]
                stmt = insert(WatchlistItem).values([
                    {"email": p.email, "symbol": symbol, "day": today,
                     "open_cents": price, "high_cents": price,
                     "low_cents": price, "close_cents": price, "volume": 0}
                    for p in pairs if p.symbol == symbol
                ])
                session.execute(
                    stmt.on_duplicate_key_update(close_cents=stmt.inserted.close_cents)
                )
                session.commit()
            except Exception:
                session.rollback()
                log.exception("aggiornamento fallito per %s", symbol)
    finally:
        sessions.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        collect_prices,
        CronTrigger(day_of_week="mon-fri", hour=16, minute=0, timezone=NEW_YORK),
        coalesce=True,
        misfire_grace_time=3600,
    )
    scheduler.start()
    yield
    scheduler.shutdown()

app = FastAPI(title="market-data", lifespan=lifespan)

@app.get("/fetch/{symbol}", response_model=list[PriceOut])
def fetch_from_yahoo(symbol: str, period: str = Query("1mo", pattern="^(5d|1mo|3mo|6mo|1y)$")):
    try:
        rows = fetch_history(symbol, period)
    except Exception as exc:                       
        raise HTTPException(status_code=503, detail=f"price source not reachable: {exc}")
    if not rows:
        raise HTTPException(status_code=404, detail="no data for this symbol")
    return rows


@app.get("/price/{symbol}")
def current_price(symbol: str):
    try:
        price = yf.Ticker(symbol.upper()).fast_info["last_price"]
    except KeyError:                               
        raise HTTPException(status_code=404, detail="no data for this symbol")
    except Exception as exc:                       
        raise HTTPException(status_code=503, detail=f"price source not reachable: {exc}")
    if not price:
        raise HTTPException(status_code=404, detail="no data for this symbol")
    return {"symbol": symbol.upper(), "price_cents": round(price * 100)}


@app.post("/watchlist", response_model=FollowOut, status_code=201)
def follow_symbol(data: WatchlistIn, session: Session = Depends(get_session)):

    try:
        rows = fetch_history(data.symbol, "1mo")
    except Exception:
        raise HTTPException(status_code=503, detail="price source not reachable")
    if not rows:
        raise HTTPException(status_code=404, detail="unknown symbol")

    already = session.scalar(
        select(WatchlistItem.email)
        .where(WatchlistItem.email == data.email, WatchlistItem.symbol == data.symbol)
    )
    if already is not None:
        raise HTTPException(status_code=409, detail="symbol already in watchlist")
    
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


@app.get("/watchlist/{email}", response_model=list[WatchlistOut])
def read_watchlist(email: str, session: Session = Depends(get_session)):
    collect_prices()#aggiorna i prezzi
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

@app.delete("/watchlist/{email}", status_code=204)
def delete_user_watchlist(email: str, session: Session = Depends(get_session)):
    items = session.scalars(
        select(WatchlistItem).where(WatchlistItem.email == email.lower())
    ).all()
    for item in items:
        session.delete(item)          
    session.commit()                  
    return Response(status_code=204)


