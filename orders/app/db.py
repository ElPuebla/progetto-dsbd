from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(DATABASE_URL) #Crea l'engine SQLAlchemy, che gestisce la connessione al database.
SessionLocal = sessionmaker(bind=engine) #sessionmaker()-->Crea una fabbrica di sessioni.


class Base(DeclarativeBase): #Base-->È la classe dalla quale erediteranno tutti i nostri modelli SQLAlchemy.
    pass


#get session()-->Fornisce una sessione al singolo endpoint tramite FastAPI Dependency Injection.
# Quando la richiesta termina, il blocco with chiude la sessione.
# Questa struttura è praticamente identica a quella del professore.
def get_session():
    with SessionLocal() as session:
        yield session