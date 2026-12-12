import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./market-data.db")
