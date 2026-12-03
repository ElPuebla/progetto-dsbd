#definiamo la tabella users


from sqlalchemy import String

from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class User(Base):                      # the table events, as a class
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome_utente[str]= mapped_column(varchar(255), nullable=False )
    email: Mapped[str] = mapped_column(Strign(varchar(255)), unique=True,  nullable=False) #nullable impedisce che l'email sia NULL