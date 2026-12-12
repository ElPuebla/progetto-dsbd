from fastapi import Depends, FastAPI, HTTPException, Response, Header
from sqlalchemy import select,delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db import Base, engine, get_session
from app.models import Portfolio, Azioni
from app.schemas import PortfolioIn, PortfolioOut, AzioniIn, AzioniOut
from contextlib import asynccontextmanager
from app.grpc_server import serve
from app import market_data

Base.metadata.create_all(bind=engine)

@asynccontextmanager
async def lifespan(app):
    server = serve()
    yield
    server.stop(grace=2)


app = FastAPI(title="portfolio", lifespan=lifespan)

def find_by_key(session: Session, email: str, key: str | None) -> Portfolio | None:
    if key is None:
        return None
    return session.scalars(
        select(Portfolio).where(Portfolio.email == email, Portfolio.request_key == key)
    ).first()


@app.post("/portfolio", response_model=PortfolioOut, status_code=201)
def create_portfolio(data: PortfolioIn, session: Session = Depends(get_session),
                     idempotency_key: str | None = Header(default=None)):
    done = find_by_key(session, data.email, idempotency_key)   # chiave già vista?
    if done is None:
        portfolio = Portfolio(email=data.email, request_key=idempotency_key)
        session.add(portfolio)
        try:
            session.commit()                        
            session.refresh(portfolio)
            return portfolio                        
        except IntegrityError:                      
            session.rollback()
            done = find_by_key(session, data.email, idempotency_key)
            if done is None:
                raise HTTPException(status_code=409, detail="portfolio not created, retry")
    raise HTTPException(status_code=409, detail={
        "msg": "portfolio already exists",
        "portfolio": {"id": done.id, "email": done.email,
                      "capital_cents": done.capital_cents, "request_key": done.request_key},
    })


@app.get("/portfolio/{email}", response_model=list[PortfolioOut])
def read_portfolio_user(email: str, session: Session = Depends(get_session)):
    portfolios = session.scalars(
        select(Portfolio).where(Portfolio.email == email.lower()).order_by(Portfolio.id)
    ).all()
    if not portfolios:
        raise HTTPException(status_code=404, detail="portfolio not found")
    return portfolios

@app.get("/portfolio/{email}/{request_key}", response_model=PortfolioOut)
def read_portfolio(email: str, request_key: str, session: Session = Depends(get_session)):
    portfolio = session.scalars(
        select(Portfolio).where(
            Portfolio.email == email.lower(),
            Portfolio.request_key == request_key,
        )
    ).one_or_none()
    if portfolio is None:
        raise HTTPException(status_code=404, detail="portfolio not found")
    return portfolio


@app.delete("/portfolio/{email}", status_code=204)
def delete_user_portfolios(email: str, session: Session = Depends(get_session)):
    """Cancella tutti i portafogli di un utente e le loro azioni. Idempotente: 204 anche se non ne ha."""
    email = email.lower()
    portfolios = session.scalars(
        select(Portfolio).where(Portfolio.email == email)
    ).all()

    for portfolio in portfolios:
        azioni = session.scalars(
            select(Azioni).where(Azioni.portfolio_id == portfolio.id)
        ).all()

    for portfolio in portfolios:
        session.delete(portfolio)             
    session.commit()                          
    return Response(status_code=204)


@app.get("/portfolios/{pid}/azioni", response_model=list[AzioniOut])
def read_azioni(pid: int, owner_email: str, session: Session = Depends(get_session)):
    p = session.get(Portfolio, pid)
    if p is None or p.email.lower() != owner_email.lower():
        raise HTTPException(status_code=404, detail="portfolio not found")
    return session.scalars(
        select(Azioni).where(Azioni.portfolio_id == pid, Azioni.amount > 0)
        .order_by(Azioni.symbol)
    ).all()


@app.get("/portfolios/{pid}/value")
def read_value(pid: int, owner_email: str, session: Session = Depends(get_session)):
    p = session.get(Portfolio, pid)
    if p is None or p.email.lower() != owner_email.lower():
        raise HTTPException(status_code=404, detail="portfolio not found")
    cash = p.capital_cents
    rows = [(a.symbol, a.amount, a.avg_cost_cents) for a in session.scalars(
        select(Azioni).where(Azioni.portfolio_id == pid).order_by(Azioni.symbol))]
    session.close()                              

    positions, stocks_value, missing = [], 0, []
    for symbol, amount, avg_cost in rows:
        try:
            price = market_data.get_price(symbol)
        except market_data.UnknownSymbol:        
            missing.append(symbol)
            continue
        except market_data.MarketDataUnreachable:
            raise HTTPException(status_code=503, detail="market-data not reachable")
        value = amount * price
        stocks_value += value
        positions.append({"symbol": symbol, "amount": amount, "price_cents": price,
                          "value_cents": value, "gain_cents": value - amount * avg_cost})

    return {"portfolio_id": pid, "cash_cents": cash,
            "stocks_value_cents": stocks_value,
            "total_cents": cash + stocks_value,
            "positions": positions,
            "missing_prices": missing}           


