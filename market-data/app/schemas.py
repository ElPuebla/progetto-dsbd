from datetime import date, datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

class WatchlistIn(BaseModel):

    email: str = Field(min_length=3, max_length=255)
    symbol: str = Field(min_length=1, max_length=16)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()           


class WatchlistOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)    

    email: str
    symbol: str
    day: date
    open_cents: int
    high_cents: int
    low_cents: int
    close_cents: int
    volume: int

class PriceOut(BaseModel):

    model_config = ConfigDict(from_attributes=True)

    symbol: str
    day: date
    open_cents: int
    high_cents: int
    low_cents: int
    close_cents: int
    volume: int


class LatestCloseOut(BaseModel):
    
    symbol: str
    day: date                  
    close_cents: int


class AverageCloseOut(BaseModel):

    symbol: str
    days_requested: int
    days_used: int             
    average_close_cents: float


class CollectionStatusOut(BaseModel):
    
    model_config = ConfigDict(from_attributes=True)
    started_at: datetime
    finished_at: Optional[datetime]
    status: str
    symbols_ok: int
    symbols_failed: int
    error: Optional[str]

class FollowOut(BaseModel):
    email: str
    symbol: str
    history: list[PriceOut]

