from fastapi import Depends, FastAPI, HTTPException, Response, Header
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.db import Base, engine, get_session
from app.models import User
from app.schemas import UserIn, UserOut, FollowIn, WatchlistItemOut, OrderRequest
from app import market_data, portfolio, orders
from fastapi.responses import JSONResponse

Base.metadata.create_all(bind=engine)

app = FastAPI(title="users")

@app.post("/users", response_model=UserOut, status_code=201)
def create_user(data: UserIn, session: Session = Depends(get_session)):
    
    user = User(email=data.email.lower(), nome_utente=data.nome_utente)
    session.add(user)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(status_code=409, detail="email already registered")
    session.refresh(user)
    session.commit()
    return user



@app.get("/users/{id}", response_model=UserOut)
def get_user(id: int,session: Session = Depends(get_session)):

    user = session.get(User, id)
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    return user


@app.post("/users/{email}/watchlist", status_code=201)
def follow_symbol(email: str, data: FollowIn, session: Session = Depends(get_session)):

    user = session.scalars(select(User).where(User.email == email)).first()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()

    try:
        return market_data.follow(email, data.symbol)
    except market_data.UnknownSymbol:
        raise HTTPException(status_code=404, detail="unknown symbol")
    except market_data.MarketDataUnreachable:
        raise HTTPException(status_code=503, detail="market-data is not reachable")
    except market_data.AlreadyFollowing:
        raise HTTPException(status_code=409, detail="symbol already in watchlist")
        
        
@app.get("/users/{email}/watchlist", response_model=list[WatchlistItemOut])
def read_watchlist(email: str, session: Session = Depends(get_session)):

    user = session.scalars(select(User).where(User.email == email)).first()
    if user is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()                             

    try:
        return market_data.get_watchlist(email)
    except market_data.MarketDataUnreachable:
        raise HTTPException(status_code=503, detail="market-data is not reachable")


@app.post("/users/{email}/portfolio", status_code=201)
def open_user_portfolio(email: str, session: Session = Depends(get_session),
                        idempotency_key: str = Header(min_length=1, max_length=64)):   
    
    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()                                 

    try:
        status, body = portfolio.open_portfolio(email, idempotency_key)
    except portfolio.PortfolioUnreachable:
        raise HTTPException(status_code=503, detail="portfolio service unavailable")
    return JSONResponse(status_code=status, content=body)


@app.get("/users/{email}/portfolio")
def read_user_portfolio(email: str, session: Session = Depends(get_session)):

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    try:
        return portfolio.get_portfolio_user(email)
    except portfolio.PortfolioNotFound:
        raise HTTPException(status_code=404, detail="portfolio not found")
    except portfolio.PortfolioUnreachable:
        raise HTTPException(status_code=503, detail="portfolio service unavailable")

@app.get("/users/{email}/portfolio/{request_key}")
def read_user_portfolio(email: str, request_key: str, session: Session = Depends(get_session)):

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()                              

    try:
        return portfolio.get_portfolio(email, request_key)
    except portfolio.PortfolioNotFound:
        raise HTTPException(status_code=404, detail="portfolio not found")
    except portfolio.PortfolioUnreachable:
        raise HTTPException(status_code=503, detail="portfolio service unavailable")


@app.delete("/users/{email}", status_code=204)
def delete_user(email: str, session: Session = Depends(get_session)):

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()

    try:
        portfolio.delete_portfolios(email)
    except portfolio.PortfolioUnreachable:
        raise HTTPException(status_code=503, detail="portfolio unavailable, user not deleted")
    try:
        market_data.delete_watchlist(email)
    except market_data.MarketDataUnreachable:
        raise HTTPException(status_code=503, detail="market-data unavailable, user not deleted")

    user = session.scalar(select(User).where(User.email == email))
    if user is not None:
        session.delete(user)
        session.commit()
    return Response(status_code=204)


@app.post("/users/{email}/orders", status_code=202)
def place_user_order(email: str, data: OrderRequest, session: Session = Depends(get_session),
                    idempotency_key: str = Header(min_length=1, max_length=64)):   

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()

    try:
        status, body = orders.place_order(email, data.portfolio_nome, data.symbol,
                                          data.side, data.quantity, idempotency_key)
    except orders.OrderRefused as e: 
        raise HTTPException(status_code=e.status, detail=e.detail)
    except orders.OrdersUnreachable:
        raise HTTPException(status_code=503, detail="orders unavailable, retry with the same Idempotency-Key")
    return JSONResponse(status_code=status, content=body)


@app.get("/users/{email}/orders")
def read_user_orders(email: str, session: Session = Depends(get_session)):

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()

    try:
        return orders.get_orders(email)
    except orders.OrdersUnreachable:
        raise HTTPException(status_code=503, detail="orders service unavailable")

@app.get("/users/{email}/orders/{order_id}")
def read_user_order(email: str, order_id: str, session: Session = Depends(get_session)):

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()

    try:
        return orders.get_order(email, order_id)
    except orders.OrderNotFound:
        raise HTTPException(status_code=404, detail="order not found")
    except orders.OrdersUnreachable:
        raise HTTPException(status_code=503, detail="orders service unavailable")

@app.get("/users/{email}/portfolio/{pid}/azioni")
def read_user_azioni(email: str, pid: int, session: Session = Depends(get_session)):

    email = email.lower()
    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()
    try:
        return portfolio.get_azioni(pid,email)
    except portfolio.PortfolioNotFound:
        raise HTTPException(status_code=404, detail="portfolio not found")
    except portfolio.PortfolioUnreachable:
        raise HTTPException(status_code=503, detail="portfolio service unavailable")

@app.get("/users/{email}/portfolio/{pid}/value")
def read_user_value(email: str, pid: int, session: Session = Depends(get_session)):
    email = email.lower()

    if session.scalar(select(User).where(User.email == email)) is None:
        raise HTTPException(status_code=404, detail="user not found")
    session.close()                                 
    try:
        return portfolio.get_value(pid, email)
    except portfolio.PortfolioNotFound:
        raise HTTPException(status_code=404, detail="portfolio not found")
    except portfolio.MarketDataDown:
        raise HTTPException(status_code=503, detail="prices not available, retry later")
    except portfolio.PortfolioUnreachable:
        raise HTTPException(status_code=503, detail="portfolio service unavailable")
