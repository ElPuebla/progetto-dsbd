"""Il client di market-data: una richiesta HTTP con timeout e retry."""
import time

import httpx

from app.config import MARKET_DATA_ATTEMPTS, MARKET_DATA_TIMEOUT, MARKET_DATA_URL, PAUSE

class AlreadyFollowing(Exception):
    """market-data ha risposto 409: il titolo è già nella watchlist."""

class UnknownSymbol(Exception):
    """market-data ha risposto 404: il simbolo non esiste."""


class MarketDataUnreachable(Exception):
    """Nessuna risposta utile dopo tutti i tentativi."""


def follow(email: str, symbol: str) -> dict:
    pause = PAUSE
    for attempt in range(1, MARKET_DATA_ATTEMPTS + 1):
        try:
            r = httpx.post(f"{MARKET_DATA_URL}/watchlist",
                           json={"email": email, "symbol": symbol},
                           timeout=MARKET_DATA_TIMEOUT)
            if r.status_code == 201:
                return r.json()                 # il JSON con lo storico
            if r.status_code == 404:
                raise UnknownSymbol()
            if r.status_code == 409:
                raise AlreadyFollowing()
        except httpx.TransportError:
            pass
        if attempt == MARKET_DATA_ATTEMPTS:
            raise MarketDataUnreachable()
        time.sleep(pause)
        pause *= 2
    
def get_watchlist(email: str) -> list[dict]:
    """Legge da market-data i simboli seguiti da un utente. GET: sempre sicuro da ritentare."""
    pause = PAUSE
    for attempt in range(1, MARKET_DATA_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{MARKET_DATA_URL}/watchlist/{email}", timeout=MARKET_DATA_TIMEOUT)
            if r.status_code == 200:
                return r.json()                 # lista di {"email": ..., "symbol": ...}
            # 5xx o altro: si ritenta
        except httpx.TransportError:            # rifiutata, timeout, nome non risolto
            pass
        if attempt == MARKET_DATA_ATTEMPTS:
            raise MarketDataUnreachable()
        time.sleep(pause)
        pause *= 2

#cancellazione watchlist
def delete_watchlist(email: str) -> None:
    """DELETE è idempotente: si può ritentare anche dopo un timeout."""
    pause = PAUSE
    for attempt in range(1, MARKET_DATA_ATTEMPTS + 1):
        try:
            r = httpx.delete(f"{MARKET_DATA_URL}/watchlist/{email}", timeout=MARKET_DATA_TIMEOUT)
            if r.status_code == 204:
                return
        except httpx.TransportError:
            pass
        if attempt == MARKET_DATA_ATTEMPTS:
            raise MarketDataUnreachable()
        time.sleep(pause)
        pause *= 2



