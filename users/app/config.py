import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./users.db")
MARKET_DATA_URL = os.environ.get("MARKET_DATA_URL", "http://localhost:8002")
PORTFOLIO_URL = os.environ.get("PORTFOLIO_URL", "http://localhost:8003")
MARKET_DATA_TIMEOUT = float(os.environ.get("MARKET_DATA_TIMEOUT", "5"))   
MARKET_DATA_ATTEMPTS = int(os.environ.get("MARKET_DATA_ATTEMPTS", "3"))   
PORTFOLIO_TIMEOUT = float(os.environ.get("PORTFOLIO_TIMEOUT", "5"))       
PORTFOLIO_ATTEMPTS = int(os.environ.get("PORTFOLIO_ATTEMPTS", "3"))       
ORDERS_URL = os.environ.get("ORDERS_URL", "http://localhost:8004")
ORDERS_TIMEOUT = float(os.environ.get("ORDERS_TIMEOUT", "30"))   
ORDERS_ATTEMPTS = int(os.environ.get("ORDERS_ATTEMPTS", "3"))
PAUSE = float(os.environ.get("PAUSE", "0.5"))                    
