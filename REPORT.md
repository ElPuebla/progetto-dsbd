# Paper Trading – Relazione Homework 1 (DSBD 2026/27)

Gruppo: Giuseppe Li Gioi (1000015761), Vincenzo Samuele Giarratana (1000015125), Paolo Vasile (1000099286)

## 1. Architettura e scelte progettuali

L'applicazione è composta da quattro microservizi Python (users, market-data, portfolio, orders), ognuno con il proprio database e il proprio container, orchestrati da `compose.yaml`.

| Servizio | Porta | Responsabilità | Database |
|---|---|---|---|
| **users** | 8001 | Registrazione e cancellazione utenti (email univoca). È il punto d'ingresso del client: verifica che l'utente esista e inoltra le richieste agli altri servizi. | `db-users` |
| **market-data** | 8002 | Watchlist per utente, storico OHLCV, raccolta giornaliera, prezzo attuale (`GET /price/{symbol}`), ultima chiusura e media degli ultimi N giorni. Unico servizio che parla con la fonte esterna. | `db-market-data` |
| **portfolio** | 8003 HTTP, 50051 gRPC | Apre portafogli da 10.000 USD, mantiene cash e posizioni, applica gli ordini (server gRPC `ApplyOrder`), calcola il valore stimato del portafoglio. | `db-portfolio` |
| **orders** | 8004 | Riceve l'ordine, legge il prezzo da market-data, chiede a portfolio di applicarlo via gRPC, memorizza l'esito. | `db-orders` |

![Architettura: client, users, orders, portfolio, market-data, Yahoo Finance e i quattro database](images/architettura.jpg)

Le scelte progettuali sono le seguenti:

- Database separati e reti separate. Ogni database sta su una rete privata condivisa solo con il proprio servizio; i servizi comunicano sulla rete default. Nessun servizio può leggere il database di un altro: i dati si scambiano solo tramite API.

- users come punto d'ingresso. Ogni operazione dell'utente passa da users, che controlla l'esistenza dell’utente e poi chiama il servizio competente. Così gli altri servizi non devono chiamare users a ogni richiesta.

- Un utente può avere più portfoli con capitale iniziale pari a 1.000.000 di centesimi (per evitare arrotondamenti dei float). I portfoli vengono identificati dalla e-mail dell’utente e dal nome portfolio; infatti, non possono esistere per un singolo utente portfoli con lo stesso nome.

- Cancellazione utente: users cancella prima i portfoli (e di conseguenza vengono eliminate anche le informazioni relative a quel portfolio presenti nella tabella azioni che permette di vedere quali e quanti simboli sono presenti per ogni portfolio), poi la watchlist, infine l'utente. Se un servizio non risponde, l'utente non viene cancellato (503) e l'operazione si può ripetere. Lo storico degli ordini resta in orders come traccia contabile.

## 2. Chiamate remote e idempotenza

Le comunicazioni tra microservizi avvengono prevalentemente tramite HTTP, utilizzando API REST. L'unica eccezione è la comunicazione tra Orders e Portfolio, che avviene tramite gRPC. I servizi adottano una strategia comune: timeout per tentativo, massimo 3 tentativi e pausa iniziale di 0,5 secondi che raddoppia a ogni tentativo, con parametri configurabili tramite variabili d'ambiente. Una risposta 404 è considerata definitiva e non viene ritentata. Durante le chiamate remote, la sessione del database viene chiusa per evitare di mantenere occupata una connessione.

### Chiamate

**Users → Market-data**: il servizio Users utilizza una richiesta POST per permettere a un utente di seguire un simbolo, inserendolo nella tabella watchlist gestita da Market-data, e una richiesta GET per recuperare la watchlist dell'utente. La POST evita inserimenti duplicati grazie a controlli sul database e alla chiave primaria composta della tabella. Una richiesta ripetuta non genera quindi nuovi record, anche se può restituire una risposta 409 Conflict. La GET, invece, non è una semplice operazione di lettura: oltre a restituire i simboli seguiti dall'utente, aggiorna i relativi prezzi di chiusura e può quindi modificare lo stato del database.

**Users → Portfolio**: la comunicazione avviene tramite una POST per la creazione di un portfolio e quattro GET per recuperarne le informazioni: l’elenco del portfolio di un utente, un portfolio specifico tramite la sua request_key, i simboli acquistati con le relative quantità e il valore complessivo del portfolio. Tutte le GET sono idempotenti, poiché non modificano lo stato del sistema; il valore restituito può comunque variare tra chiamate successive in base all’andamento dei prezzi di mercato. Per la POST viene utilizzata una request_key, associata all’e-mail dell’utente e protetta da un vincolo di unicità nel database, così da impedire la creazione di record duplicati con la stessa chiave.

**Users → Orders**: la comunicazione avviene tramite una POST che permette di inserire un ordine e una GET che restituisce tutti gli ordini effettuati da un utente. La GET è idempotente perché si limita a leggere i dati. Anche la POST implementa un meccanismo di idempotenza tramite una Idempotency-Key, associata all'e-mail dell'utente e protetta da un vincolo di unicità nel database. Se una richiesta viene ripetuta con la stessa chiave, viene restituito l'ordine già esistente con risposta 409 Conflict, evitando duplicazioni.

