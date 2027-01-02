# Il ferrarese e le parlate vicine

Ricerca del 2026-12-27: a chi somiglia il ferrarese nei suoni, e che cosa esiste in rete per capirli o produrli.

## A chi somiglia

I testi sono quelli della stessa favola (Il Vento e il Sole) tradotta in centinaia di dialetti sul sito [bulgnais.com](https://www.bulgnais.com/ventoesole.html), in una grafia unica fatta per rispettare i suoni. Per ogni parola si è cercata la più simile nell'altro testo. **Il numero è la distanza media in suoni diversi su cento, rispetto a cinque punti ferraresi** (Ferrara, Copparo, Portomaggiore, Tresigallo, Jolanda). Le traduzioni sono libere, quindi conta l'ordine, non il numero preciso.

| Zona | Distanza |
|---|---|
| Provincia di Ferrara (Jolanda, Mezzogoro, Codigoro, Ostellato, Ferrara, Bondeno...) | 22-32 |
| **Oltre il Po e ai bordi**: Sermide, Stienta, Ficarolo, Finale Emilia, Castelmassa, Mirandola | 25-31 |
| Mantova, Ostiglia, Melara, Bergantino | 33-34 |
| Goro, Lagosanto, Poggio Renatico, Argenta, Cento | 35-39 |
| Adria, Rovigo, Ravenna, Reggio Emilia, Verona, Padova, Modena, Bologna | 40-47 |
| Forlì, Faenza, Cesena | 43-48 |
| Comacchio | 51 |

Il confine della provincia non è quello della parlata: Stienta e Ficarolo (Rovigo), Sermide (Mantova) e Finale Emilia (Modena) sono più vicini a Ferrara di Comacchio, Cento e Argenta. Per raccogliere altre voci utili si può cercare anche lì.

## In che cosa, secondo gli studi

Da D. Vitali, [*Per un'analisi diacronica del bolognese*](https://www.bulgnais.com/fonetica-storica-bol.pdf), e dalla voce [Dialetto ferrarese](https://it.wikipedia.org/wiki/Dialetto_ferrarese) di Wikipedia:

- **Vocali**: sette sotto accento (/i e ɛ a ɔ o u/), come in italiano. Sono tutte allungate, e la durata non distingue le parole. In questo il ferrarese va con il veneto e si stacca dal bolognese.
- **`s`**: arretrata, verso [ʂ] e [ʐ]. I modelli la scrivono spesso /ʃ/, che in ferrarese non c'è.
- **`z`**: fra i denti, [θ] in *ziél*, [ð] in *mèż* (mezzo), come in bolognese, modenese e romagnolo.
- **`n` in fondo**: velare, con la vocale prima nasalizzata.

## Che cosa c'è per capire

| Che cosa | Serve? |
|---|---|
| [Il Vento e il Sole](https://www.bulgnais.com/ventoesole.html): voci e testi di circa 35 punti in provincia di Ferrara e di tutte le parlate vicine | **Sì, per misurare e, con l'ok di Vitali, per insegnare.** La pagina consente la consultazione a fini scientifici e **vieta la riproduzione**: qui non c'è nessuna copia, solo i numeri |
| [wav2vec2-italian-phonemizer](https://huggingface.co/Cnam-LMSSC/wav2vec2-italian-phonemizer) (Cnam, MIT): scrive i suoni dell'italiano | **Sì**, è il terzo modello |
| [Atlante sonoro LISN](https://atlas.lisn.upsaclay.fr/) (CC BY-NC-SA 4.0): 236 punti in Italia | Poco: nessun punto ferrarese; vicini solo Bologna, Verona, Padova |
| [Omnilingual ASR](https://github.com/facebookresearch/omnilingual-asr) (Meta, 1600 lingue) | No: né emiliano, né romagnolo, né veneto; e scrive lettere, non suoni |
| [VIVALDI](https://www2.hu-berlin.de/vivaldi/), atlante parlante di Berlino | Non verificato: il sito ha rifiutato l'accesso |

## Che cosa c'è per produrre

Nessuna voce sintetica trovata per emiliano, romagnolo o veneto. La base più vicina resta una voce italiana guidata con l'alfabeto fonetico, con in più [θ], [ð] e la `n` velare.

## Il passo che ha cambiato di più

L'ok di Daniele Vitali a insegnare il ferrarese a un modello con quelle voci. Il modello c'è, non si pubblica, e i numeri sono in [MISURE.md](MISURE.md). Il prossimo passo sono parole diverse da quelle della favola: le voci del sito.
