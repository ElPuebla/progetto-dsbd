"""Il client di portfolio: una richiesta HTTP con timeout e retry."""
import time
import httpx
from app.config import PAUSE, PORTFOLIO_ATTEMPTS, PORTFOLIO_TIMEOUT, PORTFOLIO_URL
from urllib.parse import quote


class MarketDataDown(Exception):
    """portfolio ha risposto 503: market-data non raggiungibile, prezzi non disponibili."""

class PortfolioNotFound(Exception):
    """portfolio ha risposto 404: l'utente non ha un portafoglio."""

class PortfolioAlreadyExists(Exception):
    """portfolio ha risposto 409: il portafoglio esiste già."""

class PortfolioUnreachable(Exception):
    """Nessuna risposta utile dopo tutti i tentativi."""
def open_portfolio(email: str, request_key: str) -> dict:
    """Apre un nuovo portafoglio. Si ritenta solo se la connessione fallisce: con un timeout
    il portafoglio potrebbe essere già stato creato, quindi non si ripete."""
    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.post(f"{PORTFOLIO_URL}/portfolio",
                           json={"email": email},
                           headers={"Idempotency-Key": request_key},
                           timeout=PORTFOLIO_TIMEOUT)
            if r.status_code == 201:
                return 201, r.json()
            if r.status_code == 409:
                return 409, r.json()["detail"]  # {"msg": ..., "portfolio": {...}}
            raise PortfolioUnreachable()        # risposta inattesa: non si ritenta
        except httpx.ConnectError:              # server non raggiungibile: niente è stato creato
            pass
        except httpx.TimeoutException:          # esito sconosciuto: meglio fermarsi
            raise PortfolioUnreachable()
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2


#ricerca tutti i portafogli di un utente
def get_portfolio_user(email: str) -> dict:
    """Legge da portfolio il portafoglio di un utente. GET: sempre sicuro da ritentare."""
    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{PORTFOLIO_URL}/portfolio/{email}", timeout=PORTFOLIO_TIMEOUT)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                raise PortfolioNotFound()
            # 5xx o altro: si ritenta
        except httpx.TransportError:            # rifiutata, timeout, nome non risolto
            pass
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2

#ricerca singolo portafoglio
def get_portfolio(email: str, request_key: str) -> dict:
    """Legge da portfolio un portafoglio specifico di un utente. GET: sempre sicuro da ritentare."""
    pause = PAUSE
    url = f"{PORTFOLIO_URL}/portfolio/{quote(email)}/{quote(request_key)}"
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.get(url, timeout=PORTFOLIO_TIMEOUT)
            if r.status_code == 200:
                return r.json()                  # un solo portafoglio
            if r.status_code == 404:
                raise PortfolioNotFound()        # risposta definitiva: non si ritenta
            # 5xx o altro: si ritenta
        except httpx.TransportError:             # rifiutata, timeout, nome non risolto
            pass
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2

#cancellazione portafoglio
def delete_portfolios(email: str) -> None:
    """DELETE è idempotente: si può ritentare anche dopo un timeout."""
    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.delete(f"{PORTFOLIO_URL}/portfolio/{email}", timeout=PORTFOLIO_TIMEOUT)
            if r.status_code == 204:
                return
        except httpx.TransportError:
            pass
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2

def get_azioni(pid: int, email: str) -> list[dict]:
    """GET: sempre sicuro da ritentare."""
    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{PORTFOLIO_URL}/portfolios/{pid}/azioni", params={"owner_email": email}, timeout=PORTFOLIO_TIMEOUT)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                raise PortfolioNotFound()
        except httpx.TransportError:
            pass
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2

def get_value(pid: int, email: str) -> dict:
    """Valore stimato del portafoglio. GET: sicuro da ritentare."""
    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{PORTFOLIO_URL}/portfolios/{pid}/value",
                          params={"owner_email": email}, timeout=PORTFOLIO_TIMEOUT)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404:
                raise PortfolioNotFound()
            if r.status_code == 503:
                raise MarketDataDown()     # portfolio ha già ritentato market-data: inutile ripetere
        except httpx.TransportError:
            pass
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2