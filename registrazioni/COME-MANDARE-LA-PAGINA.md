# Mandare la pagina, e riaprire quello che torna

`pagina.html` fa registrare le frasi della [scheda](SCHEDA-FRASI.md) a una persona che sta a casa sua, con il suo telefono. Alla fine la persona manda su WhatsApp **un solo file**, con le voci e le risposte.

## Quale strada

**Si manda un indirizzo `https`, non il file.** Un file `.html` allegato a WhatsApp spesso non funziona: su iPhone di solito si apre in un'anteprima che non fa girare la pagina, su Android spesso senza microfono e senza memoria.

| | Come la riceve | Che cosa succede |
|---|---|---|
| **1. Indirizzo** (consigliata) | un link | registra dalla pagina, si può interrompere e riprendere, il file parte dal tasto «Manda con WhatsApp» |
| **2. File** | `pagina.html` come documento | se il microfono manca, la pagina fa registrare con l'app del telefono; se non può ricordare, avvisa di non chiuderla |
| **3. Messaggi vocali** | il file, o niente | se la pagina non gira, il file mostra lo stesso le frasi numerate e spiega come rispondere con i vocali |

**L'indirizzo oggi non esiste: la pagina non è pubblicata, e lo decide Pietro.** Il modo più semplice è unire questo branch e attivare GitHub Pages sulla repo (Settings, Pages, branch `main`, cartella `/`). L'indirizzo diventa `https://pietrofabbri.github.io/ascolto-ferrarese/registrazioni/pagina.html`. Chiunque lo conosca può aprire la pagina, ma nessuno può vedere le registrazioni di un altro: restano sul telefono di chi le fa. GitHub, come ogni sito, vede che qualcuno ha aperto la pagina.

## Prima di mandarla

Provala una volta sul tuo telefono, e se puoi su uno dello stesso tipo di chi la riceverà: apri il link da WhatsApp, registra due frasi, riascoltale, mandale a te, e apri il file con il programma qui sotto. È la prova che da un computer non si può fare.

## Il messaggio

> Ciao! Mi aiuti a raccogliere un po' di ferrarese? In questa pagina ti compare una frase in italiano, e tu la dici in dialetto, come ti viene. Bastano pochi minuti e puoi fermarti quando vuoi.
>
> [indirizzo]
>
> Quando il telefono chiede il microfono, tocca «Consenti». Alla fine tocca il tasto verde «Manda con WhatsApp» e scegli il mio nome. Se qualcosa non va, chiamami.

Se il file torna solo dopo qualche giorno non è un problema, ma meglio non aspettare più di una settimana: Safari può cancellare i dati di una pagina che non si usa da sette giorni.

**Se la pagina non funziona**, si passa ai vocali: «Lascia stare la pagina. Ti scrivo una frase alla volta e tu mi rispondi con un vocale». Il primo vocale è il consenso: si leggono le scelte e la persona dice quali vuole.

## Quando torna il file

1. Salva il file `registrazioni-ferrarese-….txt` sul computer, **fuori dalle repository**. Se WhatsApp gli cambia nome non importa.
2. Aprilo dalla cartella di questa repo:

   ```bash
   python3 registrazioni/apri_registrazioni.py ~/Downloads/registrazioni-ferrarese-….txt
   ```

   Serve `ffmpeg` per avere gli mp3; senza, restano i formati del telefono.
3. Guarda la cartella nuova in `~/registrazioni-ferrarese/`. `LEGGIMI.txt` dice che cosa ha scelto la persona e che cosa manca; `audio/` ha un file per frase; `audio.jsonl` ha le righe nel formato del traduttore.
4. Riascolta `grezzi/consenso`: ci dev'essere la voce che dice di sì.
5. Due persone trascrivono, come nel [protocollo](PROTOCOLLO.md). Solo dopo, e solo se la persona l'ha scelto, le righe vanno in `dati/audio.jsonl` del traduttore. Se ci sono già brani, `--primo 14` fa partire i numeri da A0014.

Con i messaggi vocali: salvali in una cartella con il numero della frase come nome (`0.opus` è il consenso, `1.opus` la prima frase) e usa `--vocali`. Le opzioni sono in `python3 registrazioni/apri_registrazioni.py --help`.

**Se la persona cambia idea**, cancella la cartella, il file di partenza e il messaggio su WhatsApp, e togli le righe dal manifesto.

## Che cosa promette il consenso, e che cosa comporta

- **La voce non va a nessuna azienda**: è scritto nel consenso. Quindi gli audio non si caricano in una chat con un'IA, nemmeno per farli trascrivere. Tutto il lavoro sugli audio si fa sul proprio computer. WhatsApp serve solo a consegnare il file, ed è la persona a mandarlo.
- Nessun brano nasce pubblicabile: il programma scrive sempre `pubblicabile: false`.
- Il consenso della pagina vale come **verbale**. Se serve quello scritto, si fanno firmare i due fogli (`audio/modello-consenso.txt` del traduttore e [l'aggiunta](consenso-aggiunta.txt)) e si usa `--consenso-scritto`.
- Chi ha scelto «No» per il programma non entra in `misura_ascolto.py`: la scelta è nella nota di ogni riga.

## Che cosa è provato, e che cosa no

Provato in Chromium, con un microfono finto, a 360 e 390 px e con i caratteri raddoppiati: il giro intero, la riapertura del file, l'interruzione e la ripresa, il microfono negato o assente, la memoria piena, la pagina senza programmi. Si rifà con `prove/prova_pagina.js`.

**Da verificare su telefoni veri:**

- che WhatsApp accetti il file dal tasto di condivisione, su Android e su iPhone. È un `.txt` perché Chrome non lascia condividere `.json` e `.zip` (letto nel suo codice il 24/12/2026: al massimo 10 file e 50 MB). Se non lo accetta c'è «Manda in un altro modo»: si salva il file e si allega come documento;
- la registrazione e il riascolto con Safari, che usa un altro formato (`mp4`, da iOS 14.3);
- che cosa succede con una telefonata vera nel mezzo;
- come si apre `pagina.html` allegata, che cambia da telefono a telefono;
- che l'app di registrazione rimandi l'audio alla pagina: su iPhone può proporre un video, e la pagina lo rifiuta.

Il peso: una frase di cinque secondi sta sui 40-60 KB, tutte e 37 di solito sotto i 5 MB. Ogni registrazione si ferma da sola dopo un minuto.
