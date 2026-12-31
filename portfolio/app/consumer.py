"""Processo separato da main.py: python -m app.consumer

Riceve gli ordini da orders.requested, li applica al portafoglio al massimo una volta
e pubblica l'esito su orders.outcomes. Sostituisce il server gRPC dell'homework 1.
"""
import json, logging, signal, threading
from confluent_kafka import Consumer, KafkaException, Producer, TopicPartition
from sqlalchemy import select
from app.apply_order import apply_order
from app.config import KAFKA_BOOTSTRAP, PORTFOLIO_GROUP, TOPIC_OUTCOMES, TOPIC_REQUESTED
from app.db import Base, SessionLocal, engine
from app.models import AppliedOrder, Portfolio

log = logging.getLogger("consumer")
stop = threading.Event()


class Unreadable(Exception):
    """Messaggio senza un ordine riconoscibile: riprovarlo non servirebbe."""


def parse(value):
    try:
        order = json.loads(value)
        if not isinstance(order["order_id"], str):
            raise TypeError("order_id non è una stringa")
    except (ValueError, KeyError, TypeError) as e:
        raise Unreadable(str(e))
    return order


def is_valid(order):
    numbers = [order.get(k) for k in ("portfolio_id", "quantity", "price_cents")]
    return (all(isinstance(n, int) and n > 0 for n in numbers)
            and order.get("side") in ("BUY", "SELL")
            and isinstance(order.get("symbol"), str) and isinstance(order.get("email"), str))


def handle(order):
    """Applica l'ordine al massimo una volta e restituisce l'esito da pubblicare."""
    if not is_valid(order):
        return {"order_id": order["order_id"], "status": "REJECTED", "reason": "invalid order"}

    with SessionLocal() as session:
        done = session.get(AppliedOrder, order["order_id"])
        if done is not None:
            log.info("ordine %s già applicato, ripubblico l'esito", done.order_id)
        else:
            applied, reason = apply_order(session, order)
            cash = session.scalar(select(Portfolio.capital_cents)
                                  .where(Portfolio.id == order["portfolio_id"])) or 0
            done = AppliedOrder(order_id=order["order_id"], portfolio_id=order["portfolio_id"],
                                applied=applied, reason=reason, cash_cents=cash)
            session.add(done)
            session.commit()                      # cash, azioni e applied_orders insieme
        return {"order_id": done.order_id, "reason": done.reason,
                "status": "EXECUTED" if done.applied else "REJECTED"}


def publish(producer, key, outcome):
    errors = []
    producer.produce(TOPIC_OUTCOMES, key=key, value=json.dumps(outcome),
                     on_delivery=lambda err, msg: errors.append(err))
    producer.flush(15)                            # aspetta l'ack del broker
    if errors != [None]:
        raise RuntimeError(f"esito non pubblicato: {errors}")


def main():
    producer = Producer({"bootstrap.servers": KAFKA_BOOTSTRAP, "acks": "all",
                         "enable.idempotence": True, "delivery.timeout.ms": 10000})
    consumer = Consumer({"bootstrap.servers": KAFKA_BOOTSTRAP, "group.id": PORTFOLIO_GROUP,
                         "enable.auto.commit": False, "auto.offset.reset": "earliest"})
    consumer.subscribe([TOPIC_REQUESTED])
    try:
        while not stop.is_set():
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                log.warning("kafka: %s", msg.error())
                continue

            try:
                outcome = handle(parse(msg.value()))       # 1. transazione su MySQL
                publish(producer, msg.key(), outcome)      # 2. esito su Kafka
                log.info("ordine %s: %s %s", outcome["order_id"], outcome["status"], outcome["reason"])
            except Unreadable as e:                        # errore permanente: si scarta e si conferma
                log.error("messaggio illeggibile, scartato (partizione %s, offset %s): %s",
                          msg.partition(), msg.offset(), e)
            except Exception:                              # errore temporaneo, es. database spento
                log.exception("riprovo l'offset %s", msg.offset())
                consumer.seek(TopicPartition(msg.topic(), msg.partition(), msg.offset()))
                stop.wait(2)
                continue

            try:
                consumer.commit(message=msg, asynchronous=False)   # 3. solo ora l'offset
            except KafkaException as e:                    # al peggio il messaggio torna: è già in applied_orders
                log.warning("offset %s non confermato: %s", msg.offset(), e)
    finally:
        consumer.close()                                   # lascia subito il gruppo: rebalance immediato


if __name__ == "__main__":
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    Base.metadata.create_all(bind=engine)
    main()
