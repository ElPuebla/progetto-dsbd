"""Processo separato da main.py: python -m app.worker

- relay: pubblica su orders.requested le righe di outbox non ancora pubblicate
- outcomes: legge orders.outcomes e porta l'ordine a EXECUTED o REJECTED
"""
import json, logging, signal, threading
from datetime import datetime, timezone
from confluent_kafka import Consumer, Producer, TopicPartition
from sqlalchemy import select, update
from app.config import KAFKA_BOOTSTRAP, OUTCOMES_GROUP, RELAY_PAUSE, TOPIC_OUTCOMES, TOPIC_REQUESTED
from app.db import Base, SessionLocal, engine
from app.models import Order, Outbox

log = logging.getLogger("worker")
stop = threading.Event()


def publish_pending(producer):
    with SessionLocal() as session:
        rows = session.scalars(select(Outbox).where(Outbox.published_at.is_(None))
                               .order_by(Outbox.id).limit(100)).all()
        for row in rows:
            errors = []
            producer.produce(TOPIC_REQUESTED, key=row.key, value=json.dumps(row.payload),
                             on_delivery=lambda err, msg: errors.append(err))
            producer.flush(15)                    # un messaggio alla volta: aspetta l'ack del broker
            if errors != [None]:
                log.warning("ordine %s non pubblicato, riprovo: %s", row.payload["order_id"], errors)
                return                            # si riparte da questa riga, l'ordine non cambia
            row.published_at = datetime.now(timezone.utc).replace(tzinfo=None)
            session.commit()
            log.info("pubblicato l'ordine %s", row.payload["order_id"])


def relay():
    producer = Producer({"bootstrap.servers": KAFKA_BOOTSTRAP, "acks": "all",
                         "enable.idempotence": True, "delivery.timeout.ms": 10000})
    while not stop.is_set():
        publish_pending(producer)
        stop.wait(RELAY_PAUSE)


def save_outcome(order_id, status, reason):
    with SessionLocal() as session:
        res = session.execute(update(Order).where(Order.id == order_id, Order.status == "PENDING")
                              .values(status=status, reason=reason))
        session.commit()
    if res.rowcount == 1:
        log.info("ordine %s: %s", order_id, status)
    else:
        log.info("ordine %s: esito già registrato o ordine sconosciuto, ignorato", order_id)


def parse_outcome(value):
    event = json.loads(value)
    if event["status"] not in ("EXECUTED", "REJECTED"):
        raise ValueError(f"status non valido: {event['status']}")
    return event["order_id"], event["status"], event.get("reason", "")


def outcomes():
    consumer = Consumer({"bootstrap.servers": KAFKA_BOOTSTRAP, "group.id": OUTCOMES_GROUP,
                         "enable.auto.commit": False, "auto.offset.reset": "earliest"})
    consumer.subscribe([TOPIC_OUTCOMES])
    try:
        while not stop.is_set():
            msg = consumer.poll(1.0)
            if msg is None:
                continue
            if msg.error():
                log.warning("kafka: %s", msg.error())
                continue
            try:
                outcome = parse_outcome(msg.value())
            except (ValueError, KeyError, TypeError):
                log.exception("messaggio illeggibile, scartato: %r", msg.value())
                outcome = None                        # riprovare non servirebbe
            if outcome is not None:
                try:
                    save_outcome(*outcome)
                except Exception:                     # es. database spento: si rilegge lo stesso messaggio
                    log.exception("esito non salvato, riprovo l'offset %s", msg.offset())
                    consumer.seek(TopicPartition(msg.topic(), msg.partition(), msg.offset()))
                    stop.wait(2)
                    continue
            consumer.commit(message=msg, asynchronous=False)   # solo dopo il commit su MySQL
    finally:
        consumer.close()


if __name__ == "__main__":
    logging.basicConfig(level="INFO", format="%(asctime)s %(levelname)s %(message)s")
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    Base.metadata.create_all(bind=engine)

    threads = [threading.Thread(target=f, daemon=True) for f in (relay, outcomes)]
    for t in threads:
        t.start()
    while all(t.is_alive() for t in threads) and not stop.is_set():
        stop.wait(1)

    crashed = not stop.is_set()                   # un thread è morto: si esce e Docker riavvia
    stop.set()
    for t in threads:
        t.join(20)
    raise SystemExit(1 if crashed else 0)
