# Paper Trading – Homework 1 DSBD 2026/27

Progetto di:

- Giuseppe Li Gioi 1000015761
- Vincenzo Samuele Giarratana 1000015125
- Paolo Vasile 1000099286

Simulatore di compravendita di titoli a prezzi di mercato reali, con quattro microservizi (**users**, **market-data**, **portfolio**, **orders**). Ogni microservizio ha il proprio database MySQL. La relazione è in [REPORT.md](REPORT.md).

## Requisiti

- Docker con Docker Compose v2 (`docker compose`)
- Accesso a Internet (market-data scarica i prezzi da Yahoo Finance tramite `yfinance`)

## Avvio

1. Nella radice del progetto creare un file `.env` con la password dei database:

   ```bash
   echo "DB_PASSWORD=una_password" > .env
   ```

   Se `DB_PASSWORD` manca, Compose si ferma con un errore.

2. Costruire e avviare tutti i servizi:

   ```bash
   docker compose up --build
   ```

   I servizi partono dopo che i rispettivi database superano l'health check (circa 20-30 secondi al primo avvio).

3. Per fermare tutto: `docker compose down`. Per cancellare anche i dati: `docker compose down -v`.

| Servizio | URL | Documentazione interattiva |
|---|---|---|
| users | http://localhost:8001 | http://localhost:8001/docs |
| market-data | http://localhost:8002 | http://localhost:8002/docs |
| portfolio | http://localhost:8003 (gRPC 50051 solo interna) | http://localhost:8003/docs |
| orders | http://localhost:8004 | http://localhost:8004/docs |

Il client usa normalmente **users**, che verifica l'esistenza dell'utente e inoltra la richiesta agli altri servizi. Le porte degli altri servizi sono esposte per i test.

## Struttura

```
compose.yaml            # servizi, database, reti e volumi
proto/portfolio.proto   # contratto gRPC orders -> portfolio (ApplyOrder)
users/  market-data/  portfolio/  orders/
    Dockerfile
    requirements.txt
    app/  main.py (API), models.py (tabelle), schemas.py (input/output), config.py (variabili d'ambiente), client verso gli altri servizi
```

Gli stub gRPC (`portfolio_pb2.py`, `portfolio_pb2_grpc.py`) vengono generati durante la build di portfolio e orders.

## API principali (users, porta 8001)

Gli importi sono sempre in **centesimi** (`1000000` = 10.000 USD).

| Metodo e percorso | Descrizione |
|---|---|
| `POST /users` | Registra un utente. Body: `{"email", "nome_utente"}`. 409 se l'email esiste già. |
| `GET /users/{id}` | Dati dell'utente con quell'id. 404 se non esiste. |
| `DELETE /users/{email}` | Cancella l'utente, i suoi portafogli e la sua watchlist. Lo storico ordini resta. |
| `POST /users/{email}/watchlist` | Segue un titolo e salva gli ultimi 30 giorni di OHLCV. Body: `{"symbol"}`. 409 se il titolo è già seguito. |
| `GET /users/{email}/watchlist` | Titoli seguiti, con i prezzi giornalieri. |
| `POST /users/{email}/portfolio` | Apre un portafoglio da 10.000 USD. Header obbligatorio `Idempotency-Key`: con una chiave già usata non crea un secondo portafoglio e risponde 409 con il portafoglio esistente. |
| `GET /users/{email}/portfolio` | Tutti i portafogli dell'utente. |
| `GET /users/{email}/portfolio/{request_key}` | Il portafoglio aperto con quella chiave. |
| `GET /users/{email}/portfolio/{pid}/azioni` | Posizioni del portafoglio `pid`: simbolo, quantità e costo medio. |
| `GET /users/{email}/portfolio/{pid}/value` | Valore stimato: cash + valore di vendita delle posizioni al prezzo attuale. |
| `POST /users/{email}/orders` | Inserisce un ordine. Body: `{"portfolio_nome": <id portafoglio>, "symbol", "side": "BUY"/"SELL", "quantity"}`. Header obbligatorio `Idempotency-Key`, una chiave nuova per ogni ordine: con una chiave già usata non crea un secondo ordine e risponde 409 con l'ordine esistente. |
| `GET /users/{email}/orders` | Ordini dell'utente con stato `EXECUTED`, `REJECTED` o `PENDING`. |

