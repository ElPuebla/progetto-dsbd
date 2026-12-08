import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./users.db")
MARKET_DATA_URL = os.environ.get("MARKET_DATA_URL", "http://localhost:8002")
PORTFOLIO_URL = os.environ.get("PORTFOLIO_URL", "http://localhost:8003")
MARKET_DATA_TIMEOUT = float(os.environ.get("MARKET_DATA_TIMEOUT", "5"))   # secondi per tentativo
MARKET_DATA_ATTEMPTS = int(os.environ.get("MARKET_DATA_ATTEMPTS", "3"))   # tentativi in tutto
PORTFOLIO_TIMEOUT = float(os.environ.get("PORTFOLIO_TIMEOUT", "5"))       # secondi per tentativo
PORTFOLIO_ATTEMPTS = int(os.environ.get("PORTFOLIO_ATTEMPTS", "3"))       # tentativi in tutto
ORDERS_URL = os.environ.get("ORDERS_URL", "http://localhost:8004")
ORDERS_TIMEOUT = float(os.environ.get("ORDERS_TIMEOUT", "30"))   # orders a sua volta chiama market-data e portfolio
ORDERS_ATTEMPTS = int(os.environ.get("ORDERS_ATTEMPTS", "3"))
PAUSE = float(os.environ.get("PAUSE", "0.5"))                              # prima pausa, poi raddoppia
#Qui riprendiamo esattamente l'approccio del professore.

#Noterai che utilizziamo os.environ.get().

#Significa che:
#- Se Docker fornisce DATABASE_URL, utilizziamo PostgreSQL.
#- Se eseguiamo il servizio localmente senza configurazione, utilizziamo SQLite.
#Questo ci permette di sviluppare e testare il servizio anche senza avviare subito Docker.