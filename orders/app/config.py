import os

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./orders.db")
MARKET_DATA_URL = os.environ.get("MARKET_DATA_URL", "http://localhost:8002")
MARKET_DATA_TIMEOUT = float(os.environ.get("MARKET_DATA_TIMEOUT", "5"))
MARKET_DATA_ATTEMPTS = int(os.environ.get("MARKET_DATA_ATTEMPTS", "3"))
PAUSE = float(os.environ.get("PAUSE", "0.5"))

# Kafka: usato solo da worker.py
KAFKA_BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:9092")
TOPIC_REQUESTED = os.environ.get("TOPIC_REQUESTED", "orders.requested")
TOPIC_OUTCOMES = os.environ.get("TOPIC_OUTCOMES", "orders.outcomes")
OUTCOMES_GROUP = os.environ.get("OUTCOMES_GROUP", "orders-outcomes")
RELAY_PAUSE = float(os.environ.get("RELAY_PAUSE", "0.5"))
