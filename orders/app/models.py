from datetime import datetime
from sqlalchemy import JSON, BigInteger, String, UniqueConstraint
from sqlalchemy.dialects.mysql import DATETIME
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base

class Order(Base):

    __tablename__ = "orders"
    __table_args__ = (UniqueConstraint("email", "request_key", name="uq_order_key"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)   
    email: Mapped[str] = mapped_column(String(255), index=True)
    portfolio_nome: Mapped[int] = mapped_column(nullable=False)
    symbol: Mapped[str] = mapped_column(String(16))
    side: Mapped[str] = mapped_column(String(4))                    
    quantity: Mapped[int]
    price_cents: Mapped[int] = mapped_column(default=0)
    total_cents: Mapped[int] = mapped_column(default=0) 
    status: Mapped[str] = mapped_column(String(16), default="PENDING")
    reason: Mapped[str] = mapped_column(String(64), default="")
    request_key: Mapped[str | None] = mapped_column(String(64))
    accepted_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6))   # istante (UTC) in cui l'ordine è accettato


class Outbox(Base):
    """Messaggi da pubblicare su Kafka, scritti nella stessa transazione dell'ordine."""

    __tablename__ = "outbox"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)
    published_at: Mapped[datetime | None] = mapped_column(DATETIME(fsp=6), index=True)   # NULL = da pubblicare
