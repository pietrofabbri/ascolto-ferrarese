---
titolo: Ascolto ferrarese
versione: 0.8.1
data: 2027-01-02
autore: progetto «I cinque duchi»
---

> **Per riprendere il lavoro da una chat nuova o da un'altra IA**: `RIPARTIRE.md`
> nel repository fratello `pietrofabbri/traduttore-ferrarese` (stato dei due
> progetti, cose in attesa, come si lavora). Qui il patto e' alla 0.68 del
> fratello (file `FRATELLO`).

# Ascolto ferrarese

> **Il sito per raccogliere il ferrarese** (0.6): scrivere, correggere e
> pronunciare dal telefono, con le risposte che arrivano da sole. È in
> [`sito/`](sito/README.md).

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

**Dal 2026-12-27 il passo (1) c'è**: [`strumenti/fonetica/`](strumenti/fonetica/README.md)
trascrive una voce in alfabeto fonetico, sul computer di chi registra. Su sedici
voci vere della provincia di Ferrara sbaglia circa 10 suoni su cento, e fra le
parole che stanno nel glossario ne riconosce circa sette su dieci:
[`MISURE.md`](strumenti/fonetica/MISURE.md). A quali parlate somiglia il ferrarese:
[`VARIETA.md`](strumenti/fonetica/VARIETA.md).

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
2. **i file senza conteggio** di cui il patto dipende (`legge`, `grafia` e
   `grammatica.json`), perché senza la regola di scrittura la misura del
   cammino inverso non ha niente da percorrere;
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
questo repository legge il file, quindi la grafia di Bigoni, e il vincolo
passa dalla stessa conversione). Anche dopo la conversione **1638
lemmi italiani** hanno piu' di una forma ferrarese secondo la fonte
(*ragione* → `ragion` e `rason`): per lo piu' varianti vere, e proprio il caso
in cui il vincolo deve astenersi o dichiarare la scelta. Misurato il
2026-11-20 sul fratello alla 0.56 (non rimisurato: da allora il
glossario ha solo due voci in piu', del centrale, vedi sotto).

**Le varieta', dalla 0.59 del fratello.** Il glossario ha voci di varieta'
diverse (`cittadino`, `centrale`, ...; campo `varieta`), e il traduttore
dall'italiano usa solo il cittadino (`glossario.VARIETA_DEL_TRADUTTORE`). Il
vincolo di lessico fa la stessa scelta: un suono di Villanova di Denore non si
confronta con le parole di Ferrara dentro le mura come se fossero la stessa lingua. Le due voci arrivate
fra la 0.56 e la 0.60 (`zena`, `dman`) sono del centrale. Dal 2027-01-02 il patto e'
allineato al fratello alla 0.68. Rispetto alla 0.65 cambia una cosa sola: `legge`
ora legge dolce la `c` in fondo alla parola, come faceva gia' questo lessico.

**Il caso ambiguo, dichiarato per intero.** `P0002` e `P0003` hanno lo stesso
italiano e due ferraresi diversi: sono due rese della stessa voce del Ferri, e
non sono un errore. Ma chi deve scegliere **non può farlo senza dirlo**, e
questa è la prima volta che il progetto misura uno schieramento di questo
genere. Il sistema che verrà costruito dovrà elencare le due e non scegliere:
è il caso in cui l'astensione è l'esito giusto.

## Il vincolo di lessico, in una prima forma misurabile

I passi (2) e (3) esistono in forma minima: `sorgenti/ascolto/vincolo.py`
riceve un suono, cerca le parole che ne distano al massimo **uno**, e risponde
solo se la più vicina è una sola. Altrimenti si astiene, e dice se perché è
lontano o perché è ambiguo.

`prove/misura_vincolo.py` chiede quanto può reggere, prima di avere un audio:

```
il lessico                    16881 forme scritte, 14810 suoni diversi
copertura delle frasi vere    320 parole su 385 (83%)

SIMULAZIONE su 2000 parole del lessico, soglia 1
                                      giuste  astenute  sbagliate
un suono sbagliato                       67%       30%         3%
  parole di 2-4 suoni                    22%       64%        15%
  parole di 7 o piu' suoni               86%       13%         1%
due suoni sbagliati                       8%       84%         8%
parola che il lessico non ha               -       78%        22%

SIMULAZIONE sulle 340 parole delle frasi vere, un suono sbagliato, soglia 1
lessico                          suoni  copertura  giuste  astenute  sbagliate
solo le voci                     14507        79%     17%       63%        20%
+ parole dalle locuzioni         14583        80%     17%       63%        20%
+ femminili comuni (di norma)    14810        81%     18%       63%        19%
+ femminili e plurali            18452        82%     16%       63%        22%
+ femminili, plurali e verbi     52725        82%     15%       63%        23%
di norma, la piu' comune 100x    14810        81%     26%       51%        23%
di norma, la piu' comune 10x     14810        81%     30%       44%        26%
di norma, la piu' comune 2x      14810        81%     36%       29%        36%
```

(La prima copertura conta le parole intere, `n'agh` compresa; la seconda
toglie i pezzi elisi e quello che non si legge.)

**È una simulazione**: gli errori sono fabbricati a caso, e un modello vero
sbaglierà in un altro modo. I numeri dicono quanto è fitto il lessico, non
quanto il sistema capisce. Con altri due semi la seconda tabella si sposta al
massimo di due punti.

Che cosa se ne ricava:

1. **Una parola alla volta non basta.** Sulle parole delle frasi vere, un solo
   suono sbagliato e il vincolo ne ritrova meno di una su cinque. Sono parole
   corte (260 su 385 hanno al massimo quattro suoni), e di solito le
   candidate vicine sono quattro o cinque. Il 67% della prima tabella è più alto perché
   il lessico è fatto di parole più lunghe di quelle che si usano.
2. **Allargare il lessico a tappeto non aiuta.** Ricavare plurali e verbi con
   le regole lo porta a più del triplo, guadagna un punto di copertura e fa
   sbagliare di più, perché ogni forma in più è una vicina in più. Restano
   fuori. Conviene aggiungere solo parole comuni: è il punto 6.
3. **I femminili comuni sì** (`bruta`, `tuta`): 229 suoni in più, due punti di
   copertura e nessun costo misurabile. La regola (maschile più `a`) non è
   dichiarata da nessuna fonte letta qui: torna in 125 confronti su 187 con il
   glossario, e gli altri sono in parte parole diverse o errori di scansione.
   Un parlante ne ha giudicate 40 (`prove/giudizi_femminili.jsonl`): 37 vanno
   bene, tre no (`vècia`, `èlta` e `sarà` al posto di `vèca`, `àlta` e
   `ciusa`). Quelle confermate valgono come attestate. Erano aggettivi e nomi
   scelti fra i più chiari: fra le altre ce n'è di sbagliate di sicuro, come
   `òra` ricavato da `òr` (oro).
   Le forme sono segnate `derivata`, e il vincolo lo dice quando ne usa una.
4. **Scegliere la parola più comune è una scommessa.** Raddoppia le giuste
   (36%) ma porta le sbagliate al 35%. Resta spento. Anche nel caso prudente
   (cento volte più comune) la frequenza è quella dell'italiano dei
   sottotitoli, perché quella del ferrarese non l'ha contata nessuno.
5. **Quando la parola manca, una volta su quattro il vincolo fa finta.** È
   l'errore che questo repository esiste per evitare, e la soglia da sola non
   lo toglie.
6. **Le parole dentro le locuzioni sì** (0.8.1). `tutt`, `sempar`, `drè`, `zò`,
   `om`, `prèda` stavano nelle locuzioni del glossario ma non avevano una voce, e
   il vincolo non le conosceva. Ora entrano quelle che almeno due locuzioni
   diverse scrivono e che non sono anche parole italiane (la scansione del
   Ferri lascia pezzi di definizione; qualcuno, come `fanciullo`, passa lo
   stesso). Sono 197 forme. Con venti semi, sulle frasi vere:

   ```
                                         giuste  astenute  sbagliate
   ogni parola detta bene      prima      80.6%     17.9%       1.5%
                               ora        81.5%     17.4%       1.2%
   un errore in una su tre     prima      59.4%     33.3%       7.4%
                               ora        60.0%     32.8%       7.2%
   un errore in ogni parola    prima      17.7%     63.3%      19.0%
                               ora        17.8%     63.1%      19.2%
   ```

   Il guadagno è piccolo, e sta dove il modello sente bene quasi tutto. Le
   locuzioni che ripetono un pezzo delle frasi vere non contano, in questa misura.

Quindi il passo da provare fra il vincolo e la traduzione è il **contesto**: le
parole vicine nella frase. L'esito è nella sezione «Il contesto della frase».

La soglia è 1 per prudenza. Con 2 si recuperano molte più parole quando gli
errori sono due (43% invece di 7%), ma si fa finta più spesso quando la parola
manca (28% invece di 22%). Si decide con il primo audio.

**La `c` in fondo.** `legge` la leggeva dura; il parlante dice che in `vèc` è
dolce, e la conversione da Bigoni la scrive così (la dura è `ch`, `biànch`).
Il lessico segue il parlante, e dalla 0.66 anche `legge`.

**La `qu`.** `legge`, nel fratello, non dà un suono alle forme con la `q`
(`quel`, `quàdar`), perché la sua fonte non ne parla. La conversione da Bigoni
del fratello invece la legge /kw/, e il lessico usa quella regola. Dalla 0.8.1
la `c` che la precede resta dura (`acquavita`): prima si leggeva come una `c` in
fondo alla parola.

## Il contesto della frase: provato, e non ripaga

`sorgenti/ascolto/contesto.py` riceve la frase intera. Dove il vincolo è
ambiguo, e solo lì, sceglie la candidata che sta meglio con le parole accanto,
se ne è abbastanza sicuro. **Resta spento**: `Lessico.ascolta` non lo usa.

I dati sono tenuti separati:

- **per imparare**, 2203 locuzioni del glossario del fratello (6352 parole).
  Sono titoli di dizionario letti con l'OCR, non frasi: è tutto il ferrarese di
  fila che i dati attivi del fratello contengono, oltre alle frasi vere;
- **per misurare**, le 80 frasi vere del cittadino (coppie e proverbi, 340
  parole). Non insegnano e non scelgono niente. Diciotto locuzioni che ne
  ripetevano un pezzo sono state tolte;
- **per scegliere le soglie**, solo le locuzioni, divise in cinque parti:
  si impara da quattro e si prova sulla quinta. La regola era scritta prima:
  almeno nove risposte aggiunte su dieci devono essere giuste.

`prove/misura_contesto.py` confronta tre cose: il vincolo da solo, il vincolo
che nel dubbio sceglie la parola più comune **nelle locuzioni** (sola
frequenza, senza guardare accanto), e il contesto vero.

```
                                  giuste  astenute  sbagliate   risposte aggiunte
SIMULAZIONE, un suono sbagliato in ogni parola
senza contesto                       18%       63%        19%
sola frequenza, sicurezza 0.9        22%       58%        20%   135 giuste,  11 sbagliate
contesto, sicurezza 0.95             24%       54%        22%   223 giuste,  87 sbagliate

SIMULAZIONE, un suono sbagliato in una parola su tre
senza contesto                       60%       33%         7%
sola frequenza, sicurezza 0.9        61%       32%         7%    42 giuste,   4 sbagliate
contesto, sicurezza 0.95             62%       29%         9%    79 giuste,  69 sbagliate
```

(Ogni frase è sbagliata dieci volte, quindi le parole provate sono 3400.)

Un seme solo può ingannare. `--ripeti` rifà la misura con **venti semi**, e con
altri due materiali per imparare: le locuzioni più le **altre** frasi vere
(convalida incrociata, un decimo alla volta), e le stesse cose senza niente che
venga dalla **stessa fonte** delle frasi misurate. Qui «su cento» dice quante
risposte aggiunte sono giuste, e «passa» in quanti semi sono almeno nove su
dieci:

```
errore in    impara da                                      giuste  sbagliate  su cento  passa
ogni parola  locuzioni                  solo frequenza         141         19       88%   5/20
ogni parola  locuzioni                  contesto               243         79       76%   0/20
ogni parola  + altre frasi vere         solo frequenza         154         18       89%   8/20
ogni parola  + altre frasi vere         contesto               263         77       77%   0/20
ogni parola  + altre, mai stessa fonte  solo frequenza          87         11       89%   7/20
ogni parola  + altre, mai stessa fonte  contesto               205         79       72%   0/20
una su tre   locuzioni                  solo frequenza          45          6       88%   8/20
una su tre   locuzioni                  contesto                86         68       56%   0/20
una su tre   + altre frasi vere         solo frequenza          49         12       81%   0/20
una su tre   + altre frasi vere         contesto                97         66       59%   0/20
una su tre   + altre, mai stessa fonte  solo frequenza          28          4       86%   7/20
una su tre   + altre, mai stessa fonte  contesto                70         76       48%   0/20
```

Che cosa se ne ricava:

1. **Il contesto non passa la regola, mai.** Già sulle locuzioni nessuna scelta
   delle soglie arriva a nove su dieci: la migliore si ferma all'87%. Sulle
   frasi vere scende al 76%, e quando gli errori sono pochi sbaglia quasi una
   volta su due. Nessun seme e nessun materiale lo fa passare.
2. **Il materiale è poco, e aggiungerne un po' non basta.** Delle 260 coppie di
   parole di fila nelle frasi vere, solo 17 compaiono nelle locuzioni. Delle
   altre il modello non sa niente, e si fida della parola più comune. Con le
   altre frasi vere guadagna due o tre punti su cento.
3. **Non passa nemmeno la sola frequenza.** La versione 0.5 diceva «di misura»,
   ma era un seme fortunato (oggi 135 giuste e 11 sbagliate): in media è 88 su
   cento, e passa in 5 semi su 20. Il guadagno resta piccolo e costa poco,
   quindi accenderla è una scelta di chi tiene il progetto. Oggi è spenta.
4. **Le parole che mancano ingannano il contesto.** Nella seconda prova 47
   delle 69 sbagliate aggiunte sono parole che il lessico non ha: chi parla le
   dice bene, il vincolo da solo si astiene, il contesto ne sceglie un'altra.
   Il 2 gennaio 2027 si sono provati due rimedi. Le parole prese dalle
   locuzioni aiutano il vincolo ma non cambiano questo esito. Dare al modello
   anche la risposta «è una parola che non conosco», con il peso scelto sulle
   locuzioni, nemmeno: con le coppie di parole si resta a 51 giuste su cento,
   con la sola frequenza si sale a 92-94, ma le risposte aggiunte diventano
   una trentina su 3400. Il secondo rimedio non è rimasto nel codice.
5. **Che cosa lo riaprirebbe**: ferrarese in frasi, non in locuzioni, con una
   licenza che permetta di usarlo; oppure il primo audio. Un candidato c'è: la
   *Lum dal manegh* (1787, fonte S031 del fratello), circa trentamila parole,
   libera per età. È ferrarese di quasi due secoli e mezzo fa, in versi, e va
   scaricata da archive.org, che dal cloud non si raggiunge.
   `prove/misura_ascolto.py` conta già le due scelte accanto al vincolo.

Le frasi vere sono 80, e molte sono modi di dire: sul parlato di tutti i giorni
il contesto potrebbe rendere ancora meno.

## Cosa serve davvero, in ordine

1. **Un protocollo di registrazione.** Poche decine di minuti di parlante
   ferrarese, con consenso scritto, e la trascrizione fatta da due persone.
   Niente di tutto questo lo fa un programma: è la parte lenta, ed è la parte
   che rende vero il resto. Il materiale è pronto in
   [`registrazioni/`](registrazioni/PROTOCOLLO.md); manca chi parla.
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

# i test del vincolo di lessico, e la sua misura simulata
python3 prove/test_vincolo.py
PYTHONPATH=sorgenti python3 prove/misura_vincolo.py

# i test del contesto della frase, la sua misura e la scelta delle soglie
python3 prove/test_contesto.py
PYTHONPATH=sorgenti python3 prove/misura_contesto.py
PYTHONPATH=sorgenti python3 prove/misura_contesto.py --scegli
# la stessa misura con venti semi e tre materiali (un minuto)
PYTHONPATH=sorgenti python3 prove/misura_contesto.py --ripeti

# la misura con audio vero: oggi dice che non ha niente da misurare
PYTHONPATH=sorgenti python3 prove/misura_ascolto.py ASCOLTI.jsonl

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
- `sorgenti/ascolto/vincolo.py` — il vincolo di lessico e l'astensione.
- `prove/lessico_del_fratello.py` — il lessico, letto dai dati del fratello.
- `prove/giudizi_femminili.jsonl` — i giudizi di un parlante sui femminili.
- `prove/misura_vincolo.py` — la misura simulata del vincolo.
- `prove/misura_ascolto.py` — la misura con audio vero, pronta per il primo
  brano.
- `prove/test_vincolo.py` — i test delle ultime quattro voci e della scheda.
- `sorgenti/ascolto/contesto.py` — il contesto della frase, spento.
- `prove/misura_contesto.py` — la misura simulata del contesto, e la scelta
  delle soglie.
- `prove/test_contesto.py` — i test delle ultime due voci.
- `registrazioni/` — protocollo, scheda delle frasi e aggiunta al consenso.
- `registrazioni/pagina.html` — la pagina con cui una persona registra le frasi
  dal suo telefono, e `registrazioni/apri_registrazioni.py`, che apre il file
  che ne torna. Come si usano: `registrazioni/COME-MANDARE-LA-PAGINA.md`.
- `prove/test_pagina.py`, `prove/prova_pagina.js`, `prove/prova_telefono.js`,
  `prove/prova_webkit.py` — i test delle due cose, e le prove della pagina
  dentro un browser, come su un telefono (fuori dalla CI: serve Playwright).

Nessuna dipendenza, nessuna rete, nessun modello: qui si ragiona sulla scrittura.