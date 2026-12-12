#definiamo i dati che l'utente può inviare e ricevere

from pydantic import BaseModel, Field, field_validator, ConfigDict

class PortfolioIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)

class PortfolioOut(BaseModel):
    id: int
    email: str = Field(min_length=3, max_length=255)
    capital_cents: int
    request_key: str | None = Field(default=None, max_length=64)

class AzioniIn(BaseModel):
    amount: int = Field(gt=0)

class AzioniOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # legge direttamente da Azioni
    portfolio_id: int
    symbol: str
    amount: int
    avg_cost_cents: int