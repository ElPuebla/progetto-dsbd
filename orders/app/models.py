from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

class Order(Base):
    __tablename__ = "orders"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)   # uuid
    email: Mapped[str] = mapped_column(String(255), index=True)
    portfolio_nome: Mapped[int] = mapped_column(nullable=False)
    symbol: Mapped[str] = mapped_column(String(16))
    side: Mapped[str] = mapped_column(String(4))                    # BUY / SELL
    quantity: Mapped[int]
    price_cents: Mapped[int] = mapped_column(default=0)
    total_cents: Mapped[int] = mapped_column(default=0) 
    status: Mapped[str] = mapped_column(String(16), default="PENDING")
    reason: Mapped[str] = mapped_column(String(64), default="")