**Orders → Market-data**: durante la creazione di un ordine (`POST /orders`), Orders effettua una richiesta GET per recuperare il prezzo del simbolo che l'utente intende acquistare o vendere. Essendo una richiesta in sola lettura, è idempotente rispetto agli effetti sullo stato. Il prezzo restituito viene utilizzato per calcolare il controvalore dell'ordine e viene salvato insieme a quest'ultimo, così da mantenere traccia del prezzo utilizzato. Se il simbolo non è valido, la richiesta viene interrotta; se Market-data non è raggiungibile dopo i tentativi previsti, Orders restituisce un errore 503 senza creare l'ordine.

**Orders → Portfolio**: In questo caso la comunicazione avviene tramite gRPC, attraverso il metodo ApplyOrder. Dopo aver salvato l'ordine nel proprio database con stato `PENDING`, Orders invia a Portfolio i dati necessari per applicarlo, compresi l'identificativo univoco dell'ordine, il tipo di operazione, la quantità e il prezzo. L'identificativo dell'ordine (`order.id`) viene utilizzato da Portfolio come chiave di idempotenza: prima di applicare l'operazione, Portfolio controlla se quell'ordine è già presente nella tabella `applied_orders`. Se è già stato elaborato, restituisce l'esito precedente senza modificare nuovamente il portfolio. Portfolio esegue quindi l'operazione e restituisce l'esito (`applied`, `reason` e `cash_cents`); Orders aggiorna di conseguenza lo stato dell'ordine in `EXECUTED` oppure `REJECTED`. Le modifiche al portfolio e la registrazione dell'ordine elaborato vengono salvate nella stessa transazione, evitando che un ordine venga contabilizzato più volte. In caso di problemi di comunicazione, Orders effettua nuovi tentativi per gli errori temporanei previsti; se la comunicazione continua a fallire, restituisce un errore 503 e lascia l'ordine in stato `PENDING`, così da poter riprovare successivamente con lo stesso identificativo.

**Portfolio → Market-data**: Il servizio Portfolio comunica con Market-data tramite un metodo GET per recuperare l'ultimo prezzo disponibile di un titolo. Questa comunicazione viene utilizzata principalmente per calcolare il valore complessivo del portfolio: Portfolio interroga Market-data per ottenere il prezzo corrente di ciascun simbolo presente nel portfolio di cui vogliamo sapere il prezzo totale. La chiamata è idempotente rispetto agli effetti sul sistema, poiché si tratta di un'operazione di sola lettura e la sua ripetizione non modifica lo stato dei servizi coinvolti. Il valore restituito può comunque variare tra richieste successive, in quanto dipende dai dati forniti dalla fonte esterna.

## 3. Richieste concorrenti

- Due ordini sullo stesso portfolio (ad esempio due acquisti che insieme superano il cash): MySQL blocca la riga durante l'UPDATE condizionale. Il secondo ordine aspetta il primo e poi controlla la condizione sul cash già aggiornato, quindi viene rifiutato.

- Lo stesso ordine applicato due volte nello stesso momento (per un retry): l'id è la chiave primaria di `applied_orders`. Il secondo inserimento fallisce, la sua transazione viene annullata, comprese le modifiche al cash, e viene restituito l'esito del primo.

- Due ordini o due aperture con la stessa Idempotency-Key nello stesso momento: entrambi superano il controllo iniziale, ma il vincolo `UNIQUE(email, request_key)` accetta un solo inserimento. Il secondo riceve un errore di integrità, annulla la transazione, rilegge la risorsa creata dal primo e risponde 409.

- Due registrazioni con la stessa email, due follow dello stesso titolo: decidono il vincolo UNIQUE sull'email e la chiave primaria della watchlist.

## 4. Fonte esterna

Come fonte è stata usata yfinance (Yahoo Finance), che non richiede una API key e fornisce i dati OHLCV giornalieri. Abbiamo considerato anche Twelve Data, ma il piano gratuito ha un limite di chiamate al minuto e al giorno. Il difetto di yfinance è che non è un'API ufficiale e Yahoo può limitare le richieste; per questo ogni chiamata alla fonte è dentro un `try/except` e, se fallisce, il servizio risponde 503.

**Quante chiamate facciamo:**

- quando un utente segue un titolo: una chiamata, che scarica gli ultimi 30 giorni;

- raccolta giornaliera: dal lunedì al venerdì alle 16:00 di New York (22:00 in Italia), con APScheduler. Prima controlliamo con il calendario del NYSE che sia un giorno di borsa. Facciamo una chiamata per ogni simbolo seguito, non per ogni utente;

- per ogni ordine: una chiamata per il prezzo attuale.

**Se la raccolta fallisce o salta un giorno:** l'errore su un simbolo viene scritto nel log e non blocca gli altri simboli. Se il servizio è spento all'ora della raccolta, lo scheduler la recupera entro un'ora; dopo, quel giorno manca. Il client se ne accorge perché ogni prezzo ha il campo `day` con la sua data.
