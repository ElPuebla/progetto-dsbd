#definiamo i dati che l'utente può inviare e ricevere

from pydantic import BaseModel, Field

class UserIn(BaseModel):
    email: str = Field(min_lenght=3, max_lenght=255)
    nome_utente: str = Field(min_lenght=3, max_lenght=255)
class UserOut(UserIn):
    id: int