"""Il client di orders: inserimento e lettura degli ordini."""
import time

import httpx

from app.config import ORDERS_ATTEMPTS, ORDERS_TIMEOUT, ORDERS_URL, PAUSE


class OrdersUnreachable(Exception):
    """Nessuna risposta utile da orders."""


class OrderRefused(Exception):
    """orders ha risposto con un errore (404 simbolo, 422 dati, 503 servizio a valle)."""
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def place_order(email: str, portfolio_nome: int, symbol: str, side: str, quantity: int,
                request_key: str) -> tuple[int, dict]:
    """POST NON idempotente: si ritenta solo se la richiesta non è proprio partita."""
    pause = PAUSE
    for attempt in range(1, ORDERS_ATTEMPTS + 1):
        try:
            r = httpx.post(f"{ORDERS_URL}/orders",
                           json={"email": email, "portfolio_nome": portfolio_nome, "symbol": symbol,
                                 "side": side, "quantity": quantity},
                           headers={"Idempotency-Key": request_key},
                           timeout=ORDERS_TIMEOUT)
        except httpx.ConnectError:              # connessione rifiutata: orders non ha ricevuto nulla
            if attempt == ORDERS_ATTEMPTS:
                raise OrdersUnreachable()
            time.sleep(pause)
            pause *= 2
            continue
        except httpx.TransportError:            # timeout DOPO l'invio: l'ordine potrebbe esistere già
            raise OrdersUnreachable()           # ritentare creerebbe un secondo ordine
        if r.status_code == 201:
            return 201, r.json()
        try:
            detail = r.json().get("detail", "")
        except ValueError:
            detail = r.text
        raise OrderRefused(r.status_code, detail)


def get_orders(email: str) -> list[dict]:
    """GET: sempre sicuro da ritentare."""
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