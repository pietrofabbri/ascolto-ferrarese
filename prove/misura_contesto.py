#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quanto aiutano le parole accanto, quando il vincolo di lessico e' ambiguo.

**E' una simulazione, non un ascolto**: gli errori sono quelli fabbricati da
`misura_vincolo.py`, un suono sbagliato per parola, e la riga senza contesto e'
la stessa di quella tabella.

I dati, tenuti separati:

- **per imparare**: le locuzioni del glossario del fratello (voci di piu'
  parole, quasi tutte del Ferri). Non sono frasi: sono titoli di dizionario,
  lette con l'OCR. E' tutto il ferrarese di fila che la licenza lascia usare;
- **per scegliere** i tre numeri di `contesto.py` (`--scegli`): le stesse
  locuzioni, divise in cinque parti, imparando da quattro e provando sulla
  quinta;
- **per misurare**: coppie e proverbi, che non insegnano e non scelgono niente.
  Le locuzioni che ne ripetono un pezzo si tolgono prima di imparare.

Il confronto che conta non e' solo con «senza contesto»: una riga tiene la
frequenza delle parole e butta le coppie. Se rende uguale, il guadagno non
viene dal contesto ma dallo scommettere sulla parola comune.

Uso:
    PYTHONPATH=sorgenti python3 prove/misura_contesto.py            # la misura
    PYTHONPATH=sorgenti python3 prove/misura_contesto.py --scegli   # la scelta
"""
from __future__ import annotations

import os
import random
import re
import sys

import controlla_accoppiamento as patto
import lessico_del_fratello as fratello_dati
from ascolto import contesto as ctx
from ascolto.vincolo import Lessico, suoni
from misura_vincolo import SEME, sbaglia

ERRORI = 10          # quante volte si sbaglia ogni frase, come nell'altra misura
PARTI = 5
# La regola con cui `--scegli` decide, scritta prima di guardare i numeri: fra
# le scelte in cui almeno nove risposte aggiunte su dieci sono giuste, quella
# che ne aggiunge di piu' di giuste.
PRECISIONE = 0.9
MINIME = 50          # sotto queste risposte aggiunte la precisione e' un caso
PESI = (0.2, 1.0, 5.0, 25.0)
BASI = (0.01, 0.1, 1.0)
SICUREZZE = (0.5, 0.6, 0.7, 0.8, 0.9, 0.95)
# (nome, conta le coppie?, sicurezza). Le prime due sono uscite da `--scegli`,
# le altre fanno vedere che cosa succede a rischiare di piu', a pari sicurezza.
SCELTE = (("solo frequenza", False, ctx.SICUREZZA_FREQUENZA),
          ("contesto", True, ctx.SICUREZZA))
PROVATE = SCELTE + tuple((n, c, s) for s in (0.8, 0.5)
                         for n, c, _ in SCELTE)


def in_suoni(legge, testo: str) -> tuple:
    """Le parole di un testo, senza i pezzi elisi, come `parole_vere`."""
    fuori = [suoni(fratello_dati.suona(legge, p))
             for parola in fratello_dati.parole(testo)
             for p in parola.split("'") if len(p) > 1]
    return tuple(s for s in fuori if s)


def frasi_vere(fratello: str) -> list:
    """Le frasi per misurare, nell'ordine di `misura_vincolo.parole_vere`."""
    legge, _ = fratello_dati.moduli(fratello)
    frasi = [in_suoni(legge, v.get("ferrarese", ""))
             for nome in ("dati/coppie.jsonl", "dati/proverbi.jsonl")
             for v in patto._righe(os.path.join(fratello, nome))
             if v.get("varieta", "cittadino") == "cittadino"]
    return [f for f in frasi if f]


def ripete(locuzione: tuple, frase: tuple) -> bool:
    """Se sta tutta nella frase, o se ne ripete tre parole di fila."""
    n = min(3, len(locuzione))
    pezzi = {locuzione[i:i + n] for i in range(len(locuzione) - n + 1)}
    return any(frase[i:i + n] in pezzi for i in range(len(frase) - n + 1))


