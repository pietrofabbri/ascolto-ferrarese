#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Quanto sbaglia l'orecchio, su parole che dei fonetisti hanno gia' scritto.

    python3 strumenti/fonetica/misura_modello.py BANCO.json [--solo-primo]

`BANCO.json` e' un elenco di {"id", "lingua", "ipa", "file"}; con piu' letture
ammesse si separano con `|`. Come si ottiene quello usato in `MISURE.md` e'
scritto li'. Le lingue si dividono in due meta', sempre le stesse: su `scelta`
si scelgono pesi e soglie, su `prova` si guarda se valgono. **Il numero da
citare e' quello di `prova`.** Cinque misure:

1. **suoni**: quanti ne sbaglia la trascrizione, e quanto ci si puo' fidare
   quando i modelli sono d'accordo;
2. **fine**: quante volte perde la consonante in fondo alla parola;
3. **letture**: fra due suoni che si confondono, quante volte sceglie quello
   scritto dal fonetista;
4. **parole**: se il lessico fosse l'elenco delle parole del banco, quante ne
   riconosce, e quante ne inventa quando la parola giusta non c'e';
5. **altra parola**: quanto e' tirata la parola giusta, e quanto una sbagliata.
"""
from __future__ import annotations

import collections
import json
import multiprocessing
import os
import sys
import zlib

QUI = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [QUI, os.path.join(QUI, "..", "..", "sorgenti")]

from ascolto import udito                                        # noqa: E402
from ascolto.vincolo import distanza                             # noqa: E402

COPPIE = [("s", "z"), ("s", "ʃ"), ("s", "ts"), ("s", "θ"), ("z", "ð"),
          ("z", "dz"), ("ts", "tʃ"), ("e", "ɛ"), ("o", "ɔ")]
SOGLIE = [(s, m) for s in (0.2, 0.3, 0.4, 0.5, 0.8, 1.2)
          for m in (0.0, 0.2, 0.3, 0.5)]


def stringi(suoni) -> tuple:
    return tuple(udito.senza_doppie(udito.stesse_vocali(suoni)))


def meta(voce: dict) -> str:
    if voce["lingua"] != "vox":
        return voce["lingua"]
    return "scelta" if zlib.crc32(voce["id"][:3].encode()) % 2 else "prova"


def esamina(lavoro: tuple) -> dict:
    voce, orecchie, aperte, lessico = lavoro
    a = udito.Ascolto(orecchie, aperte)
    uditi = stringi(a.uditi)
    veri = [udito.senza_doppie(udito.spezza(i)) for i in voce["ipa"].split("|")]
    vero = min(veri, key=lambda v: distanza(stringi(v), uditi))
    fuori = {"meta": meta(voce), "errori": distanza(stringi(vero), uditi),
             "lunga": len(stringi(vero)), "accordo": a.accordo,
             "fine": (vero[-1], uditi[-1:] == stringi(vero)[-1:]),
             "coppie": [], "vero": stringi(vero)}
    if len(veri) == 1:
        for k, suono in enumerate(vero):
            for c in COPPIE:
                if suono in c:
                    altro = c[1 - c.index(suono)]
                    voti = a.confronta([vero, vero[:k] + [altro] + vero[k + 1:]])
                    if voti:
                        fuori["coppie"].append((c, suono, voti[0][1] == vero,
                                                voti[0][0] >= 0.9))
    if lessico:
        # Le voci del lessico passano da `semivocali`, come nel programma.
        voci = {tuple(udito.semivocali(v)): 1 for v in lessico}
        fuori["vero"] = tuple(udito.semivocali(stringi(vero)))
        fuori["voti"] = a.riconosci(voci)[:4]
        fuori["scarto"] = a.scarto(vero)
        # Una parola lunga uguale, presa a caso ma sempre la stessa.
        uguali = [v for v in lessico if len(v) == len(stringi(vero))
                  and v != stringi(vero)]
        if uguali:
            fuori["altra"] = a.scarto(uguali[
                zlib.crc32(voce["id"].encode()) % len(uguali)])
    return fuori


def cento(a: float, b: float) -> str:
    return "%3.0f%%" % (100 * a / b) if b else "  - "


def stampa(nome: str, r: list) -> None:
    n = len(r)
    d = [x for x in r if x["accordo"]]
    print("%s (%d parole)" % (nome.upper(), n))
    print("  suoni sbagliati %.1f%%   parole senza errori %s" % (
        100 * sum(x["errori"] for x in r) / sum(x["lunga"] for x in r),
        cento(sum(not x["errori"] for x in r), n)))
    print("  modelli d'accordo %s, e allora senza errori %s" % (
        cento(len(d), n), cento(sum(not x["errori"] for x in d), len(d))))
    fini = collections.defaultdict(list)
    for x in r:
        fini[x["fine"][0]].append(x["fine"][1])
    print("  in fondo alla parola: " + "   ".join("/%s/ %s (%d)" % (
        s, cento(sum(fini[s]), len(fini[s])), len(fini[s]))
        for s in "rnl" if fini[s]))
    # Nei due versi, separati: se uno dei due suoni e' raro, il numero unico
    # nasconde che non lo si sente mai (succede con /dz/).
    for c in COPPIE:
        for vero in c:
            voti = [(g, s) for x in r for q, v, g, s in x["coppie"]
                    if (q, v) == (c, vero)]
            if voti:
                sicuri = [g for g, s in voti if s]
                print("  %-9s detto /%s/: giuste %s (%d)   se sicuro %s (%d)" % (
                    "%s o %s" % c, vero, cento(sum(g for g, _ in voti),
                    len(voti)), len(voti), cento(sum(sicuri), len(sicuri)),
                    len(sicuri)))
    if "voti" not in r[0]:
        return
    for soglia, margine in SOGLIE:
        conti = collections.Counter()
        for x in r:
            for senza in (False, True):
                w = [v for v in x["voti"] if not (senza and v[1] == x["vero"])]
                if w and w[0][0] <= soglia and (
                        len(w) < 2 or w[1][0] - w[0][0] >= margine):
                    conti["finte" if senza else "giuste"
                          if w[0][1] == x["vero"] else "sbagliate"] += 1
        print("  scarto %.1f margine %.1f:  giuste %s  sbagliate %s  "
              "inventate se manca %s" % (soglia, margine, *(
                  cento(conti[k], n) for k in ("giuste", "sbagliate", "finte"))))
    for soglia in (1.0, 1.5, 2.0, 2.5, 3.0):
        print("  sembra un'altra parola sopra %.1f:  la giusta %s  una a caso %s"
              % (soglia, cento(sum(x["scarto"] > soglia for x in r), n), cento(
                  sum(x["altra"] > soglia for x in r if "altra" in x),
                  sum("altra" in x for x in r))))


def main(argomenti: list) -> int:
    import modello
    percorsi = [a for a in argomenti if not a.startswith("--")]
    with open(percorsi[0], encoding="utf-8") as f:
        banco = [v for v in json.load(f) if v.get("ipa")]
    orecchio = modello.Orecchio(modelli=modello.quali()[
        :1 if "--solo-primo" in argomenti else None])
    lessico = sorted({stringi(udito.spezza(i)) for v in banco
                      for i in v["ipa"].split("|")})
    if "--senza-parole" in argomenti:
        lessico = []

    def lavori():
        for voce in banco:
            yield (voce, orecchio.ascolta(modello.leggi_audio(voce["file"])),
                   orecchio.aperte, lessico)

    risultati = collections.defaultdict(list)
    with multiprocessing.get_context("spawn").Pool(
            max(1, (os.cpu_count() or 2) - 2)) as gruppo:
        for r in gruppo.imap_unordered(esamina, lavori(), chunksize=4):
            risultati[r["meta"]].append(r)
    for nome in sorted(risultati):
        stampa(nome, risultati[nome])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
