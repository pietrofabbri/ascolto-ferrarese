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

Poi le due domande sul lessico, sulle parole delle frasi vere invece che su
parole pescate a caso: **conviene allargarlo** con forme ricavate da una
regola, e **conviene scegliere la parola piu' comune** quando e' ambiguo?

Uso:
    PYTHONPATH=sorgenti python3 prove/misura_vincolo.py
"""
from __future__ import annotations

import io
import json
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
    note = {suoni(ipa) for _, ipa, *_ in voci}
    totale, fuori = 0, []
    for nome in ("dati/coppie.jsonl", "dati/proverbi.jsonl"):
        for voce in patto._righe(os.path.join(fratello, nome)):
            if voce.get("varieta", "cittadino") != "cittadino":
                continue
            for parola in fratello_dati.parole(voce.get("ferrarese", "")):
                totale += 1
                pezzi = [p for p in parola.split("'") if len(p) > 1]
                if any(suoni(fratello_dati.suona(legge, p)) not in note
                       for p in pezzi) \
                        and suoni(fratello_dati.suona(legge, parola)) not in note:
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


def parole_vere(fratello: str) -> list:
    """I suoni delle parole delle frasi vere, senza i pezzi elisi."""
    legge, _ = fratello_dati.moduli(fratello)
    fuori = []
    for nome in ("dati/coppie.jsonl", "dati/proverbi.jsonl"):
        for voce in patto._righe(os.path.join(fratello, nome)):
            if voce.get("varieta", "cittadino") != "cittadino":
                continue
            for parola in fratello_dati.parole(voce.get("ferrarese", "")):
                fuori += [suoni(fratello_dati.suona(legge, p))
                          for p in parola.split("'") if len(p) > 1]
    return [s for s in fuori if s]


def pesi_italiani(fratello: str) -> dict:
    """Quanto e' comune ogni suono, dalla frequenza della parola italiana.

    E' un ripiego: e' la frequenza dell'italiano dei sottotitoli, non del
    ferrarese parlato, che nessuno ha contato.
    """
    legge, grafia = fratello_dati.moduli(fratello)
    comuni = fratello_dati.frequenze(fratello)
    pesi = {}
    coppie = []
    for v in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        forma = v.get("ferrarese", "")
        if grafia.e_di_bigoni(v.get("fonte", "")):
            forma = grafia.da_bigoni(forma)
        coppie.append((forma, fratello_dati._italiano(v)))
    for v in patto._righe(os.path.join(fratello, "dati/verbi.jsonl")):
        coppie.append((v["forma"], v.get("italiano", "").lower()))
    with io.open(os.path.join(fratello, "dati/grammatica.json"),
                 encoding="utf-8") as f:
        grammatica = json.load(f)
    for v in grammatica["parole"]:
        coppie.append((v["ferrarese"], v["italiano"]))
    for v in grammatica["articoli"]:
        coppie.append((v.get("consonante") or "", v["italiano"]))
    for forma, italiano in coppie:
        forma = forma.strip().lower()
        if italiano in comuni and fratello_dati.parole(forma) == [forma]:
            s = suoni(fratello_dati.suona(legge, forma))
            pesi[s] = max(pesi.get(s, 0), comuni[italiano])
    return pesi


def prova_femminili(fratello: str) -> tuple:
    """(tornano, confronti): la regola dei femminili contro il glossario.

    Si guardano le coppie italiane -o/-a che il glossario ha tutt'e due, e si
    chiede se il maschile ferrarese piu' `a` ha il suono del femminile. Un
    confronto che non torna puo' essere la regola che sbaglia, ma anche due
    parole diverse o un errore di scansione: il numero e' un minimo.
    """
    legge, grafia = fratello_dati.moduli(fratello)
    per_italiano = {}
    for v in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        forma = v.get("ferrarese", "")
        if grafia.e_di_bigoni(v.get("fonte", "")):
            forma = grafia.da_bigoni(forma)
        forma = forma.strip().lower()
        if fratello_dati.parole(forma) == [forma]:
            per_italiano.setdefault(fratello_dati._italiano(v),
                                    set()).add(forma)

    def tutti(forme):
        return {suoni(fratello_dati.suona(legge, f)) for f in forme if f} - {()}
    tornano = confronti = 0
    for italiano, forme in per_italiano.items():
        if italiano.endswith("o") and italiano[:-1] + "a" in per_italiano:
            ricavati = tutti(fratello_dati.femminile(f) for f in forme)
            if ricavati:
                confronti += 1
                tornano += bool(ricavati &
                                tutti(per_italiano[italiano[:-1] + "a"]))
    return tornano, confronti


def prova(lessico: Lessico, casi: list, senza: bool = False,
          **scelta) -> dict:
    """Giuste, astenute e sbagliate, in percentuale. `casi`: (vera, udita)."""
    conto = {"giuste": 0, "astenute": 0, "sbagliate": 0}
    for vera, udita in casi:
        esito = lessico.ascolta(udita, senza=vera if senza else None,
                                **scelta)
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
    tutte = sorted({suoni(ipa) for _, ipa, *_ in voci})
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
    tranne = fratello_dati.testi_veri(fratello)
    voci = fratello_dati.voci(fratello, tranne=tranne)
    diverse = len({suoni(ipa) for _, ipa, *_ in voci})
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

    print()
    tornano, confronti = prova_femminili(fratello)
    print("la regola dei femminili    torna in %d confronti su %d"
          % (tornano, confronti))
    print()
    vere = parole_vere(fratello)
    caso = random.Random(SEME)
    inventario = sorted({x for _, ipa, *_ in voci for x in suoni(ipa)})
    # Gli stessi errori per tutti i lessici, dieci per parola.
    udite = [(s, sbaglia(s, inventario, caso)) for s in vere
             for _ in range(10)]
    print("SIMULAZIONE sulle %d parole delle frasi vere, un suono sbagliato, "
          "soglia 1" % len(vere))
    print("%-34s %7s %9s %7s %9s %10s" % ("lessico", "suoni", "copertura",
                                          "giuste", "astenute", "sbagliate"))

    def riga(nome, lessico, **scelta):
        e = prova(lessico, udite, **scelta)
        dentro = sum(s in lessico.forme for s in vere)
        print("%-34s %7d %8.0f%% %6.0f%% %8.0f%% %9.0f%%"
              % (nome, len(lessico.forme), 100.0 * dentro / len(vere),
                 e["giuste"], e["astenute"], e["sbagliate"]))
    normale = None
    for nome, derivate in (("solo le voci", ()),
                           ("+ parole dalle locuzioni", ()),
                           ("+ femminili comuni (di norma)", ("femminili",)),
                           ("+ femminili e plurali", ("femminili", "plurali")),
                           ("+ femminili, plurali e verbi",
                            fratello_dati.DERIVATE)):
        lessico = Lessico(fratello_dati.voci(
            fratello, derivate=derivate, locuzioni=nome != "solo le voci",
            tranne=tranne))
        if derivate == fratello_dati.DI_NORMA:
            normale = lessico
        riga(nome, lessico)
    pesi = pesi_italiani(fratello)
    for scarto in (100, 10, 2):
        riga("di norma, la piu' comune %dx" % scarto, normale, pesi=pesi,
             scarto=scarto)
    quante = sorted(len(normale.vicine(udita)) for _, udita in udite)
    print("candidate entro la soglia: meta' delle volte sono %d o piu'"
          % quante[len(quante) // 2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
