# L'orecchio fonetico

Da una registrazione di una voce umana all'alfabeto fonetico internazionale (IPA), e da lì alla parola ferrarese. È il passo (1) del [README](../../README.md), con il collegamento al passo (2).

I modelli acustici sono due e decidono insieme: `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (licenza Apache 2.0) e, con meno peso, [MultIPA](https://github.com/ctaguchi/multipa) (codice MIT; per i pesi la licenza non è dichiarata). Sono di altri e **non hanno mai sentito il ferrarese**. La coppia è stata scelta con una misura: vedi [MISURE.md](MISURE.md). Quello che esce è un'ipotesi da far controllare a chi parla.

## Installazione, una volta sola

Servono Python 3.10 o più recente, `ffmpeg` e il repository `traduttore-ferrarese` accanto a questo.

```bash
python3 -m venv ~/orecchio
~/orecchio/bin/pip install -r strumenti/fonetica/requisiti.txt
~/orecchio/bin/python strumenti/fonetica/trascrivi.py --scarica
```

L'ultima riga scarica i modelli (circa 2,5 GB). Da lì in poi il programma non usa la rete, e **l'audio non lascia il computer**.

## Uso

```bash
O="$HOME/orecchio/bin/python strumenti/fonetica/trascrivi.py"
$O parola.m4a                      # che cosa si sente, e che parola sembra
$O casa.m4a --parola casa          # quello che si legge contro quello che si sente
$O --elenco CARTELLA/voci.jsonl    # tutte le voci arrivate dal sito
$O --elenco CARTELLA/voci.jsonl --json > CARTELLA/sentito.jsonl
```

`CARTELLA/voci.jsonl` lo scrive `sito/porta_al_traduttore.py`. Le registrazioni e i risultati restano fuori dai repository, come dice `AGENTS.md`.

## Che cosa dice

- **sentito**: l'IPA su cui i due modelli si mettono meglio d'accordo, senza correzioni. Accanto c'è scritto se ci erano arrivati tutti e due da soli: succede in tre casi su dieci, e allora la parola è tutta giusta sette volte su dieci, contro meno di una su due in generale.
- **diverso**: dove si sente un suono che la grafia non dice.
- **lettura**: per ogni `s` e `z` della parola, quale suono va meglio con l'audio. È il dubbio della regola 6 di `dati/fonetica.jsonl` del traduttore.
- **parola**: se non si è detto quale fosse, la parola del glossario, oppure «non l'ho capita».
- **dubbio**: che cosa ricontrollare. «Forse è stato detto altro» vuol dire che l'audio è lontano dalla parola scritta: capita anche con una parola su dodici fra quelle dette bene, quindi va riascoltata e non scartata.

## Di che cosa non fidarsi

- **Vocali aperte** (/ɛ/, /ɔ/): le scrive quasi sempre chiuse. Il segno che scrive non prova niente.
- **/dz/**: la scambia quasi sempre per /z/.
- **La `r` e la `n` in fondo alla parola**: sulle voci di Parma ne perde due su tre, e il secondo modello non le ha recuperate. Se mancano, non vuol dire che non siano state dette.
- **L'accento**: i modelli non lo segnano.

## Come è fatto

- `sorgenti/ascolto/udito.py`: la parte senza modelli, con i test in `prove/test_udito.py`. Nessuna dipendenza.
- `modello.py`: i modelli acustici. È l'unico file che ha bisogno di librerie esterne.
- `trascrivi.py`: il programma.
- `misura_modello.py`: le misure.
