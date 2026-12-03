#definiamo i dati che l'utente può inviare e ricevere

from pydantic import BaseModel, EmailStr

class UserIn(BaseModel):
    email: EmailStr

class UserOut(UserIn):
    id: int