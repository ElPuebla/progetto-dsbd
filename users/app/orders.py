import time, httpx
from urllib.parse import quote
from app.config import ORDERS_ATTEMPTS, ORDERS_TIMEOUT, ORDERS_URL, PAUSE

class OrdersUnreachable(Exception):
    pass

class OrderNotFound(Exception):
    pass

class OrderRefused(Exception):
    
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def place_order(email: str, portfolio_nome: int, symbol: str, side: str, quantity: int,
                request_key: str) -> tuple[int, dict]:
    
    pause = PAUSE
    for attempt in range(1, ORDERS_ATTEMPTS + 1):
        try:
            r = httpx.post(f"{ORDERS_URL}/orders",
                           json={"email": email, "portfolio_nome": portfolio_nome, "symbol": symbol,
                                 "side": side, "quantity": quantity},
                           headers={"Idempotency-Key": request_key},
                           timeout=ORDERS_TIMEOUT)
        except httpx.ConnectError:
            if attempt == ORDERS_ATTEMPTS:
                raise OrdersUnreachable()
            time.sleep(pause)
            pause *= 2
            continue
        except httpx.TransportError:            
            raise OrdersUnreachable()           
        if r.status_code == 202:
            return 202, r.json()
        if r.status_code == 409:                  # chiave già usata: si restituisce l'ordine esistente
            return 409, r.json()["detail"]
        try:
            detail = r.json().get("detail", "")
        except ValueError:
            detail = r.text
        raise OrderRefused(r.status_code, detail)


def get_orders(email: str) -> list[dict]:
    
    pause = PAUSE
    for attempt in range(1, ORDERS_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{ORDERS_URL}/orders", params={"email": email}, timeout=ORDERS_TIMEOUT)
            if r.status_code == 200:
                return r.json()
        except httpx.TransportError:
            pass
        if attempt == ORDERS_ATTEMPTS:
            raise OrdersUnreachable()
        time.sleep(pause)
        pause *= 2


def get_order(email: str, order_id: str) -> dict:

    pause = PAUSE
    for attempt in range(1, ORDERS_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{ORDERS_URL}/orders/{quote(order_id, safe='')}", timeout=ORDERS_TIMEOUT)
            if r.status_code == 200:
                order = r.json()
                if order["email"] != email:       # ordine di un altro utente
                    raise OrderNotFound()
                return order
            if r.status_code == 404:
                raise OrderNotFound()
        except httpx.TransportError:
            pass
        if attempt == ORDERS_ATTEMPTS:
            raise OrdersUnreachable()
        time.sleep(pause)
        pause *= 2
