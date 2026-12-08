import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./orders.db")
MARKET_DATA_URL = os.environ.get("MARKET_DATA_URL", "http://localhost:8002")
MARKET_DATA_TIMEOUT = float(os.environ.get("MARKET_DATA_TIMEOUT", "5"))   # secondi per tentativo
MARKET_DATA_ATTEMPTS = int(os.environ.get("MARKET_DATA_ATTEMPTS", "3"))   # tentativi in tutto
PORTFOLIO_GRPC_ADDRESS = os.environ.get("PORTFOLIO_GRPC_ADDRESS", "localhost:50051")
PORTFOLIO_TIMEOUT = float(os.environ.get("PORTFOLIO_TIMEOUT", "2"))       # deadline gRPC per tentativo
PORTFOLIO_ATTEMPTS = int(os.environ.get("PORTFOLIO_ATTEMPTS", "3"))
PAUSE = float(os.environ.get("PAUSE", "0.5"))                              # prima pausa, poi raddoppia