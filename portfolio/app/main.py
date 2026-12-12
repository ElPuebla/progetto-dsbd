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


# Create missing database tables
Base.metadata.create_all(bind=engine)

@asynccontextmanager
async def lifespan(app):
    server = serve()                 # il server gRPC gira nei suoi thread
    yield
    server.stop(grace=2)


app = FastAPI(title="portfolio", lifespan=lifespan)

"""@app.post("/portfolio", response_model=PortfolioOut, status_code=201)
def create_portfolio(data: PortfolioIn, session: Session = Depends(get_session)):
    portfolio = Portfolio(email=data.email.lower())      # capital_cents prende il default di 10.000 USD
    session.add(portfolio)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="portfolio already exists")
    session.refresh(portfolio)
    return portfolio"""

def find_by_key(session: Session, email: str, key: str | None) -> Portfolio | None:
    if key is None:
        return None
    return session.scalars(
        select(Portfolio).where(Portfolio.email == email, Portfolio.request_key == key)
    ).first()

"""@app.post("/portfolio", response_model=PortfolioOut, status_code=201)
def create_portfolio(data: PortfolioIn, session: Session = Depends(get_session),
                     idempotency_key: str | None = Header(default=None)):  # 1. legge l'header
    done = find_by_key(session, data.email, idempotency_key)   # 2. una SELECT sulla chiave, prima di tutto
    if done is not None:                            # chiave nota: una richiesta ripetuta
        raise HTTPException(status_code=409, detail="portfolio already exists")                                # 3. il portafoglio del primo tentativo

    portfolio = Portfolio(email=data.email, request_key=idempotency_key)
    session.add(portfolio)
    try:
        session.commit()                            # 4. portafoglio e chiave in una transazione
    except IntegrityError:                          # la stessa chiave, salvata nel frattempo
        session.rollback()
        done = find_by_key(session, data.email, idempotency_key)
        if done is not None:
            return done
        raise HTTPException(status_code=409, detail="portfolio not created, retry")
    session.refresh(portfolio)                      # carica id, cash e stato assegnati dal database
    return portfolio"""


@app.post("/portfolio", response_model=PortfolioOut, status_code=201)
def create_portfolio(data: PortfolioIn, session: Session = Depends(get_session),
                     idempotency_key: str | None = Header(default=None)):
    done = find_by_key(session, data.email, idempotency_key)   # chiave già vista?
    if done is None:
        portfolio = Portfolio(email=data.email, request_key=idempotency_key)
        session.add(portfolio)
        try:
            session.commit()                        # portafoglio e chiave in una transazione
            session.refresh(portfolio)
            return portfolio                        # 201: creato adesso
        except IntegrityError:                      # stessa chiave salvata in parallelo
            session.rollback()
            done = find_by_key(session, data.email, idempotency_key)
            if done is None:
                raise HTTPException(status_code=409, detail="portfolio not created, retry")
    # richiesta ripetuta: 409 + il portafoglio creato dal primo tentativo
    raise HTTPException(status_code=409, detail={
        "msg": "portfolio already exists",
        "portfolio": {"id": done.id, "email": done.email,
                      "capital_cents": done.capital_cents, "request_key": done.request_key},
    })




@app.get("/portfolio/{email}", response_model=list[PortfolioOut])
def read_portfolio_user(email: str, session: Session = Depends(get_session)):
    """Tutti i portafogli di un utente. 404 se non ne ha."""
    portfolios = session.scalars(
        select(Portfolio).where(Portfolio.email == email.lower()).order_by(Portfolio.id)
    ).all()
    if not portfolios:
        raise HTTPException(status_code=404, detail="portfolio not found")
    return portfolios

@app.get("/portfolio/{email}/{request_key}", response_model=PortfolioOut)
def read_portfolio(email: str, request_key: str, session: Session = Depends(get_session)):
    """Il portafoglio di un utente creato con quella Idempotency-Key. 404 se non esiste."""
    portfolio = session.scalars(
        select(Portfolio).where(
            Portfolio.email == email.lower(),
            Portfolio.request_key == request_key,
        )
    ).one_or_none()
    if portfolio is None:
        raise HTTPException(status_code=404, detail="portfolio not found")
    return portfolio

"""#cancellazione utente e portafoglio
@app.delete("/portfolio/{email}", status_code=204)
def delete_user_portfolios(email: str, session: Session = Depends(get_session)):
   Cancella tutti i portafogli di un utente e le loro azioni. Idempotente: 204 anche se non ne ha.
    email = email.lower()
    ids = select(Portfolio.id).where(Portfolio.email == email)
    session.execute(delete(Azioni).where(Azioni.portfolio_id.in_(ids)))   # prima le azioni: foreign key
    session.execute(delete(Portfolio).where(Portfolio.email == email))
    session.commit()                                                       # tutto in una transazione
    return Response(status_code=204)"""

#cancellazione utente e portafoglio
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
        session.delete(portfolio)             # poi i portafogli
    session.commit()                          # tutto in una transazione
    return Response(status_code=204)

#le azioni di un portafoglio
@app.get("/portfolios/{pid}/azioni", response_model=list[AzioniOut])
def read_azioni(pid: int, owner_email: str, session: Session = Depends(get_session)):
    p = session.get(Portfolio, pid)
    if p is None or p.email.lower() != owner_email.lower():
        raise HTTPException(status_code=404, detail="portfolio not found")
    return session.scalars(
        select(Azioni).where(Azioni.portfolio_id == pid, Azioni.amount > 0)
        .order_by(Azioni.symbol)
    ).all()


#valore totale del portafoglio: cash + quanto si otterrebbe vendendo tutto ora
@app.get("/portfolios/{pid}/value")
def read_value(pid: int, owner_email: str, session: Session = Depends(get_session)):
    p = session.get(Portfolio, pid)
    if p is None or p.email.lower() != owner_email.lower():
        raise HTTPException(status_code=404, detail="portfolio not found")
    cash = p.capital_cents
    rows = [(a.symbol, a.amount, a.avg_cost_cents) for a in session.scalars(
        select(Azioni).where(Azioni.portfolio_id == pid).order_by(Azioni.symbol))]
    session.close()                              # nessuna connessione al DB durante le chiamate HTTP

    positions, stocks_value, missing = [], 0, []
    for symbol, amount, avg_cost in rows:
        try:
            price = market_data.get_price(symbol)
        except market_data.UnknownSymbol:        # nessun prezzo oggi: lo segnalo, non blocco tutto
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
            "missing_prices": missing}           # simboli esclusi dal totale


