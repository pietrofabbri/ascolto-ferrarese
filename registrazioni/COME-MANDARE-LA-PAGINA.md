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

Il resto è già provato con dei simulatori (vedi in fondo). Con un telefono vero restano tre passi, meglio se dello stesso tipo di chi riceverà la pagina, e meglio ancora se una volta è un iPhone:

1. Apri il link da WhatsApp, registra due frasi e riascoltale.
2. Tocca «Manda con WhatsApp» e mandale a te.
3. Apri il file con il programma qui sotto e ascolta i due audio.

## Il messaggio

> Ciao! Mi aiuti a raccogliere un po' di ferrarese? In questa pagina ti compare una frase in italiano, e tu la dici in dialetto, come ti viene. Bastano pochi minuti e puoi fermarti quando vuoi.
>
> [indirizzo]
>
> Se la pagina dice che è aperta dentro un'altra app, aprila con Chrome o con Safari. Quando il telefono chiede il microfono, tocca «Consenti». Alla fine tocca il tasto verde «Manda con WhatsApp» e scegli il mio nome. Se qualcosa non va, chiamami.

Se il file torna solo dopo qualche giorno non è un problema, ma meglio non aspettare più di una settimana: Safari può cancellare i dati di una pagina che non si usa da sette giorni.

**Se la pagina non funziona**, si passa ai vocali: «Lascia stare la pagina. Ti scrivo una frase alla volta e tu mi rispondi con un vocale». Il primo vocale è il consenso: si leggono le scelte e la persona dice quali vuole.

## Quando torna il file

1. Salva il file `registrazioni-ferrarese-….txt` sul computer, **fuori dalle repository**. Se WhatsApp gli cambia nome non importa.
2. Aprilo dalla cartella di questa repo:

   ```bash
   python3 registrazioni/apri_registrazioni.py ~/Downloads/registrazioni-ferrarese-….txt
   ```

   Serve `ffmpeg` per avere gli mp3; senza, restano i formati del telefono.
   Se la persona l'ha mandato più volte, dai al programma tutti i file insieme: vale il più recente, che contiene anche le frasi di prima, e ti dice che cosa è cambiato. Se un audio è arrivato rotto, il programma si ferma e dice quale: fai rimandare il file, oppure apri gli altri con `--lascia-i-rovinati`.
3. Guarda la cartella nuova in `~/registrazioni-ferrarese/`. `LEGGIMI.txt` dice che cosa ha scelto la persona e che cosa manca, con gli audio da riascoltare per primi (quasi muti, troppo forti, interrotti); `audio/` ha un file per frase; `audio.jsonl` ha le righe nel formato del traduttore.
4. Riascolta `grezzi/consenso`: ci dev'essere la voce che dice di sì.
5. Due persone trascrivono, come nel [protocollo](PROTOCOLLO.md). Solo dopo, e solo se la persona l'ha scelto, le righe vanno in `dati/audio.jsonl` del traduttore. Se ci sono già brani, `--primo 14` fa partire i numeri da A0014.

Con i messaggi vocali: salvali in una cartella con il numero della frase come nome (`0.opus` è il consenso, `1.opus` la prima frase) e usa `--vocali`. Le opzioni sono in `python3 registrazioni/apri_registrazioni.py --help`.

**Se la persona cambia idea**, cancella la cartella, il file di partenza e il messaggio su WhatsApp, e togli le righe dal manifesto.

## Che cosa promette il consenso, e che cosa comporta

