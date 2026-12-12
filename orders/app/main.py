import uuid

import grpc
from fastapi import Depends, FastAPI, HTTPException, Header
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import Base, engine, get_session
from app.models import Order
from app.schemas import OrderIn, OrderOut
from app import market_data, portfolio_client
from sqlalchemy.exc import IntegrityError


# Create missing database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="orders")

def quote(symbol, quantity):
    """Prezzo attuale e totale dell'ordine. Restituisce (price_cents, total_cents)."""
    price = market_data.get_price(symbol)      # UnknownSymbol / MarketDataUnreachable
    return price, quantity * price



"""@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, session: Session = Depends(get_session)):
    symbol = data.symbol.strip().upper()

    # 1. prima market-data: il simbolo esiste e ha un prezzo?
    try:
        price, total = quote(symbol, data.quantity)
    except market_data.UnknownSymbol:
        raise HTTPException(status_code=404, detail="unknown symbol")
    except market_data.MarketDataUnreachable:
        raise HTTPException(status_code=503, detail="market-data not reachable, retry")

    # 2. solo ora l'ordine entra nel database, PENDING, prima della gRPC
    order = Order(id=str(uuid.uuid4()), email=data.email.lower(),
                  portfolio_nome=data.portfolio_nome, symbol=symbol,   # nel DB resta stringa
                  side=data.side, quantity=data.quantity,
                  price_cents=price, total_cents=total)
    session.add(order)
    session.commit()

    # 3. gRPC verso portfolio, sempre con lo stesso id
    try:
        reply = portfolio_client.apply_order(order.id, order.email, order.portfolio_nome,   # int
                                             symbol, order.side, order.quantity, price)
    except grpc.RpcError:
        raise HTTPException(status_code=503,
                            detail=f"portfolio not reachable, order {order.id} pending")

    # 4. salva l'esito
    order.status = "EXECUTED" if reply.applied else "REJECTED"
    order.reason = reply.reason
    session.commit()
    return order"""


def send_to_portfolio(order: Order, session: Session) -> Order:
    """gRPC verso portfolio con l'id dell'ordine; salva l'esito. Ripetibile: portfolio è idempotente sull'id."""
    try:
        reply = portfolio_client.apply_order(order.id, order.email, order.portfolio_nome,
                                             order.symbol, order.side, order.quantity, order.price_cents)
    except grpc.RpcError:
        raise HTTPException(status_code=503, detail=f"portfolio not reachable, order {order.id} pending")
    order.status = "EXECUTED" if reply.applied else "REJECTED"
    order.reason = reply.reason
    session.commit()
    return order

def find_by_key(session: Session, email: str, key: str | None) -> Order | None:
    if key is None:
        return None
    return session.scalars(select(Order).where(Order.email == email, Order.request_key == key)).first()

@app.post("/orders", response_model=OrderOut, status_code=201)
def create_order(data: OrderIn, session: Session = Depends(get_session),
                 idempotency_key: str | None = Header(default=None)):
    email, symbol = data.email.lower(), data.symbol.strip().upper()

    # 0. chiave già vista? stesso ordine, ritentato dal client
    done = find_by_key(session, email, idempotency_key)
    if done is None:
        # 1. market-data: il simbolo esiste e ha un prezzo?
        try:
            price, total = quote(symbol, data.quantity)
        except market_data.UnknownSymbol:
            raise HTTPException(status_code=404, detail="unknown symbol")
        except market_data.MarketDataUnreachable:
            raise HTTPException(status_code=503, detail="market-data not reachable, retry")

        # 2. l'ordine entra nel database, PENDING, con la chiave
        order = Order(id=str(uuid.uuid4()), email=email, portfolio_nome=data.portfolio_nome,
                      symbol=symbol, side=data.side, quantity=data.quantity,
                      price_cents=price, total_cents=total, request_key=idempotency_key)
        session.add(order)
        try:
            session.commit()
        except IntegrityError:                      # stessa chiave arrivata in parallelo
            session.rollback()
            done = find_by_key(session, email, idempotency_key)
        else:
            return send_to_portfolio(order, session)   # 3-4. gRPC ed esito: 201

    # richiesta ripetuta: se era rimasta in sospeso si completa, sempre con lo stesso id
    if done.status == "PENDING":
        send_to_portfolio(done, session)
    raise HTTPException(status_code=409, detail={
        "msg": "order already exists",
        "order": OrderOut.model_validate(done).model_dump(),
    })

    
@app.get("/orders/{id}", response_model=OrderOut)
def get_order(id: str, session: Session = Depends(get_session)):
    order = session.get(Order,id)
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")
    return order


@app.get("/orders", response_model=list[OrderOut])
def list_orders(email: str, session: Session = Depends(get_session)):
    return session.scalars(select(Order).where(Order.email == email.lower())).all()

