# Le prime registrazioni

Che cosa serve per la **prima misura con audio vero**: quanto fa finta un modello generico davanti al ferrarese, e quanto aiuta il vincolo di lessico.

La stanza, il telefono, i venti minuti e la pulizia del file sono già in `audio/SESSIONE.md` del traduttore, e valgono uguali. Qui c'è solo quello che cambia.

Se la persona è lontana e registra da sola, si usa la pagina: [come mandarla](COME-MANDARE-LA-PAGINA.md). Il suo consenso è più stretto di quello qui sotto: solo uso interno, niente voce artificiale. Raccoglie le frasi, non il parlato libero, che resta la parte più utile e si fa di persona.

## Prima di cominciare

1. **Il consenso, con l'aggiunta.** Il modello del traduttore (`audio/modello-consenso.txt`) parla del gioco, e non dice che la voce verrà fatta ascoltare a un programma. Senza quella riga il consenso non copre questa misura. Si legge e si firma anche [`consenso-aggiunta.txt`](consenso-aggiunta.txt).
2. **Solo adulti**, per questa prima misura.
3. **Dove resta il file.** Sul computer di chi registra. In questo repository non entra mai: `.gitignore` esclude `audio/`, `grezzi/` e `lavorato/`.

## Che cosa si registra

| Minuti | Che cosa |
|---|---|
| 0–2 | Consenso, e come la persona vuole essere citata |
| 2–5 | Parlato libero: un piatto, un posto, la domenica |
| 5–12 | [Scheda delle frasi](SCHEDA-FRASI.md), parte A |
| 12–18 | Scheda delle frasi, parte P (parole) e poi parte B, fin dove si arriva |
| 18–20 | Le domande sulla varietà |

**Le frasi non si leggono.** `SESSIONE.md` esclude la lettura ad alta voce, perché chi legge parla in un altro modo. Si dice la frase in italiano e si chiede come la direbbe. Nemmeno questo è parlato spontaneo: per questo i tre minuti liberi si misurano a parte.

## Dopo

1. **Due persone trascrivono**, ognuna per conto suo, quello che sentono. Dove non sono d'accordo si riascolta; se il dubbio resta, il brano non entra nella misura.
2. **Un brano per frase**, e una riga per brano in `dati/audio.jsonl` del traduttore, con i campi scritti in testa a quel file. `testo` è la trascrizione concordata.
3. **Il modello gira in locale**, senza rete, e scrive un file con una riga per brano: `{"id": "A0001", "testo": "…"}`. Anche questo resta fuori dal repository. Nel resoconto si scrive quale modello, quale versione e quale lingua gli è stata indicata.
4. **Si sposta il patto** (`FRATELLO` e `PATTO`) al commit che contiene i brani, e si misura:

   ```bash
   PYTHONPATH=sorgenti python3 prove/misura_ascolto.py ASCOLTI.jsonl
   ```

## Che cosa si potrà dire, e che cosa no

- Con **una persona** si ha una riga di base su quella persona, non sul ferrarese.
- Le frasi della scheda vengono dagli stessi dati del lessico: il vincolo parte avvantaggiato. Il numero onesto è quello del parlato libero.
- Se chi parla ha anche verificato voci del glossario, va scritto accanto al numero.
- Se il vincolo non batte il modello da solo, si scrive e si pubblica lo stesso.
