# portfolio/app/grpc_server.py
"""from concurrent import futures

import grpc

from app import portfolio_pb2, portfolio_pb2_grpc
from sqlalchemy import select, update
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.exc import IntegrityError
from app.db import SessionLocal
from app.models import Portfolio, Azioni, AppliedOrder

def _reply(o):
    return portfolio_pb2.ApplyOrderReply(applied=o.applied, reason=o.reason, cash_cents=o.cash_cents)

class PortfolioService(portfolio_pb2_grpc.PortfolioServicer):
    def ApplyOrder(self, request, context):
        if request.side not in ("BUY", "SELL") or request.quantity <= 0 or request.price_cents <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid order")
        with SessionLocal() as session:
            done = session.get(AppliedOrder, request.order_id)
            if done is not None:          # ordine già visto: stesso esito
                return _reply(done)
            try:
                applied, reason = self._apply(session, request)
                cash = session.scalar(select(Portfolio.capital_cents)
                                      .where(Portfolio.id == request.portfolio_id)) or 0
                record = AppliedOrder(order_id=request.order_id, portfolio_id=request.portfolio_id,
                                      applied=applied, reason=reason, cash_cents=cash)
                session.add(record)
                session.commit()          # modifiche e order_id in una sola transazione
            except IntegrityError:        # stesso order_id applicato in parallelo
                session.rollback()
                record = session.get(AppliedOrder, request.order_id)
            return _reply(record)

    def _apply(self, session, r):
        pid, sym, q = r.portfolio_id, r.symbol.upper(), r.quantity
        cost = q * r.price_cents
        mine = (Portfolio.id == pid) & (Portfolio.email == r.email.lower())
        if session.scalar(select(Portfolio.id).where(mine)) is None:
            return False, "portfolio not found"
        if r.side == "BUY":
            # UPDATE condizionale: il saldo non va mai sotto zero
            res = session.execute(update(Portfolio).where(mine, Portfolio.capital_cents >= cost)
                                  .values(capital_cents=Portfolio.capital_cents - cost))
            if res.rowcount == 0:
                return False, "insufficient cash"
            stmt = insert(Azioni).values(portfolio_id=pid, symbol=sym, amount=q)
            session.execute(stmt.on_duplicate_key_update(amount=Azioni.amount + q))
        else:
            res = session.execute(update(Azioni).where(Azioni.portfolio_id == pid, Azioni.symbol == sym,
                                                       Azioni.amount >= q)
                                  .values(amount=Azioni.amount - q))
            if res.rowcount == 0:
                return False, "insufficient shares"
            session.execute(update(Portfolio).where(mine)
                            .values(capital_cents=Portfolio.capital_cents + cost))
        return True, ""

def serve() -> grpc.Server:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    portfolio_pb2_grpc.add_PortfolioServicer_to_server(PortfolioService(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    return server"""






# portfolio/app/grpc_server.py
from concurrent import futures
import grpc
from sqlalchemy import select, update, delete
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.exc import IntegrityError
from app import portfolio_pb2, portfolio_pb2_grpc
from app.db import SessionLocal
from app.models import AppliedOrder, Azioni, Portfolio

def _reply(o):
    return portfolio_pb2.ApplyOrderReply(applied=o.applied, reason=o.reason, cash_cents=o.cash_cents)
class PortfolioService(portfolio_pb2_grpc.PortfolioServicer):
    def ApplyOrder(self, request, context):
        if request.side not in ("BUY", "SELL") or request.quantity <= 0 or request.price_cents <= 0:
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "invalid order")
        with SessionLocal() as session:
            done = session.get(AppliedOrder, request.id)
            if done is not None:                      # ordine già visto: stesso esito, nessuna modifica
                return _reply(done)
            try:
                applied, reason = self._apply(session, request)
                cash = session.scalar(select(Portfolio.capital_cents)
                                      .where(Portfolio.id == request.portfolio_nome)) or 0
                record = AppliedOrder(order_id=request.id, portfolio_id=request.portfolio_nome,
                                       applied=applied, reason=reason, cash_cents=cash)
                session.add(record)
                session.commit()                      # modifiche e order_id in UNA transazione
            except IntegrityError:                    # stesso order_id applicato in parallelo
                session.rollback()                    # annulla anche le nostre modifiche
                record = session.get(AppliedOrder, request.id)
            return _reply(record)
    def _apply(self, session, r):
        pid, sym, q, p = r.portfolio_nome, r.symbol.upper(), r.quantity, r.price_cents
        cost = q * p
        mine = (Portfolio.id == pid) & (Portfolio.email == r.email.lower())
        if session.scalar(select(Portfolio.id).where(mine)) is None:
            return False, "portfolio not found"
        if r.side == "BUY":
            # UPDATE condizionale: controllo e scrittura atomici, il cash non va mai sotto zero
            res = session.execute(update(Portfolio).where(mine, Portfolio.capital_cents >= cost)
                                  .values(capital_cents=Portfolio.capital_cents - cost))
            if res.rowcount == 0:
                return False, "insufficient cash"
            stmt = insert(Azioni).values(portfolio_id=pid, symbol=sym, amount=q, avg_cost_cents=p)
            # lista di coppie, non keyword: SQLAlchemy con le keyword mette amount per primo.
            # Serve amount per ultimo, perché MySQL valuta le assegnazioni in ordine
            # e la media va calcolata con la quantità VECCHIA.
            session.execute(stmt.on_duplicate_key_update([
                ("avg_cost_cents", (Azioni.avg_cost_cents * Azioni.amount + q * p) / (Azioni.amount + q)),
                ("amount", Azioni.amount + q),
            ]))
        else:
            # vendita: il costo medio resta lo stesso
            res = session.execute(update(Azioni).where(Azioni.portfolio_id == pid, Azioni.symbol == sym,
                                                       Azioni.amount >= q)
                                  .values(amount=Azioni.amount - q))
            if res.rowcount == 0:
                return False, "insufficient shares"
            
            session.execute(delete(Azioni).where(Azioni.portfolio_id == pid, Azioni.symbol == sym,
                                                 Azioni.amount == 0))
            session.execute(update(Portfolio).where(mine)
                            .values(capital_cents=Portfolio.capital_cents + cost))
            
        return True, ""
def serve() -> grpc.Server:
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    portfolio_pb2_grpc.add_PortfolioServicer_to_server(PortfolioService(), server)
    server.add_insecure_port("[::]:50051")
    server.start()
    return server