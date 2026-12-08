"""Il client di market-data usato da orders: una richiesta HTTP con timeout e retry."""
import time

import httpx

from app.config import MARKET_DATA_ATTEMPTS, MARKET_DATA_TIMEOUT, MARKET_DATA_URL, PAUSE


class UnknownSymbol(Exception):
    """market-data ha risposto 404: nessun prezzo per il simbolo."""


class MarketDataUnreachable(Exception):
    """Nessuna risposta utile dopo tutti i tentativi."""


def get_price(symbol: str) -> int:
    """Prezzo attuale in centesimi. GET: sempre sicuro da ritentare."""
    pause = PAUSE
    for attempt in range(1, MARKET_DATA_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{MARKET_DATA_URL}/price/{symbol.upper()}", timeout=MARKET_DATA_TIMEOUT)
            if r.status_code == 200:
                return r.json()["price_cents"]
            if r.status_code == 404:
                raise UnknownSymbol()           # simbolo inesistente: inutile ritentare
            # 503 o altro 5xx: si ritenta
        except httpx.TransportError:            # rifiutata, timeout, nome non risolto
            pass
        if attempt == MARKET_DATA_ATTEMPTS:
            raise MarketDataUnreachable()
        time.sleep(pause)
        pause *= 2                              # pausa raddoppiata a ogni tentativo