- **La voce va a Claude solo se la persona l'ha scelto** (deciso da Pietro il 24/12/2026). `LEGGIMI.txt` lo dice: se c'è la riga «NON si mandano a Claude», gli audio restano sul tuo computer. Vale anche per gli altri servizi: la scelta riguarda Claude e nessun altro.
- **Prima di mandare un audio a Claude** spegni nelle impostazioni della privacy del tuo account l'uso delle conversazioni per migliorare i modelli: il consenso promette che la voce non serve ad addestrare programmi. Manda il file nella chat, mai in una repository. Se la persona ci ripensa, cancella anche quella conversazione.
- **La voce artificiale è una domanda a parte** (deciso da Pietro il 25/12/2026): «Un programma può imparare la tua voce?», sì o no. Se è no, o se il file viene da una versione vecchia della pagina, `LEGGIMI.txt` dice che non si fa. Se è sì, vale solo per dire parole e frasi in ferrarese nel gioco e nel traduttore, con un programma che gira sul tuo computer, sempre con scritto «voce artificiale». Se la persona ci ripensa si cancella anche il modello, con tutto quello che ha detto.
- Nessun brano nasce pubblicabile: il programma scrive sempre `pubblicabile: false`.
- Il consenso della pagina vale come **verbale**. Se serve quello scritto, si fanno firmare i due fogli (`audio/modello-consenso.txt` del traduttore e [l'aggiunta](consenso-aggiunta.txt)) e si usa `--consenso-scritto`.
- Chi ha scelto «No» per il programma non entra in `misura_ascolto.py`: la scelta è nella nota di ogni riga.

## Che cosa è provato, e che cosa no

Provato il 25/12/2026 su un Android vero: link, microfono, 12 frasi, invio e riapertura del file, tutto a posto. Da quella prova è nata una correzione: la pagina ora chiede al telefono di non togliere il rumore, perché può mangiarsi le consonanti finali.

Provato il 24/12/2026 con dei simulatori, e a posto. La voce è sintetica: serve a muovere il microfono, non è ferrarese.

- **Microfono:** voce normale, quasi muta, bassa, troppo forte, con un rumore forte. La pagina avvisa e propone di rifarla.
- **Permesso:** negato, negato ancora, poi concesso; e la domanda che non compare mai.
- **Tutte le 61 registrazioni** (12 frasi, 12 parole ognuna con la sua frase, 25 modi di dire), su un finto Android (webm) e un finto iPhone (mp4): ogni audio torna sotto la sua frase, identico byte per byte. Anche con una frase rifatta, saltata, o saltata e poi ripresa.
- **Interruzioni:** telefonata (pagina nascosta, microfono che tace o che viene tolto), pagina ricaricata o aperta due volte, memoria piena, un audio perso dal telefono, tocchi doppi.
- **Invio:** condivisione assente, annullata, rifiutata o senza risposta.
- **Come si apre:** indirizzo `https`, `http`, file, allegato in un'area chiusa come il `content://` di Android, dentro un'altra app.
- **Lettura:** 320, 360 e 390 px, anche con i caratteri raddoppiati; contrasto e nomi dei tasti per il lettore di schermo, con axe-core.
- **Il motore di Safari**, nella sua versione per Linux (WebKitGTK), con un registratore finto. Non è un iPhone.

Si rifà così (servono Playwright con Chromium, `ffmpeg`, `espeak-ng`, `webkit2gtk-driver`):

```bash
NODE_PATH=$(npm root -g) node prove/prova_pagina.js
NODE_PATH=$(npm root -g) node prove/prova_telefono.js
xvfb-run -a python3 prove/prova_webkit.py
```

**Da verificare su telefoni veri** (nessun simulatore ci arriva):

- che WhatsApp accetti il file dal tasto di condivisione, su Android e su iPhone. È un `.txt` perché Chrome non lascia condividere `.json` e `.zip` (letto nel suo codice il 24/12/2026: al massimo 10 file e 50 MB). Se non lo accetta c'è «Manda in un altro modo»: si salva il file e si allega come documento;
- la registrazione e il riascolto con il Safari di un iPhone (`mp4`, da iOS 14.3);
- una telefonata vera nel mezzo;
- come si apre `pagina.html` allegata, che cambia da telefono a telefono;
- che l'app di registrazione rimandi l'audio alla pagina: su iPhone può proporre un video, e la pagina lo rifiuta.

**Il peso.** Misurato: circa 10 KB per ogni secondo registrato. Tutte e 61, a cinque secondi l'una, stanno sui 2 MB; il file più grande che la pagina prepara è di circa 40 MB. WhatsApp accetta file fino a 2 GB ([annuncio ufficiale, maggio 2022](https://blog.whatsapp.com/reactions-2gb-file-sharing-512-groups); prima il limite era 100 MB). Un iPhone può registrare un po' più pesante. Ogni registrazione si ferma da sola dopo un minuto.
