# Quanto ci si può fidare dell'orecchio

Misure del 2026-12-27, su un MacBook Pro M1 Pro. Sono su voci umane, ma **nessuna è ferrarese**: di voci ferraresi non ce n'è ancora. Si rifanno appena arrivano le prime.

## Le voci usate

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

## Due modelli insieme

Modelli diversi sbagliano in punti diversi. Il voto di una sequenza di suoni è la somma pesata dei loro voti: 1 al primo, 0,3 a MultIPA. Coppia e peso sono stati scelti su una metà delle lingue (*scelta*) e controllati sull'altra (*prova*). **Vale il numero di *prova*.**

| | Scelta (766) | **Prova (524)** | Parma (32) |
|---|---|---|---|
| Errore, solo il primo modello | 22,1% | 25,2% | 19,4% |
| **Errore, i due insieme** | 20,4% | **22,2%** | 16,9% |
| Parole senza errori, solo il primo | 45% | 40% | 44% |
| **Parole senza errori, i due insieme** | 46% | **45%** | 47% |

Su Parma le parole sono poche: quel miglioramento può essere un caso.

Quando i due modelli, ognuno da solo, scrivono gli stessi suoni (tre parole su dieci), la parola è senza errori nel 73% dei casi di *scelta*, nel 68% di *prova*, nel 70% di Parma. È il segno di fiducia che il programma mostra.

Provati e scartati: aggiungere ZIPA o LV-60 (guadagno minore, o un modello in più per quasi niente) e aggiungere silenzio ai bordi (peggiora).

## Di quali suoni fidarsi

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

## Riconoscere la parola

Lessico finto: le trascrizioni diverse del banco. Per ogni parola si prova due volte, una con la parola giusta nel lessico e una senza. Numeri di *prova*.

| Scarto massimo, margine | Giuste | Sbagliate | Inventate se manca |
|---|---|---|---|
| **0,3 e 0,5** (scelta) | 50% | 3% | 6% |
| 0,5 e 0,2 | 55% | 5% | 9% |
| 0,8 e 0,2 | 59% | 7% | 14% |
| 1,2 e 0 | 66% | 12% | 24% |

Si è scelta la più prudente: metà delle volte dice «non l'ho capita», ma quando risponde sbaglia poco. Il lessico vero ha 14 629 suoni diversi, molto più fitto di questo: **con il ferrarese ci si aspettano numeri peggiori**.

**Forse è stato detto altro**: l'avviso scatta sopra uno scarto di 2,5. Prende il 99% delle parole sbagliate, scelte a caso e lunghe uguali, e scatta per errore sul 9% di quelle giuste. Una parola sbagliata ma simile può sfuggirgli.

## Il formato del telefono

Le stesse 500 parole, compresse come fa il sito (128 kbps), con il solo primo modello:

| Formato | Errore | /s/ o /z/ |
|---|---|---|
| wav | 21,4% | 98% |
| webm/opus | 21,3% | 98% |
| m4a/aac | 21,2% | 98% |

La compressione non fa danni. Rumore di casa, distanza e volume automatico del telefono invece non sono misurati.

## Il parmigiano

Trentadue parole: errore **17%**, 15 parole senza errori. È in linea con le altre lingue.

L'errore che si ripete è alla **fine della parola**: si sentono 4 `r` finali su 8 e nessuna `n` su 4. Il secondo modello qui non aiuta. Sulle altre lingue la `r` finale si sente 87 volte su cento e la `n` 80 (*prova*). Non si sa se il parlante le dica deboli o se sia il modello a perderle. Per il ferrarese conta molto, perché gli infiniti finiscono in `-àr`: è la prima cosa da guardare con le voci vere. Fino ad allora una consonante finale «letta, non sentita» non è una prova che non ci sia.

## Rifare le misure

```bash
~/orecchio/bin/python strumenti/fonetica/misura_modello.py BANCO.json              # la coppia
~/orecchio/bin/python strumenti/fonetica/misura_modello.py BANCO.json --solo-primo
```

`BANCO.json` è un elenco di `{"id", "lingua", "ipa", "file"}`. Con le voci ferraresi, `ipa` è la trascrizione su cui due persone sono d'accordo.
