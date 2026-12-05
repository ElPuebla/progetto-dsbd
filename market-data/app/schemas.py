# market-data/app/schemas.py
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class WatchlistIn(BaseModel):
    """Il body di POST /watchlist: un utente comincia a seguire un titolo."""

    email: str = Field(min_length=3, max_length=255)
    symbol: str = Field(min_length=1, max_length=16)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()           # "aapl" e "AAPL" sono lo stesso simbolo


class WatchlistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)    # si costruisce direttamente da una riga SQLAlchemy

    email: str
    symbol: str
    day: date
    open_cents: int
    high_cents: int
    low_cents: int
    close_cents: int
    volume: int

class PriceOut(BaseModel):
    """Una giornata di borsa (OHLCV). Prezzi in centesimi interi."""

    model_config = ConfigDict(from_attributes=True)

    symbol: str
    day: date
    open_cents: int
    high_cents: int
    low_cents: int
    close_cents: int
    volume: int


class LatestCloseOut(BaseModel):
    """L'ultima chiusura di un simbolo con la sua data: la risposta che legge orders."""

    symbol: str
    day: date                  # la data permette al client di accorgersi di un dato vecchio
    close_cents: int


class AverageCloseOut(BaseModel):
    """La media delle chiusure degli ultimi N giorni."""

    symbol: str
    days_requested: int
    days_used: int             # i giorni di borsa realmente disponibili, può essere meno di N
    average_close_cents: float


class CollectionStatusOut(BaseModel):
    """Facoltativa: come è andata l'ultima raccolta giornaliera."""

    model_config = ConfigDict(from_attributes=True)

    started_at: datetime
    finished_at: Optional[datetime]
    status: str
    symbols_ok: int
    symbols_failed: int
    error: Optional[str]

class FollowOut(BaseModel):
    """La risposta di POST /watchlist: il simbolo seguito e il suo storico recente."""

    email: str
    symbol: str
    history: list[PriceOut]

