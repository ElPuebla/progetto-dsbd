from datetime import date, datetime
from typing import Optional
from sqlalchemy import BigInteger, String, func
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class Price(Base):

    __tablename__ = "prices"
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    open_cents: Mapped[int]
    high_cents: Mapped[int]
    low_cents: Mapped[int]
    close_cents: Mapped[int]
    volume: Mapped[int] = mapped_column(BigInteger)       
    


class WatchlistItem(Base):

    __tablename__ = "watchlist"
    email: Mapped[str] = mapped_column(String(255), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(16), primary_key=True)
    day: Mapped[date] = mapped_column(primary_key=True)
    open_cents: Mapped[int]
    high_cents: Mapped[int]
    low_cents: Mapped[int]
    close_cents: Mapped[int]
    volume: Mapped[int] = mapped_column(BigInteger)
