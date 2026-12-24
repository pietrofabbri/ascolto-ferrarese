# -*- coding: utf-8 -*-
"""Il vincolo di lessico: da un suono approssimativo a una parola ferrarese.

Sono i passi (2) e (3) dell'architettura del README, nella forma piu' semplice
che si possa misurare. Riceve un suono, cerca nel lessico le parole che
distano al massimo `soglia` suoni, e risponde **solo se la piu' vicina e' una
sola**. In tutti gli altri casi si astiene e dice perche':

- `lontano`: nessuna parola del lessico e' abbastanza vicina;
- `ambiguo`: due o piu' parole diverse sono alla stessa distanza. Le elenca,
  e non sceglie.

La distanza conta i suoni cambiati, tolti o aggiunti, tutti allo stesso
prezzo. Non e' vero che costano uguale (/s/ e /z/ sono piu' vicine di /s/ e
/m/), ma pesarle diversamente vuol dire sapere quali confusioni fa un modello
acustico sul ferrarese, e senza audio nessuno lo sa.

Il modulo non legge file e non conosce il traduttore: il lessico glielo passa
chi lo usa. Nessuna dipendenza, nessuna rete.
"""
from __future__ import annotations

import collections

# Una sola differenza. E' una scelta prudente, non quella che rende di piu':
# con due il vincolo ritrova molte piu' parole quando gli errori sono due, ma
# fa finta piu' spesso quando la parola nel lessico non c'e', e una parola che
# manca oggi e' un caso frequente. I numeri sono in `prove/misura_vincolo.py`;
# si riapre la scelta con il primo audio vero.
SOGLIA = 1

# I suoni che si scrivono con due segni ma sono uno solo.
_DOPPI = ("dʒ", "tʃ", "ts", "dz")


def suoni(ipa: str) -> tuple:
    """La trascrizione come sequenza di suoni, senza accento e senza barre.

    L'accento si toglie perche' un modello generico, davanti a una lingua che
    non conosce, non lo restituisce in modo affidabile. Cosi' `brisa` e
    `brisà` diventano lo stesso suono: e' un'ambiguita' vera, e va dichiarata.

    Due suoni uguali di fila diventano uno: il ferrarese non ha consonanti
    doppie (regola R001 del fratello, da Bigoni), e `gatt` si dice come `gat`.

    /ɛ/ diventa /e/ e /ɔ/ diventa /o/: nelle trascrizioni del fratello la
    differenza segue l'accento **scritto** (`bèl` /bɛl/, `bel` /bel/), quindi
    dice come scrive la fonte, non come si parla.
    """
    testo = "".join(c for c in (ipa or "") if c not in "/ˈˌ. ː")
    testo = testo.replace("ɛ", "e").replace("ɔ", "o")
    fuori = []
    i = 0
    while i < len(testo):
        suono = testo[i:i + 2] if testo[i:i + 2] in _DOPPI else testo[i]
        i += len(suono)
        if not fuori or fuori[-1] != suono:
            fuori.append(suono)
    return tuple(fuori)


def distanza(a: tuple, b: tuple) -> int:
    """Quanti suoni bisogna cambiare, togliere o aggiungere."""
    riga = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prima, riga[0] = riga[0], i
        for j, y in enumerate(b, 1):
            prima, riga[j] = riga[j], min(riga[j] + 1, riga[j - 1] + 1,
                                          prima + (x != y))
    return riga[-1]


def _accorciate(sequenza: tuple, quanti: int) -> set:
    """La sequenza e tutte quelle che restano togliendo fino a `quanti` suoni."""
    tutte = {sequenza}
    fronte = {sequenza}
    for _ in range(quanti):
        fronte = {s[:i] + s[i + 1:] for s in fronte for i in range(len(s))}
        tutte |= fronte
    return tutte


