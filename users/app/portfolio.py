import time, httpx
from app.config import PAUSE, PORTFOLIO_ATTEMPTS, PORTFOLIO_TIMEOUT, PORTFOLIO_URL
from urllib.parse import quote

class MarketDataDown(Exception):pass
class PortfolioNotFound(Exception):pass
class PortfolioAlreadyExists(Exception):pass
class PortfolioUnreachable(Exception):pass
    
def open_portfolio(email: str, request_key: str) -> dict:
    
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
                return 409, r.json()["detail"]
            raise PortfolioUnreachable()      
        except httpx.ConnectError:            
            pass
        except httpx.TimeoutException:        
            raise PortfolioUnreachable()
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2


def get_portfolio_user(email: str) -> dict:

    pause = PAUSE
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{PORTFOLIO_URL}/portfolio/{email}", timeout=PORTFOLIO_TIMEOUT)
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


def get_portfolio(email: str, request_key: str) -> dict:

    pause = PAUSE
    url = f"{PORTFOLIO_URL}/portfolio/{quote(email)}/{quote(request_key)}"
    for attempt in range(1, PORTFOLIO_ATTEMPTS + 1):
        try:
            r = httpx.get(url, timeout=PORTFOLIO_TIMEOUT)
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


def delete_portfolios(email: str) -> None:
    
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
                raise MarketDataDown()
        except httpx.TransportError:
            pass
        if attempt == PORTFOLIO_ATTEMPTS:
            raise PortfolioUnreachable()
        time.sleep(pause)
        pause *= 2