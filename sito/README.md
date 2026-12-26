# Il ferrarese di casa

Un sito per telefono con cui una persona **scrive**, **corregge** e **pronuncia** il ferrarese. Le risposte arrivano da sole su un server, e Claude le porta nel traduttore.

Indirizzo, dopo l'unione su `main`: `https://pietrofabbri.github.io/ascolto-ferrarese/sito/#k=CHIAVE`

## Come è fatto

| File | Che cosa fa |
|---|---|
| `index.html`, `sito.js` | il sito. Salva prima sul telefono, poi manda. Senza rete aspetta e riparte |
| `domande.js` | che cosa si corregge e si pronuncia. Lo scrive `costruisci_domande.py` |
| `server.sql` | le tabelle e la sola funzione che il sito può chiamare |
| `porta_al_traduttore.py` | trasforma le risposte in correzioni per il traduttore, e le voci in file |

- **Server:** progetto Supabase `ferrarese-voci`, a Francoforte, piano gratuito. Le tabelle stanno nello schema `raccolta`, che non è raggiungibile da fuori: si passa solo da `public.raccogli`, che chiede la chiave del link. L'avviso di Supabase su questa funzione è atteso.
- **La chiave** è personale e sta solo nel link. Sul server c'è la sua impronta, non la chiave. Chi ha il link può aggiungere e cancellare risposte a nome di quella persona e rileggerne i testi, ma non riascoltare le voci.
- **La pausa:** il piano gratuito si ferma dopo una settimana quasi senza richieste. Lo tiene sveglio `.github/workflows/sveglia.yml`. GitHub spegne i lavori a orario dopo 60 giorni senza commit: in quel caso si riaccende da *Actions*.
- **Senza link** il sito si apre lo stesso, come prova: non manda niente.

## Un invito nuovo

Chiave a caso di almeno 20 caratteri (`python3 -c "import secrets; print(secrets.token_urlsafe(24))"`), poi sul server:

```sql
insert into raccolta.inviti (chi, luogo, impronta)
values ('nome', 'paese', encode(sha256(convert_to('CHIAVE', 'UTF8')), 'hex'));
```

Per spegnere un link: `update raccolta.inviti set attivo = false where chi = 'nome';`

## Dal server al traduttore

1. `python3 sito/porta_al_traduttore.py --sql` stampa la domanda. Claude la fa con il connettore Supabase e salva la risposta in un file.
2. `python3 sito/porta_al_traduttore.py RISPOSTA.json CARTELLA`, con la cartella **fuori** dai repository.
3. Nel traduttore: `python3 -m traduttore.cli correzioni importa CARTELLA/correzioni.jsonl --origine "sito"`, poi `promuovi`. Una correzione entra quando un secondo parlante concorda, o quando Pietro la conferma.
4. `da_guardare.jsonl` si legge a mano: parole senza traduzione, voci senza scritto.
5. Si segna `lavorata` sulle righe portate, e si rifà `domande.js` dal traduttore aggiornato.

**Le voci non entrano mai in un repository.** Nelle correzioni non compare il nome, ma un'etichetta.

## Le prove

`python3 prove/test_sito.py` e, con Playwright, `NODE_PATH=$(npm root -g) node prove/prova_sito.js`: il giro intero con microfono e server finti, a 360 e 412 px, senza rete, con il link sbagliato, con il microfono negato e con i caratteri doppi. Restano da provare un telefono vero e Safari.
