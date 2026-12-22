#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""La prima misura con audio vero: quanto fa finta il modello, da solo e no.

**Oggi non ha niente da misurare**, perche' `dati/audio.jsonl` del fratello e'
vuoto: lo dice ed esce con un errore. E' pronto per il primo brano.

Il modello acustico non sta qui e non ci entra. Si fa girare a parte, sul
computer di chi ha la registrazione, e si salva quello che ha scritto in un
file con una riga per brano, che resta fuori dal repository:

    {"id": "A0001", "testo": "quello che il modello ha scritto"}

Poi:

    PYTHONPATH=sorgenti python3 prove/misura_ascolto.py ASCOLTI.jsonl

Per ogni parola detta davvero (il `testo` del manifesto, trascritto da due
persone) si guarda che cosa e' arrivato, confrontando i suoni e non la grafia:

- **modello da solo**: giusta, **fa finta** (un'altra parola, detta senza
  avvertire) o persa (niente);
- **con il vincolo di lessico**: giusta, astenuta, sbagliata o persa.

Limiti: il testo del modello si legge con le regole del ferrarese, che non
sono quelle dell'italiano; e se il modello spezza o unisce le parole
l'allineamento ne risente. Si misurano solo i brani della varieta' del
lessico; gli altri vengono elencati, non contati.
"""
from __future__ import annotations

import os
import sys

import controlla_accoppiamento as patto
import lessico_del_fratello as fratello_dati
from ascolto.vincolo import Lessico, distanza, suoni


def allinea(dette: list, udite: list) -> list:
    """Coppie (detta, udita); `None` dove una delle due manca.

    Cambiare una parola costa quanto i suoni che cambiano, fra 0 e 1; toglierla
    o aggiungerla costa 0,6: cosi' due parole senza niente in comune restano
    una persa e una inventata solo se conviene davvero.
    """
    salto = 0.6
    n, m = len(dette), len(udite)
    costo = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n + 1):
        for j in range(m + 1):
            if i == 0 or j == 0:
                costo[i][j] = salto * (i + j)
                continue
            a, b = dette[i - 1], udite[j - 1]
            cambio = distanza(a, b) / max(len(a), len(b), 1)
            costo[i][j] = min(costo[i - 1][j - 1] + cambio,
                              costo[i - 1][j] + salto,
                              costo[i][j - 1] + salto)
    coppie = []
    i, j = n, m
    while i or j:
        if i and j:
            a, b = dette[i - 1], udite[j - 1]
            cambio = distanza(a, b) / max(len(a), len(b), 1)
            if abs(costo[i][j] - costo[i - 1][j - 1] - cambio) < 1e-9:
                coppie.append((a, b))
                i, j = i - 1, j - 1
                continue
        if i and abs(costo[i][j] - costo[i - 1][j] - salto) < 1e-9:
            coppie.append((dette[i - 1], None))
            i -= 1
        else:
            coppie.append((None, udite[j - 1]))
            j -= 1
    return coppie[::-1]


def confronta(brani: list, ascolti: dict, lessico: Lessico, suona) -> dict:
    """I conti su tutti i brani. `suona` va dalla parola scritta all'IPA."""
    def in_suoni(testo):
        return [suoni(suona(p)) for p in fratello_dati.parole(testo)]

    solo = {"giuste": 0, "fa finta": 0, "perse": 0}
    vincolo = {"giuste": 0, "astenute": 0, "sbagliate": 0, "perse": 0}
    dette = inventate = 0
    for brano in brani:
        for detta, udita in allinea(in_suoni(brano["testo"]),
                                    in_suoni(ascolti[brano["id"]])):
            if detta is None:
                inventate += 1
                continue
            dette += 1
            if udita is None:
                solo["perse"] += 1
                vincolo["perse"] += 1
                continue
            solo["giuste" if udita == detta else "fa finta"] += 1
            scelta = lessico.ascolta(udita)["suoni"]
            vincolo["astenute" if scelta is None else
                    "giuste" if scelta == detta else "sbagliate"] += 1
    return {"dette": dette, "inventate": inventate, "modello da solo": solo,
            "con il vincolo": vincolo}


def main(argomenti: list) -> int:
    if len(argomenti) != 1:
        print("Uso: PYTHONPATH=sorgenti python3 prove/misura_ascolto.py "
              "ASCOLTI.jsonl")
        return 2
    fratello = patto._fratello()
    if fratello is None:
        print("ERRORE: senza il repository fratello non ci sono ne' i brani "
              "ne' il lessico.")
        return 1
    manifesto = patto._righe(os.path.join(fratello, "dati/audio.jsonl"))
    if not manifesto:
        print("MISURA NON FATTA: nel manifesto non c'e' nessun brano. Prima "
              "serve una registrazione: vedi registrazioni/PROTOCOLLO.md.")
        return 1
    ascolti = {a["id"]: a["testo"] for a in patto._righe(argomenti[0])}

    brani = []
    for brano in manifesto:
        motivo = ""
        if not brano.get("consenso"):
            motivo = "senza consenso: non si usa"
        elif brano.get("varieta") != "cittadino":
            motivo = "varieta' %s, il lessico e' cittadino" % brano.get("varieta")
        elif brano["id"] not in ascolti:
            motivo = "il modello non l'ha ascoltato"
        if motivo:
            print("fuori dalla misura  %s  %s" % (brano["id"], motivo))
        else:
            brani.append(brano)
    if not brani:
        print("MISURA NON FATTA: nessun brano utilizzabile.")
        return 1

    legge, _ = fratello_dati.moduli(fratello)
    e = confronta(brani, ascolti, Lessico(fratello_dati.voci(fratello)),
                  lambda p: fratello_dati.suona(legge, p))
    if not e["dette"]:
        print("MISURA NON FATTA: i brani non hanno una trascrizione.")
        return 1
    print("brani %d, parole dette %d, parole inventate dal modello %d"
          % (len(brani), e["dette"], e["inventate"]))
    for nome in ("modello da solo", "con il vincolo"):
        print("%-16s %s" % (nome, "  ".join(
            "%s %d (%.0f%%)" % (k, v, 100.0 * v / e["dette"])
            for k, v in e[nome].items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
