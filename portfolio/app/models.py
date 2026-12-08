#definiamo la tabella users

from typing import Optional
from sqlalchemy import String, UniqueConstraint, ForeignKey

from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

INITIAL_CAPITAL_CENTS = 1_000_000          # 10.000 USD

class Portfolio(Base):                      # the table events, as a class
    __tablename__ = "portfolio"
    __table_args__ = (UniqueConstraint("email", "request_key", name="uq_portfolio_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255),  index=True, nullable=False) #nullable impedisce che l'email sia NULL
    capital_cents: Mapped[int] = mapped_column(nullable=False, default=INITIAL_CAPITAL_CENTS)
    request_key: Mapped[Optional[str]] = mapped_column(String(64))   # l'Idempotency-Key dell'apertura
    

class Azioni(Base):
    __tablename__ = "azioni"

    portfolio_id: Mapped[int] = mapped_column(
        ForeignKey("portfolio.id", ondelete="CASCADE"),            # "tabella.colonna"
        primary_key=True,)
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    amount: Mapped[int] = mapped_column(nullable=False)
    avg_cost_cents: Mapped[int] = mapped_column(nullable=False, default=0)  # costo medio per azione, in centesimi

class AppliedOrder(Base):
    __tablename__ = "applied_orders"
    order_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(nullable=False)
    applied: Mapped[bool] = mapped_column(nullable=False)
    reason: Mapped[str] = mapped_column(String(64), default="")
    cash_cents: Mapped[int] = mapped_column(nullable=False, default=0)


