from fastapi import Depends, FastAPI, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db import Base, engine, get_session
from app.models import Portfolio, Azioni
from app.schemas import PortfolioIn, PortfolioOut, AzioniIn

# Create missing database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="portfolio")

@app.post("/portfolio", response_model=PortfolioOut, status_code=201)
def create_portfolio(data: PortfolioIn, session: Session = Depends(get_session)):
    portfolio = Portfolio(email=data.email.lower())      # capital_cents prende il default di 10.000 USD
    session.add(portfolio)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="portfolio already exists")
    session.refresh(portfolio)
    return portfolio

@app.get("/portfolio/{email}", response_model=list[PortfolioOut])
def read_portfolio(email: str, session: Session = Depends(get_session)):
    """Tutti i portafogli di un utente. 404 se non ne ha."""
    portfolios = session.scalars(
        select(Portfolio).where(Portfolio.email == email.lower()).order_by(Portfolio.id)
    ).all()
    if not portfolios:
        raise HTTPException(status_code=404, detail="portfolio not found")
    return portfolios