#definiamo i dati che l'utente può inviare e ricevere

from pydantic import BaseModel, Field, field_validator

class PortfolioIn(BaseModel):
    email: str = Field(min_length=3, max_length=255)

class PortfolioOut(BaseModel):
    id: int
    email: str = Field(min_length=3, max_length=255)
    capital_cents: float
    request_key: str = Field(min_length=3, max_length=16)

class AzioniIn(BaseModel):
    amount: int = Field(gt=0)