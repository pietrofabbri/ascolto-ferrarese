---
titolo: Ascolto ferrarese
versione: 0.3
data: 2026-11-20
autore: progetto «I cinque duchi»
---

> **Per riprendere il lavoro da una chat nuova o da un'altra IA**: `RIPARTIRE.md`
> nel repository fratello `pietrofabbri/traduttore-ferrarese` (stato dei due
> progetti, cose in attesa, come si lavora). Qui il patto e' alla 0.60 del
> fratello (file `FRATELLO`).

# Ascolto ferrarese

Un sistema che **capisce** il ferrarese parlato. Non esiste ancora, e questo
repository dice perché non può esistere ancora, cosa manca, e cosa si può
cominciare a costruire **oggi** senza avere ancora quei pezzi.

Repository fratello di [`traduttore-ferrarese`](https://github.com/pietrofabbri/traduttore-ferrarese), che
traduce fra italiano e ferrarese scritto. Qui si ragiona sul ferrarese **detto**.

## La risposta corta, prima di tutto

**Non c'è audio ferrarese.** Nel repository del traduttore,
`dati/audio.jsonl` è vuoto, ed è vuoto per una decisione dichiarata: quel
file elenca le persone che hanno parlato e che cosa hanno detto, e nessuna ha
ancora parlato.

Questo cambia l'ordine delle cose. Un modello acustico generico — Whisper o
qualunque altro — non impara una lingua da zero: riconosce quella che ha già
sentito. Il ferrarese non c'è nei suoi dati di addestramento, quindi su una
frase ferrarese produrrà qualcosa che **sembra** italiano, con parole italiane
al posto giusto e il ritmo sbagliato. Non fallirà: **farà finta**, e quella è
la parte pericolosa.

Quindi la prima cosa da costruire non è il modello. È la misura.

## Come dovrebbe essere fatto, e perché in quest'ordine

```
microfono
   │
   ├─ (1) modello acustico ──► suono approssimativo, con i tempi
   │        ↑ non conosce il ferrarese: è un generico, e va detto
   │
   ├─ (2) VINCOLO DI LESSICO ──► la parola ferrarese che meglio ci sta
   │        ↑ qui sta tutto il ferrarese: è nostro, non del modello
   │
   ├─ (3) ASTENSIONE ──► «non l'ho capito», quando il passo 2 è debole
   │
   └─ (4) il motore del traduttore ──► italiano
```

Il punto che regge tutto: **il modello non sa niente di ferrarese, e non deve
saperlo.** Il passo 2 è l'unico che ha bisogno di conoscere il dialetto, e quel
passo è interamente nostro — è il glossario, sono le regole di scrittura, sono
i proverbi. Un modello fine-tuned su poche ore di ferrarese rischierebbe di
diventare *peggiore* di un modello generico vincolato, perché avrebbe visto
troppo poco per generalizzare e avrebbe imparato il modo di parlare di chi ha
registrato per primo.

Il passo 3 non è un dettaglio. Una lingua che ha perso metà del suo lessico
non può essere ricostruita a mano da una macchina che indovina: quello che
produce è **ferrarese inventato**, cioè l'illusione più dannosa che si possa
fare a un dialetto. Meglio una frase con tre parole fuori e un «non l'ho
capito» che una frase intera, per metà giusta e per metà inventata, che
nessuno ha detto e che suona come se l'avesse detto.

## Il primo passo, fatto: il cammino inverso è misurabile

Perché il passo 2 funzioni serve una mappa **dal suono alla nostra grafia**.
Non è il rovescio di quella che già esiste: quella (nel traduttore, modulo
`legge`) va dalla grafia al suono, e la si usa per far suonare le parole. Qui
serve l'altro verso, e per costruirlo ho fatto la misura più onesta
possibile senza audio e senza modelli.

`prove/roundtrip.py` prende le 28 trascrizioni del traduttore, le fa
andare suono → grafia → suono, e conta quante sopravvivono.

```
trascrizioni considerate        28
suono conservato               27
suono perso                    0
non scrivibili                 1
copertura del suono            96%
```

Il 96% è un **tetto**, non una promessa: è la migliore precisione che il
nostro sistema di scrittura permette, prima ancora di sapere se il modello
acustico funziona. Se il numero fosse basso, il primo problema non sarebbe il
modello: sarebbe che non sappiamo scrivere il ferrarese che ascoltiamo, e
quello va risolto prima di comprare qualunque macchina.

**Il limite della misura, dichiarato.** Le 28 trascrizioni del fratello sono
tutte `attendibilita: I`: sono una **lettura della grafia**, non un ascolto. Il
viaggio di andata e ritorno quindi misura se le regole di scrittura si
invertono, non se il ferrarese **parlato** si lascia scrivere. Su 28 parole su
19075, e senza un solo suono di una persona, il 96% dice che la mappa e'
coerente con se stessa; quanto sia vicina alla lingua detta lo dira' il primo
brano registrato.

L'unico caso non scrivibile è dichiarato, non risolto: `/ɲ/` davanti a
consonante (`magnàr` = /maˈɲnar/) non è prodotto da nessuna grafia che il
progetto conosca. Il modulo si ferma e lo dice.

## Che cosa ha già trovato la misura

Costruendo il cammino inverso sono usciti due difetti **veri** nel motore del
traduttore, che stava in guardia da una versione:

- **`nag` leggeva `/nadʒ/` e `mang` `/mandʒ/`**, perché in Python la stringa
  vuota è sottostringa di qualunque stringa: `"" in "eie"` è vero, e ogni `c`
  o `g` finale di parola diventava affricata.
- **`gì` leggeva `/g/` invece di `/dʒ/`**, perché la lista delle vocali
  anteriori era la stringa `"eieèi"` e mancavano `ì` e `í`.

Entrambi corretti e coperti da test. Nessuno dei due si sarebbe trovato
leggendo il codice: sono usciti facendo una misura che non esisteva.

## Il patto con il fratello, dichiarato

Fra i due repository c'è un legame, e fino a poco fa era scritto in una riga
di un commento e in un passo del workflow: si clona `traduttore-ferrarese` e se
ne leggono `dati/fonetica.jsonl` e il modulo `legge`. Un patto non scritto
invecchia in silenzio — il fratello aggiunge un file, questo repository
continua a passarlo come se non ci fosse, e nessuno se ne accorge fino a una
misura che si comporta in modo inspiegabile.

Ora il patto è in [`prove/controlla_accoppiamento.py`](prove/controlla_accoppiamento.py),
e ha tre parti:

1. **i file che questo repository legge**, dichiarati con **quante righe**
   devono contenere. Se il numero cambia è un errore, e il messaggio dice quale
   dichiarazione aggiornare: è la stessa regola del tetto del 96%, e vale per
   gli stessi motivi;
2. **i file di codice** di cui il patto dipende (`legge`), perché senza la
   regola di scrittura la misura del cammino inverso non ha niente da percorrere;
3. **il materiale** del passo (2), misurato e dichiarato.

## Il materiale del vincolo di lessico, misurato

Il passo (2) sceglie **una parola** per un suono ipotizzato, quindi il numero
che conta non è quante voci ha il glossario ma quante sono **parole singole**:

```
parole singole nel glossario   17152   il materiale del passo (2)
locuzioni nel glossario         1923   utili al modello, non al vincolo
coppie (frasi intere)             58
proverbi                          28   27 chiavi italiane distinte
chiavi con piu' di una resa        1   casi in cui non si puo' scegliere senza dirlo
```

Le **1923 locuzioni** sono contate separate per una ragione precisa: sono
sequenze, non scelte. Se il vincolo ne risponde una a un suono, non sceglie una
parola — **si inventa una frase**, che è la cosa che questo repository esiste
per non fare. Contate insieme alle altre, il vincolo sembrerebbe avere 19075
scelte quando ne ha 17152.

**Quello che questa misura non vede ancora.** L'ambiguita' e' contata solo fra le
frasi intere. Nel glossario c'e' un'ambiguita' molto piu' grande, e per il passo
(2) e' quella che conta. Dalla 0.42 il fratello legge tutto in **una grafia
sola**, all'italiana (le voci di Bigoni si convertono alla lettura con
`sorgenti/traduttore/grafia.py`, e il file resta come la fonte lo scrive:
questo repository legge il file, quindi la grafia di Bigoni, e il passo (2)
dovra' passare dalla stessa conversione). Anche dopo la conversione **1638
lemmi italiani** hanno piu' di una forma ferrarese secondo la fonte
(*ragione* → `ragion` e `rason`): per lo piu' varianti vere, e proprio il caso
in cui il vincolo deve astenersi o dichiarare la scelta. Misurato il
2026-11-20 sul fratello alla 0.56 (non rimisurato alla 0.60: le due voci nuove
sono del centrale, vedi sotto).

**Le varieta', dalla 0.59 del fratello.** Il glossario ha voci di varieta'
diverse (`cittadino`, `centrale`, ...; campo `varieta`), e il traduttore
dall'italiano usa solo il cittadino (`glossario.VARIETA_DEL_TRADUTTORE`). Il
vincolo di lessico dovra' fare la stessa scelta, o dichiarare la varieta' di
chi parla: un suono di Villanova di Denore non si confronta con le parole di
Ferrara dentro le mura come se fossero la stessa lingua. Le due voci arrivate
fra la 0.56 e la 0.60 (`zena`, `dman`) sono del centrale. Il patto e' allineato
al fratello alla 0.60 il 2026-12-09.

**Il caso ambiguo, dichiarato per intero.** `P0002` e `P0003` hanno lo stesso
italiano e due ferraresi diversi: sono due rese della stessa voce del Ferri, e
non sono un errore. Ma chi deve scegliere **non può farlo senza dirlo**, e
questa è la prima volta che il progetto misura uno schieramento di questo
genere. Il sistema che verrà costruito dovrà elencare le due e non scegliere:
è il caso in cui l'astensione è l'esito giusto.

## Cosa serve davvero, in ordine

1. **Un protocollo di registrazione.** Poche decine di minuti di parlante
   ferrarese, con consenso scritto, e la trascrizione fatta da due persone.
   Niente di tutto questo lo fa un programma: è la parte lenta, ed è la parte
   che rende vero il resto.
   Non serve un corpus: serve una **riga di base** e una misura di errore.
   Senza questo, tutto il resto è un paragone senza metro.
2. **Il piccolo set di valutazione.** Frasi brevi, con la risposta che si
   aspetta. È l'unico modo per sapere se «capisce» è una parola o una
   speranza.
3. **Solo dopo, il modello.** E a quel punto si valuta se il vincolo di
   lessico batte il modello generico da solo: se non lo batte, il passo 2 non
   serve e l'hanno fatta lunga per niente.

## Come si prova, e come si verifica da soli

```bash
# i test del modulo
python3 prove/test_rinomina.py

# la misura: 28 trascrizioni fanno il viaggio di andata e ritorno
PYTHONPATH=sorgenti python3 prove/roundtrip.py

# i blocchi di codice dentro il workflow sono Python valido
python3 prove/controlla_yaml.py

# i test del patto fra i due repository
python3 prove/test_accoppiamento.py

# il patto, e la misura del materiale del vincolo di lessico
python3 prove/controlla_accoppiamento.py
```

La misura ha bisogno del repository fratello accanto a questo, che su GitHub non
c'e': in locale i due directory devono stare uno di fianco all'altro, e nella CI
il workflow lo clona **al commit scritto in `FRATELLO`**, non all'ultimo di
`main`. Cosi' una modifica ai dati del fratello non rompe questa CI per caso:
aggiornare il patto e' una scelta, e si fa cambiando quella riga insieme ai
numeri di `PATTO` e di questo README. Senza il fratello lo script **dice che non lo trova** e non
finge di aver misurato.

Il workflow non si limita a far passare i test: **controlla che la copertura non
scenda sotto il 90%**. Quel numero e' un tetto dichiarato, e un tetto che si
abbassa in silenzio non e' piu' un tetto. Lo stesso vale per il **patto con il
fratello**: se i dati che questo repository legge cambiano numero, la build
fallisce e il messaggio dice quale dichiarazione aggiornare nello stesso
commit. Due repository che si passano dei dati senza un patto scritto divergono
prima o poi, e divergono in silenzio.

## Regole, ereditate dal progetto

Nessuna risposta senza fonte. Nessun vuoto riempito a caso. I controlli
segnalano, non correggono. Nessun dato di studente. Nessuna rete a runtime.
Codice MIT, dati con licenza dichiarata per voce.

La regola che qui pesa di più è l'ultima dell'elenco di `AGENTS.md`: **chi non
sa, dice che non sa.** Un sistema che ascolta il ferrarese e non ammette di non
capire è peggio di un sistema che non esiste, perché chi lo usa non ha più il
modo di accorgersene.

## Cosa c'è dentro

- `sorgenti/ascolto/rinomina.py` — il cammino dal suono alla grafia, che
  dichiara i dubbi invece di sciogliere le ambiguità a caso.
- `prove/roundtrip.py` — la misura. È la parte che rende tutto il resto
  verificabile.
- `prove/test_rinomina.py` — i test del modulo.
- `prove/controlla_accoppiamento.py` — il patto con il fratello: quali file
  questo repository legge, quante righe devono avere, e quanto materiale ha il
  vincolo di lessico.
- `prove/test_accoppiamento.py` — i test del patto.

Nessuna dipendenza, nessuna rete, nessun modello: qui si ragiona sulla scrittura.