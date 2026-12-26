# Quanto ci si può fidare dell'orecchio

Misure del 2026-12-27, su un MacBook Pro M1 Pro. Sono su voci umane, ma **nessuna è ferrarese**: di voci ferraresi non ce n'è ancora. Si rifanno appena arrivano le prime.

## Le voci usate

- **Fonetisti**: [VoxAngeles](https://huggingface.co/datasets/changelinglab/voxangeles-pr) (CC BY 4.0), parole singole dette da parlanti di 94 lingue e trascritte in IPA da fonetisti. Sono state prese quelle fatte solo di suoni che il progetto scrive, al massimo 15 per lingua: 1290 parole. Per i suoni fuori dalle regole (/θ/, /ts/, /ʃ/...) altre 606.
- **Parma**: parole in dialetto parmigiano di un solo parlante, da Lingua Libre (Wikimedia Commons, CC0). Qui la trascrizione giusta **non è di un fonetista**: l'ha ricavata Claude dalla grafia, e può essere sbagliata. Vale come indizio.

L'audio e gli elenchi non stanno nel repository.

## Quale modello

Errore: suoni sbagliati, tolti o aggiunti, su cento. Aperte e chiuse contano uguali, e così le varianti di /r/.

| Modello | Licenza | Errore | Parole senza errori |
|---|---|---|---|
| **wav2vec2 XLSR-53 espeak** (Meta) | Apache 2.0 | **22%** | **44%** |
| MultIPA | non dichiarata | 27% | 33% |
| ZIPA large 500k | CC BY 4.0 | 30% | 35% |
| ZIPA large ns 800k | CC BY-NC-SA 4.0 | 30% | 34% |
| wav2vec2 LV-60 espeak (Meta) | Apache 2.0 | 30% | 30% |

Non provati: POWSM (richiede ESPnet, un'installazione molto più pesante), Allosaurus e Allophant. Nel confronto pubblicato dagli autori di POWSM ([arXiv 2510.24992](https://arxiv.org/abs/2510.24992)) su VoxAngeles Allosaurus va molto peggio del modello scelto, e POWSM un po' peggio.

## Di quali suoni fidarsi

Il programma mette a confronto due pronunce della stessa parola e sceglie quella che va meglio con l'audio. A caso ne indovinerebbe metà.

| Dubbio | Giuste | Quando si dice sicuro (≥ 90%) | Casi |
|---|---|---|---|
| **/s/ o /z/** | **98%** | 98% | 213 |
| /s/ o /ʃ/ | 91% | 93% | 221 |
| /s/ o /θ/ | 90% | 100% | 41 |
| /s/ o /ts/ | 88% | 96% | 141 |
| /z/ o /ð/ | 84% | 92% | 56 |
| /o/ o /ɔ/ | 74% | 81% | 395 |
| /e/ o /ɛ/ | 67% | 69% | 370 |
| /z/ o /dz/ | 29% | 32% | 34 |

Le ultime tre non bastano: il programma non propone letture su quelle. La prima invece è il dubbio della regola 6 di `dati/fonetica.jsonl` del traduttore, che nessuna fonte scritta scioglie.

## Riconoscere la parola

Lessico finto: le 1135 trascrizioni diverse del banco. Per ogni parola si prova due volte, una con la parola giusta nel lessico e una senza.

| Scarto massimo, margine | Giuste | Sbagliate | Inventate se manca |
|---|---|---|---|
| **0,3 e 0,5** (scelta) | 48% | 3% | 7% |
| 0,5 e 0,2 | 56% | 7% | 13% |
| 0,8 e 0,2 | 62% | 9% | 22% |
| 1,2 e 0 | 72% | 19% | 51% |

Si è scelta la più prudente: metà delle volte dice «non l'ho capita», ma quando risponde sbaglia poco. Il lessico vero ha 14 629 suoni diversi, molto più fitto di questo: **con il ferrarese ci si aspettano numeri peggiori**.

## Il formato del telefono

Le stesse 500 parole, compresse come fa il sito (128 kbps):

| Formato | Errore | /s/ o /z/ |
|---|---|---|
| wav | 21,4% | 98% |
| webm/opus | 21,3% | 98% |
| m4a/aac | 21,2% | 98% |

La compressione non fa danni. Rumore di casa, distanza e volume automatico del telefono invece non sono misurati.

## Il parmigiano

Trentadue parole: errore **19%**, 14 parole senza errori. È in linea con le altre lingue.

L'errore che si ripete è alla **fine della parola**: la `r` e la `n` spesso non si sentono. *Cuàtor* esce [kwato], *dman* [dəma], *fär* [fɛ], *fén* [fi]. Non si sa se il parlante le dica deboli o se sia il modello a perderle. Per il ferrarese conta molto, perché gli infiniti finiscono in `-àr`: è la prima cosa da guardare con le voci vere. Fino ad allora una consonante finale «letta, non sentita» non è una prova che non ci sia.

## Rifare le misure

```bash
~/orecchio/bin/python strumenti/fonetica/misura_modello.py BANCO.json
```

`BANCO.json` è un elenco di `{"id", "lingua", "ipa", "file"}`. Con le voci ferraresi, `ipa` è la trascrizione su cui due persone sono d'accordo.
