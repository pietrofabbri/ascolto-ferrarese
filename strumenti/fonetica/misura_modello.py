#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quanto sbaglia l'orecchio, su parole che dei fonetisti hanno gia' scritto.

    python3 strumenti/fonetica/misura_modello.py BANCO.json

`BANCO.json` e' un elenco di {"id", "lingua", "ipa", "file"}; con piu' letture
ammesse si separano con `|`. Come si ottiene quello usato in `MISURE.md` e'
scritto li'. Tre misure:

1. **suoni**: quanti suoni sbaglia la trascrizione libera;
2. **letture**: dove la grafia ha un dubbio (/s/ o /z/, /e/ o /ɛ/, /o/ o /ɔ/),
   quante volte il confronto sceglie il suono scritto dal fonetista, e quante
   volte lo sceglie chi legge solo la trascrizione libera;
3. **parole**: se il lessico fosse l'elenco delle parole del banco, quante ne
   riconosce, e quante ne inventa quando la parola giusta non c'e'.
"""
from __future__ import annotations

import collections
import json
import os
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [QUI, os.path.join(QUI, "..", "..", "sorgenti")]

from ascolto import udito                                        # noqa: E402
from ascolto.vincolo import distanza                             # noqa: E402
import modello                                                   # noqa: E402

COPPIE = [("s", "z"), ("e", "ɛ"), ("o", "ɔ"), ("s", "ts"), ("z", "dz"),
          ("s", "θ"), ("z", "ð"), ("s", "ʃ"), ("ts", "tʃ")]


def stringi(suoni: list) -> tuple:
    """Senza doppie e senza distinguere le vocali aperte, come `vincolo`."""
    fuori = []
    for s in suoni:
        s = {"ɛ": "e", "ɔ": "o"}.get(s, s)
        if not fuori or fuori[-1] != s:
            fuori.append(s)
    return tuple(fuori)


def senza_doppie(suoni: list) -> list:
    return [s for k, s in enumerate(suoni) if not k or suoni[k - 1] != s]


def main(argomenti: list) -> int:
    with open(argomenti[0], encoding="utf-8") as f:
        banco = [v for v in json.load(f) if v.get("ipa")]
    orecchio = modello.Orecchio()
    gruppi = udito.classi(orecchio.simboli)
    errori = collections.defaultdict(lambda: [0, 0, 0, 0])
    coppie = {c: [0, 0, 0, 0] for c in COPPIE}
    sicure = {c: [0, 0] for c in COPPIE}
    prove = []
    for voce in banco:
        tabella = orecchio.ascolta(modello.leggi_audio(voce["file"]))
        segni = [s for s, _ in udito.libera(tabella, orecchio.simboli)]
        uditi = senza_doppie(udito.ridotta(segni))
        veri = [senza_doppie(udito.spezza(i)) for i in voce["ipa"].split("|")]
        vero = min(veri, key=lambda v: distanza(stringi(v), stringi(uditi)))
        d = distanza(stringi(vero), stringi(uditi))
        conto = errori[voce["lingua"]]
        conto[0] += d
        conto[1] += len(stringi(vero))
        conto[2] += d == 0
        conto[3] += 1
        prove.append((voce, tabella, uditi, vero))
        if len(veri) > 1:
            continue
        for k, suono in enumerate(vero):
            for coppia in COPPIE:
                if suono not in coppia:
                    continue
                altro = coppia[1 - coppia.index(suono)]
                falso = vero[:k] + [altro] + vero[k + 1:]
                voti = udito.confronta(tabella, gruppi, [vero, falso])
                if not voti:
                    continue
                dove = coppie[coppia]
                dove[0] += voti[0][1] == vero
                dove[1] += 1
                if voti[0][0] >= 0.9:
                    sicure[coppia][0] += voti[0][1] == vero
                    sicure[coppia][1] += 1
                if suono in uditi or altro in uditi:
                    dove[2] += suono in uditi and altro not in uditi
                    dove[3] += 1
    print("SUONI")
    for lingua, (d, n, giuste, parole) in sorted(errori.items()):
        print("  %-6s errore %4.1f%%   parole senza errori %3.0f%%   (%d)" % (
            lingua, 100 * d / n, 100 * giuste / parole, parole))
    print("LETTURE, fra due suoni (a caso: 50%)")
    for c in COPPIE:
        g, n, gl, nl = coppie[c]
        if n:
            print("  /%s/ o /%s/   confronto %3.0f%% (%d)   se sicuro %3.0f%% "
                  "(%d)   solo libera %3.0f%% (%d)" % (
                      "/%s/ o /%s/" % c, 100 * g / n, n,
                      100 * sicure[c][0] / max(1, sicure[c][1]), sicure[c][1],
                      100 * gl / max(1, nl), nl))
    if "--senza-parole" in argomenti:
        return 0
    lessico = collections.defaultdict(set)
    for voce, _, _, vero in prove:
        lessico[stringi(vero)].add(voce["id"])
    print("PAROLE, su un lessico di %d" % len(lessico))
    casi = []
    for voce, tabella, uditi, vero in prove:
        uditi = list(stringi(uditi))
        v = udito.riconosci(tabella, gruppi, uditi, lessico)
        casi.append((stringi(vero), v))
    for soglia in (0.3, 0.5, 0.8, 1.2, 2.0, 99):
        for margine in (0.0, 0.2, 0.5):
            giuste = sbagliate = finte = 0
            for vero, v in casi:
                for senza in (False, True):
                    w = [x for x in v if not (senza and x[1] == vero)]
                    if not w or w[0][0] > soglia or (
                            len(w) > 1 and w[1][0] - w[0][0] < margine):
                        continue
                    if senza:
                        finte += 1
                    elif w[0][1] == vero:
                        giuste += 1
                    else:
                        sbagliate += 1
            n = len(casi)
            print("  scarto fino a %4.1f, margine %.1f:  giuste %3.0f%%  "
                  "sbagliate %3.0f%%  inventate se manca %3.0f%%" % (
                      soglia, margine, 100 * giuste / n, 100 * sbagliate / n,
                      100 * finte / n))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
