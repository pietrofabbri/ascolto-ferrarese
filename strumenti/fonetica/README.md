# L'orecchio fonetico

Da una registrazione di una voce umana all'alfabeto fonetico internazionale (IPA), e da lì alla parola ferrarese. È il passo (1) del [README](../../README.md), con il collegamento al passo (2).

I modelli acustici sono tre e decidono insieme:

- `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (Apache 2.0), che conta di più;
- [`Cnam-LMSSC/wav2vec2-italian-phonemizer`](https://huggingface.co/Cnam-LMSSC/wav2vec2-italian-phonemizer) (MIT), che conosce solo l'italiano;
- [MultIPA](https://github.com/ctaguchi/multipa) (codice MIT; per i pesi la licenza non è dichiarata), che conta di meno.

Sono di altri e **nessuno dei tre ha studiato il ferrarese**. Su voci vere della provincia di Ferrara sbagliano insieme circa 9 suoni su 100.

Ce n'è un quarto che l'ha studiato: è il primo, rifinito su voci ferraresi e vicine con l'ok di chi le ha raccolte. Ne sbaglia **meno di 6 su 100**, e sente bene la `r` in fondo e la `z` fra i denti. **Non è in questo repository e non va pubblicato**: sta in `~/orecchio/ferrarese` sul computer dove è stato addestrato (o nella cartella scritta in `ORECCHIO_FERRARESE`). Se c'è, il programma lo usa da solo insieme al primo; se non c'è, usa i tre.

Numeri e limiti: [MISURE.md](MISURE.md). A chi somiglia il ferrarese, e che cosa c'è in rete: [VARIETA.md](VARIETA.md). Quello che esce è un'ipotesi da far controllare a chi parla.

## Installazione, una volta sola

Servono Python 3.10 o più recente, `ffmpeg` e il repository `traduttore-ferrarese` accanto a questo.

```bash
python3 -m venv ~/orecchio
~/orecchio/bin/pip install -r strumenti/fonetica/requisiti.txt
~/orecchio/bin/python strumenti/fonetica/trascrivi.py --scarica
```

L'ultima riga scarica i modelli (circa 3 GB). Da lì in poi il programma non usa la rete, e **l'audio non lascia il computer**.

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

- **sentito**: l'IPA su cui i modelli si mettono meglio d'accordo. Accanto c'è scritto se i due principali ci erano arrivati da soli: succede una volta su quattro (quasi una su due con il modello ferrarese), e allora la parola è tutta giusta più di otto volte su dieci.
- **diverso**: dove si sente un suono che la grafia non dice.
- **lettura**: per ogni `s` e `z` della parola, quale suono va meglio con l'audio. È il dubbio della regola 6 di `dati/fonetica.jsonl` del traduttore.
- **parola**: se non si è detto quale fosse, la parola del glossario, oppure «non l'ho capita».
- **dubbio**: che cosa ricontrollare. «Forse è stato detto altro» vuol dire che l'audio è lontano dalla parola scritta: capita anche con una parola su dodici fra quelle dette bene, quindi va riascoltata e non scartata.

## Di che cosa non fidarsi

È l'elenco per i tre modelli. Con quello ferrarese migliorano `z` fra i denti e `r` in fondo; restano incerte la `è` aperta e le parole dette da sole.

- **Vocali aperte e chiuse**: `o` aperta o chiusa è giusta quasi nove volte su dieci, `e` meno di otto, e la `è` aperta spesso le sfugge. È un indizio, non una prova.
- **/ʃ/**: di solito è la `s` ferrarese, che è arretrata. Per cercare la parola valgono uguale.
- **La `z` fra i denti**: due volte su tre la scambia per una /s/. Su una `z` scritta il programma chiede di ascoltare.
- **/dz/**: la scambia quasi sempre per /z/.
- **La `r` e la `n` in fondo alla parola**: dentro una frase le sente quasi nove volte su dieci. In una parola detta da sola può andare peggio: sulle 12 voci di Parma ne perde otto.
- **Parole brevi**: sotto i quattro suoni il glossario ha troppe parole simili.
- **L'accento**: i modelli non lo segnano.

## Come è fatto

- `sorgenti/ascolto/udito.py`: la parte senza modelli, con i test in `prove/test_udito.py`. Nessuna dipendenza.
- `modello.py`: i modelli acustici. È l'unico file che ha bisogno di librerie esterne.
- `trascrivi.py`: il programma.
- `misura_modello.py`: le misure.