### Idempotency-Key

Apertura del portafoglio e inserimento di un ordine richiedono l'header `Idempotency-Key`. Il client usa **una chiave nuova per ogni operazione** e **la stessa chiave quando la ripete** dopo un errore o un timeout. Una richiesta ripetuta non ha effetti e riceve `409` con la risorsa creata la prima volta:

```json
{"msg": "order already exists", "order": {"id": "…", "status": "EXECUTED", "...": "..."}}
```

Due ordini identici con chiavi diverse vengono eseguiti entrambi.

### Altri endpoint (accesso diretto ai servizi)

- **market-data**: `GET /price/{symbol}` (prezzo attuale), `GET /fetch/{symbol}?period=1mo` (OHLCV senza salvare), `GET /watchlist/{symbol}/last` (ultima chiusura con data), `GET /watchlist/{symbol}/average?n=5` (media delle ultime N chiusure).
- **orders**: `GET /orders/{id}` (un ordine), `GET /orders?email=...` (ordini di un utente).
- **portfolio**: `GET /portfolio/{email}`, `GET /portfolios/{pid}/azioni?owner_email=...`, `GET /portfolios/{pid}/value?owner_email=...`.

## Esempio completo con curl

```bash
# 1. registrazione
curl -X POST localhost:8001/users -H "Content-Type: application/json" \
     -d '{"email":"mario@example.com","nome_utente":"mario"}'

# 2. apertura portafoglio (annotare l'"id" restituito, es. 1)
curl -X POST localhost:8001/users/mario@example.com/portfolio -H "Idempotency-Key: apertura-001"

# 3. seguire un titolo
curl -X POST localhost:8001/users/mario@example.com/watchlist -H "Content-Type: application/json" \
     -d '{"symbol":"AAPL"}'

# 4. acquisto e vendita (una chiave nuova per ogni ordine)
curl -X POST localhost:8001/users/mario@example.com/orders -H "Content-Type: application/json" \
     -H "Idempotency-Key: ordine-001" -d '{"portfolio_nome":1,"symbol":"AAPL","side":"BUY","quantity":5}'
curl -X POST localhost:8001/users/mario@example.com/orders -H "Content-Type: application/json" \
     -H "Idempotency-Key: ordine-002" -d '{"portfolio_nome":1,"symbol":"AAPL","side":"SELL","quantity":2}'

# ripetere ordine-001 non compra di nuovo: risponde 409 con l'ordine già eseguito
curl -X POST localhost:8001/users/mario@example.com/orders -H "Content-Type: application/json" \
     -H "Idempotency-Key: ordine-001" -d '{"portfolio_nome":1,"symbol":"AAPL","side":"BUY","quantity":5}'

# 5. consultazione
curl localhost:8001/users/mario@example.com/orders
curl localhost:8001/users/mario@example.com/portfolio/1/azioni
curl localhost:8001/users/mario@example.com/portfolio/1/value
```

Un ordine viene rifiutato (`status: "REJECTED"`) se il cash o le azioni non bastano. Se il simbolo non ha un prezzo, la risposta è 404. Se un servizio non è raggiungibile, la risposta è 503 e l'ordine resta `PENDING`: ripetendo la richiesta con la stessa `Idempotency-Key`, orders lo completa senza crearne un secondo.

## Raccolta dei prezzi

market-data aggiorna i prezzi dei titoli seguiti dal lunedì al venerdì alle 16:00 di New York (22:00 in Italia), solo nei giorni di apertura del NYSE.

## Variabili d'ambiente principali

| Variabile | Servizio | Valore nel compose |
|---|---|---|
| `DB_PASSWORD` | tutti (da `.env`) | obbligatoria |
| `MARKET_DATA_URL` | users, orders, portfolio | `http://market-data:8002` |
| `PORTFOLIO_URL` | users | `http://portfolio:8003` |
| `ORDERS_URL` | users | `http://orders:8004` |
| `PORTFOLIO_GRPC_ADDRESS` | orders | `portfolio:50051` |
| `*_TIMEOUT`, `*_ATTEMPTS`, `PAUSE` | client HTTP/gRPC | timeout per tentativo, numero di tentativi, prima pausa del backoff |