class Lessico:
    """Le parole fra cui il vincolo puo' scegliere, indicizzate per suono."""

    def __init__(self, voci, soglia: int = SOGLIA):
        """`voci` sono (forma scritta, IPA) o (forma scritta, IPA, origine).

        Una forma con origine `derivata` viene da una regola e non da una
        fonte: si puo' riconoscere, ma la risposta lo dice.
        """
        self.soglia = soglia
        self.forme = collections.defaultdict(set)
        self.derivate = set()
        for voce in voci:
            forma, sequenza = voce[0], suoni(voce[1])
            if sequenza:
                self.forme[sequenza].add(forma)
                if len(voce) > 2 and voce[2] == "derivata":
                    self.derivate.add(forma)
        # Due sequenze a distanza n hanno in comune una sequenza accorciata di
        # al massimo n suoni: basta confrontare quelle, non tutto il lessico.
        self._indice = collections.defaultdict(set)
        for sequenza in self.forme:
            for corta in _accorciate(sequenza, soglia):
                self._indice[corta].add(sequenza)

    def vicine(self, sequenza: tuple, senza=None) -> list:
        """(distanza, sequenza) entro la soglia, dalla piu' vicina.

        `senza` toglie una sequenza dal lessico: serve a misurare che cosa
        succede quando chi parla dice una parola che il lessico non ha.
        """
        candidate = set()
        for corta in _accorciate(sequenza, self.soglia):
            candidate |= self._indice.get(corta, set())
        candidate.discard(senza)
        trovate = [(distanza(sequenza, c), c) for c in candidate]
        return sorted(t for t in trovate if t[0] <= self.soglia)

    def ascolta(self, ipa, senza=None, pesi=None, scarto: int = 0) -> dict:
        """La parola ferrarese per questo suono, o l'astensione motivata.

        `attendibilita` e' sempre `I`: qui si confrontano scritture, nessuno
        ha ascoltato niente.

        Con `pesi` (suono -> quanto e' comune) e `scarto`, un'ambiguita' si
        scioglie se la candidata piu' comune lo e' almeno `scarto` volte piu'
        della seconda. **Di norma e' spento**: e' scommettere sulla parola
        comune, e la misura dice quanto costa. La risposta lo dichiara.
        """
        sequenza = ipa if isinstance(ipa, tuple) else suoni(ipa)
        esito = {"suoni": None, "forma": "", "candidate": [],
                 "distanza": None, "motivo": "", "dubbi": [],
                 "attendibilita": "I"}
        vicine = self.vicine(sequenza, senza) if sequenza else []
        if not vicine:
            esito["motivo"] = "lontano"
            esito["dubbi"].append("nessuna parola del lessico entro %d suoni"
                                  % self.soglia)
            return esito
        minima = vicine[0][0]
        prime = [s for d, s in vicine if d == minima]
        esito["distanza"] = minima
        esito["candidate"] = sorted(f for s in prime for f in self.forme[s])
        if len(prime) > 1 and pesi and scarto:
            prime.sort(key=lambda s: -pesi.get(s, 0))
            if pesi.get(prime[0], 0) >= scarto * max(1, pesi.get(prime[1], 0)):
                prime = prime[:1]
                esito["dubbi"].append("scelta perche' piu' comune, non perche' "
                                      "piu' vicina")
        if len(prime) > 1:
            esito["motivo"] = "ambiguo"
            esito["dubbi"].append("%d suoni diversi alla stessa distanza"
                                  % len(prime))
            return esito
        return self.rispondi(esito, prime[0])

    def rispondi(self, esito: dict, scelta: tuple) -> dict:
        """Scrive nell'esito il suono scelto, le sue scritture e i dubbi."""
        esito["suoni"], esito["motivo"] = scelta, ""
        esito["candidate"] = sorted(self.forme[scelta])
        # Un suono solo, ma scritto in piu' modi: il suono e' capito, la
        # grafia no. Si dice, e non si sceglie.
        if len(esito["candidate"]) == 1:
            esito["forma"] = esito["candidate"][0]
        else:
            esito["dubbi"].append("stesso suono, %d scritture"
                                  % len(esito["candidate"]))
        if all(f in self.derivate for f in esito["candidate"]):
            esito["dubbi"].append("forma ricavata da una regola: nessuna "
                                  "fonte la scrive")
        return esito
