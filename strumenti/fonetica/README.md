# L'orecchio fonetico

Da una registrazione di una voce umana all'alfabeto fonetico internazionale (IPA), e da lì alla parola ferrarese. È il passo (1) del [README](../../README.md), con il collegamento al passo (2).

Il modello acustico è di altri, `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (licenza Apache 2.0), e **non ha mai sentito il ferrarese**. È stato scelto fra cinque con una misura: vedi [MISURE.md](MISURE.md). Quello che esce è un'ipotesi da far controllare a chi parla.

## Installazione, una volta sola

Servono Python 3.10 o più recente, `ffmpeg` e il repository `traduttore-ferrarese` accanto a questo.

```bash
python3 -m venv ~/orecchio
~/orecchio/bin/pip install -r strumenti/fonetica/requisiti.txt
~/orecchio/bin/python strumenti/fonetica/trascrivi.py --scarica
```

L'ultima riga scarica il modello (1,2 GB). Da lì in poi il programma non usa la rete, e **l'audio non lascia il computer**.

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

```
bianch.wav
  sentito      [bjank]
  da guardare  n (44%)
  si legge     /biank/   (biànch)
  letture      /biank/ 100%
```

- **sentito**: l'IPA come l'ha scritta il modello, senza correzioni.
- **da guardare**: i suoni meno sicuri.
- **diverso**: dove si sente un suono che la grafia non dice.
- **letture**: fra le pronunce che la grafia permette, quale va meglio con l'audio. Riguarda `s` e `z`, il dubbio della regola 6 di `dati/fonetica.jsonl` del traduttore.
- **parola**: se non si è detto quale fosse, la parola del glossario, oppure «non l'ho capita».

## Di che cosa non fidarsi

- **Vocali aperte e chiuse** (/e/ o /ɛ/, /o/ o /ɔ/): ne indovina circa due su tre. Il segno che scrive non prova niente.
- **/dz/**: la scambia quasi sempre per /z/.
- **La `r` e la `n` in fondo alla parola**: sulle voci di Parma spesso le perde. Se mancano, non vuol dire che non siano state dette.
- **L'accento**: il modello non lo segna.

## Come è fatto

- `sorgenti/ascolto/udito.py`: la parte senza modelli, con i test in `prove/test_udito.py`. Nessuna dipendenza.
- `modello.py`: il modello acustico. È l'unico file che ha bisogno di librerie esterne.
- `trascrivi.py`: il programma.
- `misura_modello.py`: le misure.
