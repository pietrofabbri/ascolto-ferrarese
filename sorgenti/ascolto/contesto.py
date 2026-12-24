# -*- coding: utf-8 -*-
"""Il contesto della frase: scegliere fra parole vicine guardando quelle accanto.

`vincolo.py` ascolta una parola alla volta, e quando due parole sono alla
stessa distanza si astiene. Questo modulo riceve la frase intera e, **solo in
quei casi**, chiede alle parole accanto quale delle candidate ci sta meglio.
Dove il vincolo aveva gia' risposto non cambia niente, e se nessuna candidata
raggiunge `sicurezza` l'astensione resta.

Il modello e' una conta: quante volte ogni parola, e ogni coppia di parole di
fila, compare in un elenco di frasi. Le frasi gliele passa chi lo usa. Una
coppia mai vista non vale zero, vale quanto la parola da sola
(`PESO_DA_SOLA`), perche' quasi tutte le coppie vere non le abbiamo mai viste.

**Di norma non e' acceso.** `Lessico.ascolta` non lo usa. La misura che dice
quanto rende, e perche' resta spento, e' `prove/misura_contesto.py`: le coppie
di parole aggiungono troppe risposte sbagliate, e piu' di meta' del
guadagno viene dalla sola frequenza (`coppie=False`). `prove/misura_ascolto.py` prova
tutt'e due accanto al vincolo, e dira' la sua il primo audio vero.
Nessuna dipendenza, nessuna rete.
"""
from __future__ import annotations

import collections

from ascolto.vincolo import suoni

# Scelti da `prove/misura_contesto.py --scegli` su locuzioni tenute da parte,
# mai sulle frasi vere, che servono solo a misurare. Con le coppie nessuna
# scelta arriva a nove risposte aggiunte giuste su dieci, la regola fissata
# prima: questa e' la piu' precisa. La sola frequenza ci arriva sulle
# locuzioni, ma non in modo stabile sulle frasi vere (`--ripeti`).
PESO_DA_SOLA = 25.0
BASE = 1.0
SICUREZZA = 0.95
SICUREZZA_FREQUENZA = 0.9

BORDO = "<bordo>"       # l'inizio e la fine della frase


class Contesto:
    """Quanto e' comune ogni parola, e ogni coppia di parole di fila."""

    def __init__(self, frasi, quante_parole: int,
                 peso_da_sola: float = PESO_DA_SOLA, base: float = BASE,
                 coppie: bool = True):
        """`frasi` sono sequenze di parole, ognuna una sequenza di suoni.

        `None` al posto di una parola vuol dire «qui c'era qualcosa che il
        lessico non ha»: spezza la coppia. Con `coppie=False` resta solo la
        frequenza della parola: serve a misurare quanto del guadagno viene
        dal contesto e quanto dallo scommettere sulla parola comune.
        """
        self.peso_da_sola = peso_da_sola
        self.base = base
        self.quante_parole = quante_parole
        self.guarda_accanto = coppie
        self.sole = collections.Counter()
        self.coppie = collections.Counter()
        self.prima = collections.Counter()
        for frase in frasi:
            righe = [BORDO] + list(frase) + [BORDO]
            self.sole.update(p for p in righe[1:] if p is not None)
            if not coppie:
                continue
            for a, b in zip(righe, righe[1:]):
                if a is not None and b is not None:
                    self.coppie[a, b] += 1
                    self.prima[a] += 1
        self.totale = sum(self.sole.values())

    def da_sola(self, parola) -> float:
        """La probabilita' della parola, senza guardare le altre."""
        return ((self.sole[parola] + self.base)
                / (self.totale + self.base * (self.quante_parole + 1)))

    def dopo(self, prima, parola) -> float:
        """La probabilita' della parola subito dopo `prima`."""
        if parola is None:
            return 1.0
        if prima is None:
            return self.da_sola(parola)
        return ((self.coppie[prima, parola]
                 + self.peso_da_sola * self.da_sola(parola))
                / (self.prima[prima] + self.peso_da_sola))

    def probabilita(self, scelte: list) -> list:
        """Per ogni posto della frase, quanto e' probabile ogni candidata.

        `scelte` ha una lista di candidate per posto, `[None]` dove non ce
        n'e' nessuna. Si sommano tutte le letture possibili della frase
        (andata e ritorno), cosi' un vicino incerto pesa da incerto.
        """
        avanti = [{BORDO: 1.0}]
        for candidate in scelte:
            avanti.append(_a_uno({b: sum(v * self.dopo(a, b)
                                         for a, v in avanti[-1].items())
                                  for b in candidate}))
        indietro = {BORDO: 1.0}
        fuori = []
        for i in range(len(scelte) - 1, -1, -1):
            qui = _a_uno({a: sum(v * self.dopo(a, b)
                                 for b, v in indietro.items())
                          for a in scelte[i]})
            fuori.append(_a_uno({a: avanti[i + 1][a] * qui[a] for a in qui}))
            indietro = qui
        return fuori[::-1]


def _a_uno(valori: dict) -> dict:
    somma = sum(valori.values())
    return {k: v / somma for k, v in valori.items()}


def ascolta_frase(lessico, udite: list, contesto: Contesto,
                  sicurezza: float = SICUREZZA) -> list:
    """Un esito per ogni parola udita, nella forma di `Lessico.ascolta`.

    Cambia solo gli esiti `ambiguo`, e solo se una candidata ha almeno
    `sicurezza` di probabilita' fra quelle in gara. La risposta lo dichiara.
    """
    esiti = [lessico.ascolta(u) for u in udite]
    scelte = []
    for udita, esito in zip(udite, esiti):
        if esito["motivo"] == "ambiguo":
            scelte.append([s for d, s in lessico.vicine(_suoni(udita))
                           if d == esito["distanza"]])
        else:
            scelte.append([esito["suoni"]])     # `None` se e' lontano
    for esito, quanto in zip(esiti, contesto.probabilita(scelte)):
        if esito["motivo"] != "ambiguo":
            continue
        scelta = max(sorted(quanto), key=quanto.get)
        if quanto[scelta] < sicurezza:
            continue
        esito["dubbi"] = ["scelta per le parole accanto, non perche' piu' "
                          "vicina" if contesto.guarda_accanto else
                          "scelta perche' piu' comune, non perche' piu' "
                          "vicina"]
        lessico.rispondi(esito, scelta)
    return esiti


def _suoni(udita):
    return udita if isinstance(udita, tuple) else suoni(udita)
