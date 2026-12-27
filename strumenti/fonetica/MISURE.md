# Quanto ci si può fidare dell'orecchio

Misure del 2026-12-27, su un MacBook Pro M1 Pro. Il numero che conta è il primo capitolo, su voci della provincia di Ferrara. Si rifanno quando arrivano le voci del sito.

## Sul ferrarese

Sedici persone di sedici punti (Ferrara, Bondeno, Copparo, Codigoro, Vigarano, Portomaggiore, Tresigallo, Jolanda, Porporana, Ostellato, Migliaro, Mezzogoro, Ro, Serravalle, e oltre il Po Stienta e Ficarolo) leggono la stessa favola: 1370 parole di almeno tre suoni. Voci e testi sono di [*Il Vento e il Sole*](https://www.bulgnais.com/ventoesole.html) (Vitali, Pizzirani, Cavicchi), trascritti da chi studia questi dialetti in una grafia che dice i suoni. **La pagina vieta la riproduzione**: qui ci sono solo i numeri, e niente è stato addestrato su quelle voci.

Le parole sono state ritagliate dalla lettura con un allineamento automatico. Pesi e soglie sono stati scelti su otto persone e controllati sulle altre otto, **che però dicono quasi le stesse parole**: su parole diverse può andare peggio. Le vocali aperte e chiuse contano uguali, e così /s/, /ʃ/ e /θ/, e /z/ e /ð/.

| Otto voci di controllo (688 parole) | Solo il primo modello | I due di prima | **I tre di adesso** |
|---|---|---|---|
| Suoni sbagliati | 13,1% | 12,2% | **9,2%** |
| Parole senza errori | 55% | 58% | **67%** |
| `r` in fondo sentita | 97 su 113 | 96 su 113 | **101 su 113** |
| `n` in fondo sentita | 14 su 25 | 16 su 25 | **21 su 25** |

- **Modelli d'accordo**: i due principali scrivono da soli gli stessi suoni in 24 parole su cento, e allora la parola è giusta 89 volte su cento.
- **/s/ o /z/**: 323 su 325 quando era /s/, 29 su 29 quando era /z/ (tutte le voci).
- **`z` fra i denti**: /θ/ contro /s/ 10 su 35, /ð/ contro /s/ 27 su 63. Non ci si può fidare.
- **Aperta o chiusa**: il primo modello preferisce sempre la chiusa, ma di poco quando è aperta. Spostando la soglia, sulle voci di controllo: /ɔ/ 46 su 57 e /o/ 91 su 100; /ɛ/ 31 su 55 e /e/ 102 su 116.
- **La parola nel glossario vero** (14 629 suoni diversi), sulle 442 parole che ci sono: con scarto 0,3 e margine 0,5 ne riconosce **73 su cento**, ne sbaglia 7; se la parola giusta manca ne inventa 13. Con 0,8 e 0,2 sarebbero 77, 11 e 20.
- **Forse è stato detto altro** (scarto oltre 2,5): scatta su 99 parole a caso su cento e su 4 giuste.
- **Le parlate vicine**, stessa misura, tutto il punto: Finale Emilia 7,5% di errori, Modena 12, Rovigo 13, Bologna 14, Sermide 15, Mantova e Comacchio 28. Questi numeri contano /ʃ/ come errore, quindi sono un po' più alti.

## Le altre voci usate

- **Fonetisti**: [VoxAngeles](https://huggingface.co/datasets/changelinglab/voxangeles-pr) (CC BY 4.0), parole singole dette da parlanti di 94 lingue e trascritte in IPA da fonetisti. Sono state prese quelle fatte solo di suoni che il progetto scrive, al massimo 15 per lingua: 1290 parole. Per i suoni fuori dalle regole (/θ/, /ts/, /ʃ/...) altre 606.
- **Parma**: parole in dialetto parmigiano di un solo parlante, da Lingua Libre (Wikimedia Commons, CC0). Qui la trascrizione giusta **non è di un fonetista**: l'ha ricavata Claude dalla grafia, e può essere sbagliata. Vale come indizio.

L'audio e gli elenchi non stanno nel repository.

## Quale modello, da solo

Errore: suoni sbagliati, tolti o aggiunti, su cento. Aperte e chiuse contano uguali, e così le varianti di /r/.

| Modello | Licenza | Errore | Parole senza errori |
|---|---|---|---|
| **wav2vec2 XLSR-53 espeak** (Meta) | Apache 2.0 | **22%** | **44%** |
| MultIPA | non dichiarata | 27% | 33% |
| ZIPA large 500k | CC BY 4.0 | 30% | 35% |
| ZIPA large ns 800k | CC BY-NC-SA 4.0 | 30% | 34% |
| wav2vec2 LV-60 espeak (Meta) | Apache 2.0 | 30% | 30% |

Non provati: POWSM (richiede ESPnet, un'installazione molto più pesante), Allosaurus e Allophant. Nel confronto pubblicato dagli autori di POWSM ([arXiv 2510.24992](https://arxiv.org/abs/2510.24992)) su VoxAngeles Allosaurus va molto peggio del modello scelto, e POWSM un po' peggio.

## Più modelli insieme

Modelli diversi sbagliano in punti diversi. Il voto di una sequenza di suoni è la somma pesata dei loro voti: 1 al primo, 0,45 all'italiano, 0,15 a MultIPA. Un modello che non conosce un suono non vota contro.

Il modello italiano è una scelta per il ferrarese: **sulle altre 94 lingue peggiora un poco**, perché conosce solo i suoni italiani.

| Errore | Scelta (766) | Prova (524) | Parma (32) |
|---|---|---|---|
| Solo il primo modello | 22,1% | 25,2% | 19,4% |
| Con MultIPA (0,3) | 20,4% | 22,2% | 16,9% |
| I tre di adesso | 21,6% | 24,0% | 17,1% |

Provati e scartati: ZIPA e LV-60 (guadagno minore) e il silenzio aggiunto ai bordi (peggiora).

## Di quali suoni fidarsi, sulle altre lingue

Misura fatta con i due modelli di prima e senza lo spostamento delle vocali aperte.

Il programma mette a confronto due pronunce della stessa parola e sceglie quella che va meglio con l'audio. I due versi sono separati, perché un numero solo nasconde un suono che non si sente mai. Tutte le voci dei fonetisti insieme, casi fra parentesi.

| Dubbio | Era il primo | Era il secondo |
|---|---|---|
| **/s/ o /z/** | **99%** (184) | **96%** (65) |
| /s/ o /ʃ/ | 94% (184) | 86% (271) |
| /s/ o /ts/ | 98% (184) | 88% (141) |
| /z/ o /ð/ | 89% (65) | 80% (49) |
| /ts/ o /tʃ/ | 94% (141) | 80% (269) |
| /e/ o /ɛ/ | 90% (290) | **30%** (210) |
| /o/ o /ɔ/ | 92% (334) | **31%** (156) |
| /z/ o /dz/ | 100% (65) | **22%** (32) |

Le ultime tre non bastano: il programma sente quasi sempre il primo suono, qualunque sia stato detto, e quindi non propone letture su quelle. La prima invece è il dubbio della regola 6 di `dati/fonetica.jsonl` del traduttore, che nessuna fonte scritta scioglie.

## Il formato del telefono

Le stesse 500 parole, compresse come fa il sito (128 kbps), con il solo primo modello:

| Formato | Errore | /s/ o /z/ |
|---|---|---|
| wav | 21,4% | 98% |
| webm/opus | 21,3% | 98% |
| m4a/aac | 21,2% | 98% |

La compressione non fa danni. Rumore di casa, distanza e volume automatico del telefono invece non sono misurati.

## Il parmigiano

Trentadue parole: errore **17%**, 16 parole senza errori. È in linea con le altre lingue.

L'errore che si ripete è alla **fine della parola**: si sentono 4 `r` finali su 8 e nessuna `n` su 4. Il secondo modello qui non aiuta. Sulle altre lingue la `r` finale si sente 87 volte su cento e la `n` 80 (*prova*). Non si sa se il parlante le dica deboli o se sia il modello a perderle. Il terzo modello non cambia niente su queste. Nelle frasi ferraresi invece si sentono quasi tutte: resta da vedere con le parole dette da sole, come le chiede il sito.

## Rifare le misure

```bash
~/orecchio/bin/python strumenti/fonetica/misura_modello.py BANCO.json              # tutti e tre
~/orecchio/bin/python strumenti/fonetica/misura_modello.py BANCO.json --solo-primo
```

`BANCO.json` è un elenco di `{"id", "lingua", "ipa", "file"}`. Con le voci ferraresi, `ipa` è la trascrizione su cui due persone sono d'accordo.

La misura sul ferrarese usa voci che non si possono copiare qui: l'elenco dei luoghi è sopra, e si rifà scaricandole dalla pagina di origine per il tempo della misura.