def locuzioni(fratello: str, vere: list) -> tuple:
    """(da imparare, quante tolte perche' ripetono una frase vera)."""
    legge, grafia = fratello_dati.moduli(fratello)
    fuori = {}
    for v in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        if v.get("varieta") != "cittadino":
            continue
        testo = v.get("ferrarese", "")
        if grafia.e_di_bigoni(v.get("fonte", "")):
            testo = grafia.da_bigoni(testo)
        # Virgole e parentesi separano varianti, non parole di fila.
        for pezzo in re.split(r"[,;:.()/=]|\s-|-\s", testo):
            frase = in_suoni(legge, pezzo)
            if len(frase) > 1:
                fuori[frase] = True
    tenute = [f for f in fuori if not any(ripete(f, v) for v in vere)]
    return tenute, len(fuori) - len(tenute)


def note(frasi: list, lessico: Lessico) -> list:
    """Le frasi, con `None` dove la parola non e' nel lessico."""
    return [[p if p in lessico.forme else None for p in f] for f in frasi]


def udite(frasi: list, inventario: list, volte: int) -> list:
    """(frase, frase udita male), `volte` per ogni frase.

    Gli errori si fabbricano nello stesso ordine di `misura_vincolo`, parola
    per parola: con le stesse frasi escono gli stessi casi.
    """
    caso = random.Random(SEME)
    fuori = []
    for frase in frasi:
        errori = [[sbaglia(p, inventario, caso) for _ in range(volte)]
                  for p in frase]
        fuori += [(frase, u) for u in zip(*errori)]
    return fuori


def conta(casi: list, esiti: list) -> list:
    """Per ogni caso [giuste, astenute, sbagliate]."""
    fuori = []
    for (frase, _), risposte in zip(casi, esiti):
        c = [0, 0, 0]
        for vera, e in zip(frase, risposte):
            c[1 if e["suoni"] is None else 0 if e["suoni"] == vera else 2] += 1
        fuori.append(c)
    return fuori


def somma(conti: list) -> list:
    return [sum(c[i] for c in conti) for i in range(3)]


def senza(lessico: Lessico, casi: list) -> list:
    return conta(casi, [[lessico.ascolta(p) for p in u] for _, u in casi])


def con(lessico: Lessico, casi: list, modello, sicurezza: float) -> list:
    return conta(casi, [ctx.ascolta_frase(lessico, u, modello, sicurezza)
                        for _, u in casi])


def forchetta(prima: list, dopo: list, volte: int) -> tuple:
    """Di quanto si spostano giuste e sbagliate, in punti, 95 volte su 100.

    Si ripescano le **frasi**, non le parole: dieci errori sulla stessa frase
    non sono dieci prove indipendenti.
    """
    gruppi = [(somma(prima[i:i + volte]), somma(dopo[i:i + volte]))
              for i in range(0, len(prima), volte)]
    caso = random.Random(SEME)
    giri = []
    for _ in range(1000):
        presi = [caso.choice(gruppi) for _ in gruppi]
        a, b = somma([p for p, _ in presi]), somma([d for _, d in presi])
        giri.append([100.0 * (b[i] - a[i]) / sum(a) for i in (0, 2)])
    estremi = []
    for i in (0, 1):
        ordinati = sorted(g[i] for g in giri)
        estremi.append((ordinati[25], ordinati[974]))
    return tuple(estremi)


def scegli(lessico: Lessico, frasi: list, inventario: list,
           coppie: bool = True) -> list:
    """(giuste aggiunte, sbagliate aggiunte, numeri) per ogni scelta."""
    frasi = list(frasi)
    random.Random(SEME).shuffle(frasi)
    parti = [frasi[i::PARTI] for i in range(PARTI)]
    prove = []
    for i, provata in enumerate(parti):
        casi = udite(provata, inventario, 1)
        prove.append((casi, somma(senza(lessico, casi)), note(
            [f for j, p in enumerate(parti) if j != i for f in p], lessico)))
    fuori = []
    # Senza coppie il peso della parola da sola non cambia niente.
    for peso in PESI if coppie else PESI[-1:]:
        for base in BASI:
            aggiunte = {s: [0, 0] for s in SICUREZZE}
            for casi, prima, impara in prove:
                modello = ctx.Contesto(impara, len(lessico.forme), peso, base,
                                       coppie)
                for s in SICUREZZE:
                    dopo = somma(con(lessico, casi, modello, s))
                    aggiunte[s][0] += dopo[0] - prima[0]
                    aggiunte[s][1] += dopo[2] - prima[2]
            fuori += [(g, sb, (peso, base, s))
                      for s, (g, sb) in aggiunte.items()]
    return fuori


