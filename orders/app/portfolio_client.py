"""Il client gRPC di portfolio: ApplyOrder con deadline e retry."""
import time

import grpc

from app import portfolio_pb2, portfolio_pb2_grpc
from app.config import PORTFOLIO_GRPC_ADDRESS, PORTFOLIO_ATTEMPTS, PORTFOLIO_TIMEOUT, PAUSE

channel = grpc.insecure_channel(PORTFOLIO_GRPC_ADDRESS)     # "portfolio:50051" dal compose
stub = portfolio_pb2_grpc.PortfolioStub(channel)

RETRYABLE = {grpc.StatusCode.UNAVAILABLE, grpc.StatusCode.DEADLINE_EXCEEDED}

def apply_order(id, email, portfolio_nome, symbol, side, quantity, price_cents):
    request = portfolio_pb2.ApplyOrderRequest(
        id=id,                       # nome del campo nel .proto = valore di Order.id
        email=email,
        portfolio_nome=portfolio_nome,     # int64 nel .proto
        symbol=symbol,
        side=side,
        quantity=quantity,
        price_cents=price_cents,
    )
    
    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            return stub.ApplyOrder(request, timeout=PORTFOLIO_TIMEOUT)
        except grpc.RpcError as e:
            if e.code() not in RETRYABLE or attempt == PORTFOLIO_ATTEMPTS:
                raise
            time.sleep(pause)
            pause *= 2