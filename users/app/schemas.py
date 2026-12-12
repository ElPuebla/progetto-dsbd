from typing import Literal
from pydantic import BaseModel, Field, field_validator

class UserIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    nome_utente: str = Field(min_length=3, max_length=255)

class UserOut(UserIn):
    id: int

class FollowIn(BaseModel):

    symbol: str = Field(min_length=1, max_length=16)

    @field_validator("symbol")
    @classmethod
    def normalize_symbol(cls, value: str) -> str:
        return value.strip().upper()

class WatchlistItemOut(BaseModel):
    email: str
    symbol: str


class OrderRequest(BaseModel):
    portfolio_nome: int
    symbol: str = Field(min_length=1, max_length=16)
    side: Literal["BUY", "SELL"]
    quantity: int = Field(gt=0)