def migliore(prove: list) -> tuple:
    """(prova, passa la regola?). Se nessuna passa, la piu' precisa."""
    prove = [p for p in prove if p[0] + p[1] >= MINIME]
    buone = [p for p in prove if p[0] >= PRECISIONE * (p[0] + p[1])]
    if buone:
        return max(buone, key=lambda p: (p[0], -p[1])), True
    return max(prove, key=lambda p: p[0] / (p[0] + p[1])), False


def impara_da(frasi: list, lessico: Lessico, coppie: bool) -> ctx.Contesto:
    return ctx.Contesto(note(frasi, lessico), len(lessico.forme),
                        coppie=coppie)


def tabella(lessico: Lessico, casi: list, impara: list) -> None:
    prima = senza(lessico, casi)
    totale = sum(somma(prima))
    print("%-34s %7s %9s %10s   %s" % ("", "giuste", "astenute", "sbagliate",
                                      "di quanto si sposta (95 su 100)"))

    def riga(nome, conti):
        g, a, s = somma(conti)
        fine = ""
        if conti is not prima:
            su, giu = forchetta(prima, conti, ERRORI)
            fine = "giuste %+.0f/%+.0f, sbagliate %+.0f/%+.0f" % (su + giu)
            p = somma(prima)
            fine += "; aggiunte %d+%d" % (g - p[0], s - p[2])
        print("%-34s %6.1f%% %8.1f%% %9.1f%%   %s"
              % (nome, 100.0 * g / totale, 100.0 * a / totale,
                 100.0 * s / totale, fine))
    riga("senza contesto", prima)
    for nome, coppie, sicurezza in PROVATE:
        riga("%s, sicurezza %g" % (nome, sicurezza),
             con(lessico, casi, impara_da(impara, lessico, coppie), sicurezza))


def main(argomenti: list) -> int:
    fratello = patto._fratello()
    if fratello is None:
        print("ERRORE: senza il repository fratello non c'e' lessico, e questa "
              "misura non e' stata fatta.")
        return 1
    voci = fratello_dati.voci(fratello)
    lessico = Lessico(voci)
    inventario = sorted({x for _, ipa, *_ in voci for x in suoni(ipa)})
    vere = frasi_vere(fratello)
    impara, tolte = locuzioni(fratello, vere)
    print("per imparare   %d locuzioni, %d parole (%d tolte: ripetono una frase "
          "vera)" % (len(impara), sum(map(len, impara)), tolte))
    if argomenti == ["--scegli"]:
        for nome, coppie in (("contesto", True), ("solo frequenza", False)):
            prove = scegli(lessico, impara, inventario, coppie)
            print()
            print("%-15s %5s %5s %9s %15s %18s %8s" % (
                nome, "peso", "base", "sicurezza", "giuste aggiunte",
                "sbagliate aggiunte", "su cento"))
            for g, s, numeri in prove:
                print("%-15s %5g %5g %9g %15d %18d %7.0f%%"
                      % (("",) + numeri + (g, s, 100.0 * g / max(1, g + s))))
            (g, s, numeri), passa = migliore(prove)
            print("%s: peso %g, base %g, sicurezza %g" % (
                ("scelta" if passa else
                 "NESSUNA PASSA LA REGOLA, la piu' precisa e'",) + numeri))
        return 0

    parole = [p for f in vere for p in f]
    coppie = {c for f in note(impara, lessico) for c in zip(f, f[1:])}
    vicine = [c for f in vere for c in zip(f, f[1:])]
    print("per misurare   %d frasi, %d parole; delle loro %d coppie di parole "
          "di fila, %d compaiono nelle locuzioni"
          % (len(vere), len(parole), len(vicine),
             sum(c in coppie for c in vicine)))
    casi = udite(vere, inventario, ERRORI)
    print()
    print("SIMULAZIONE, un suono sbagliato in ogni parola")
    tabella(lessico, casi, impara)
    caso = random.Random(SEME + 1)
    print()
    print("SIMULAZIONE, un suono sbagliato in una parola su tre")
    tabella(lessico, [(f, tuple(u if caso.random() < 1 / 3 else v
                                for v, u in zip(f, udita)))
                      for f, udita in casi], impara)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
