from pydantic import BaseModel, ConfigDict, Field

class OrderIn(BaseModel):
    email: str
    portfolio_nome: int
    symbol: str = Field(min_length=1, max_length=16)
    side: str = Field(pattern="^(BUY|SELL)$")
    quantity: int = Field(gt=0)

class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)   # legge direttamente da Order
    id: str
    email: str
    portfolio_nome: int
    symbol: str
    side: str
    quantity: int
    price_cents: int
    total_cents: int
    status: str
    reason: str
    request_key: str | None = Field(default=None, max_length=64)