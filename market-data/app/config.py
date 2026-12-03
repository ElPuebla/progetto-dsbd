
import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./market-data.db")

#Qui riprendiamo esattamente l'approccio del professore.

#Noterai che utilizziamo os.environ.get().

#Significa che:
#- Se Docker fornisce DATABASE_URL, utilizziamo PostgreSQL.
#- Se eseguiamo il servizio localmente senza configurazione, utilizziamo SQLite.
#Questo ci permette di sviluppare e testare il servizio anche senza avviare subito Docker.