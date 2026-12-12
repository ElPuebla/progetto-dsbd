from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column
from app.db import Base


class User(Base):                      
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome_utente:Mapped[str]= mapped_column(String(255), nullable=False )
    email: Mapped[str] = mapped_column(String(255), unique=True,  nullable=False)