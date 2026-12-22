#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quanto puo' reggere il vincolo di lessico, prima di avere un solo audio.

**Questa e' una simulazione, non un ascolto.** Gli errori li fabbrica questo
file: toglie, aggiunge o cambia un suono a caso. Un modello vero sbaglia in
modo diverso, probabilmente verso l'italiano, e puo' sbagliare molto di piu'.
I numeri dicono quanto e' fitto il lessico, non quanto il sistema capisce.

Tre domande, che non hanno bisogno di nessuna voce:

1. **Copertura.** Quante parole delle frasi vere (coppie e proverbi) stanno nel
   lessico? Quelle che mancano il vincolo non le potra' mai restituire.
2. **Un errore.** Se il modello sbaglia un suono (o due), quante volte il
   vincolo ritrova la parola, quante si astiene, quante ne da' un'altra?
3. **Parola fuori lessico.** Se chi parla dice una parola che il lessico non
   ha, quante volte il vincolo se ne accorge e quante fa finta?

Uso:
    PYTHONPATH=sorgenti python3 prove/misura_vincolo.py
"""
from __future__ import annotations

import os
import random
import sys

import controlla_accoppiamento as patto
import lessico_del_fratello as fratello_dati
from ascolto.vincolo import Lessico, suoni

SEME = 2026          # la misura deve dare lo stesso numero a chi la rifa'
CAMPIONE = 2000
SOGLIE = (0, 1, 2)


def copertura(fratello: str, voci: list) -> dict:
    """Le parole delle frasi vere che il lessico contiene, per suono.

    `l'om` conta come coperta se lo e' `om`: i pezzi elisi di una consonante
    sola (`l'`, `d'`, `j'`) si danno per buoni, gli altri devono esserci tutti.
    """
    legge, _ = fratello_dati.moduli(fratello)
    note = {suoni(ipa) for _, ipa in voci}
    totale, fuori = 0, []
    for nome in ("dati/coppie.jsonl", "dati/proverbi.jsonl"):
        for voce in patto._righe(os.path.join(fratello, nome)):
            if voce.get("varieta", "cittadino") != "cittadino":
                continue
            for parola in fratello_dati.parole(voce.get("ferrarese", "")):
                totale += 1
                pezzi = [p for p in parola.split("'") if len(p) > 1]
                if any(suoni(legge.leggi(p)["ipa"]) not in note
                       for p in pezzi) \
                        and suoni(legge.leggi(parola)["ipa"]) not in note:
                    fuori.append(parola)
    return {"parole": totale, "fuori": fuori}


def sbaglia(sequenza: tuple, inventario: list, caso: random.Random) -> tuple:
    """La sequenza con un suono tolto, aggiunto o cambiato."""
    s = list(sequenza)
    modo = caso.choice(("togli", "aggiungi", "cambia"))
    if modo == "togli" and len(s) > 1:
        del s[caso.randrange(len(s))]
    elif modo == "aggiungi":
        s.insert(caso.randrange(len(s) + 1), caso.choice(inventario))
    else:
        i = caso.randrange(len(s))
        s[i] = caso.choice([x for x in inventario if x != s[i]])
    return tuple(s)


def prova(lessico: Lessico, casi: list, senza: bool = False) -> dict:
    """Giuste, astenute e sbagliate, in percentuale. `casi`: (vera, udita)."""
    conto = {"giuste": 0, "astenute": 0, "sbagliate": 0}
    for vera, udita in casi:
        esito = lessico.ascolta(udita, senza=vera if senza else None)
        if esito["suoni"] is None:
            conto["astenute"] += 1
        elif esito["suoni"] == vera:
            conto["giuste"] += 1
        else:
            conto["sbagliate"] += 1
    return {k: 100.0 * v / len(casi) for k, v in conto.items()}


def simula(voci: list, soglie=SOGLIE, campione: int = CAMPIONE) -> dict:
    """Le prove per ogni soglia, sugli stessi casi."""
    caso = random.Random(SEME)
    tutte = sorted({suoni(ipa) for _, ipa in voci})
    inventario = sorted({x for s in tutte for x in s})
    scelte = caso.sample(tutte, min(campione, len(tutte)))
    un_errore = [(s, sbaglia(s, inventario, caso)) for s in scelte]
    due_errori = [(s, sbaglia(u, inventario, caso)) for s, u in un_errore]
    risultati = {}
    for soglia in soglie:
        lessico = Lessico(voci, soglia)
        risultati[soglia] = {
            "un errore": prova(lessico, un_errore),
            "due errori": prova(lessico, due_errori),
            "fuori lessico": prova(lessico, [(s, s) for s in scelte], True),
        }
        if soglia == 1:
            for nome, tieni in (("un errore, parole di 2-4 suoni",
                                 lambda s: 2 <= len(s) <= 4),
                                ("un errore, parole di 7 o piu' suoni",
                                 lambda s: len(s) >= 7)):
                casi = [c for c in un_errore if tieni(c[0])]
                if casi:
                    risultati[soglia][nome] = prova(lessico, casi)
    return risultati


def main() -> int:
    fratello = patto._fratello()
    if fratello is None:
        print("ERRORE: senza il repository fratello non c'e' lessico, e questa "
              "misura non e' stata fatta.")
        return 1
    voci = fratello_dati.voci(fratello)
    diverse = len({suoni(ipa) for _, ipa in voci})
    print("il lessico                 %d forme scritte, %d suoni diversi"
          % (len(voci), diverse))

    c = copertura(fratello, voci)
    dentro = c["parole"] - len(c["fuori"])
    print("copertura delle frasi vere %d parole su %d (%d%%)"
          % (dentro, c["parole"], 100 * dentro // c["parole"]))
    print("  fuori dal lessico        %s" % ", ".join(sorted(set(c["fuori"]))))
    print()
    print("SIMULAZIONE su %d parole, errori fabbricati a caso (seme %d)"
          % (min(CAMPIONE, diverse), SEME))
    print("%-7s %-37s %7s %9s %10s"
          % ("soglia", "caso", "giuste", "astenute", "sbagliate"))
    for soglia, prove in simula(voci).items():
        for nome, e in prove.items():
            giuste = "   -" if nome == "fuori lessico" else "%3.0f%%" % e["giuste"]
            print("%-7d %-37s %7s %8.0f%% %9.0f%%"
                  % (soglia, nome, giuste, e["astenute"], e["sbagliate"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
