import time, httpx
from app.config import MARKET_DATA_ATTEMPTS, MARKET_DATA_TIMEOUT, MARKET_DATA_URL, PAUSE

class AlreadyFollowing(Exception):pass
class UnknownSymbol(Exception):pass
class MarketDataUnreachable(Exception):pass


def follow(email: str, symbol: str) -> dict:
    pause = PAUSE
    for attempt in range(1, MARKET_DATA_ATTEMPTS + 1):
        try:
            r = httpx.post(f"{MARKET_DATA_URL}/watchlist",
                           json={"email": email, "symbol": symbol},
                           timeout=MARKET_DATA_TIMEOUT)
            if r.status_code == 201:
                return r.json()        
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
    
    pause = PAUSE
    for attempt in range(1, MARKET_DATA_ATTEMPTS + 1):
        try:
            r = httpx.get(f"{MARKET_DATA_URL}/watchlist/{email}", timeout=MARKET_DATA_TIMEOUT)
            if r.status_code == 200:
                return r.json()                 
        except httpx.TransportError:            
            pass
        if attempt == MARKET_DATA_ATTEMPTS:
            raise MarketDataUnreachable()
        time.sleep(pause)
        pause *= 2


def delete_watchlist(email: str) -> None:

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



