#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Scrive `sito/domande.js`: quello che il sito fa correggere e pronunciare.

Le traduzioni da correggere sono quelle che il traduttore dà **oggi**: si
leggono dalla pagina di revisione del repository fratello, che le contiene già
calcolate, con l'elenco delle parole che non sa (`b`). Gli id delle domande
restano i suoi, così una risposta torna al posto giusto.

    python3 sito/costruisci_domande.py [CARTELLA_DEL_TRADUTTORE]
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import subprocess
import sys
import zlib

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(QUI)
USCITA = os.path.join(QUI, "domande.js")

# tema di domande.json -> titolo che si legge sul telefono
SITUAZIONI = [("a casa", "In casa"), ("a tavola", "A tavola"),
              ("in famiglia", "In famiglia"), ("in giro", "In giro"),
              ("il tempo", "Il tempo che fa"), ("parlare", "Due chiacchiere"),
              ("stati d'animo", "Come mi sento"), ("il lavoro", "Il lavoro")]
# Doppioni e parole che da sole non si capiscono, o che non si chiedono a casa.
SALTA = {"giu", "te", "sparato", "vale", "presa"}


def righe_jsonl(percorso: str) -> list:
    with io.open(percorso, encoding="utf-8") as f:
        return [json.loads(r) for r in f if r.startswith("{")]


def revisione(fratello: str) -> dict:
    """I gruppi della pagina di revisione, chiave -> domande."""
    with io.open(os.path.join(fratello, "web", "revisione.html"),
                 encoding="utf-8") as f:
        pagina = f.read()
    blocco = re.search(r'type="application/x-deflate-base64">(.*?)</script>',
                       pagina, re.S).group(1)
    grezzo = base64.b64decode(blocco)
    try:
        testo = zlib.decompress(grezzo)
    except zlib.error:
        testo = zlib.decompress(grezzo, -15)
    return {g["chiave"]: g["domande"]
            for g in json.loads(testo)["revisione"]["gruppi"]}


def maiuscola(t: str) -> str:
    return t[:1].upper() + t[1:]


def leggibile(forma: str) -> str:
    """Le lettere da linguisti (η, ž, k), scritte come le legge chiunque."""
    for da, a in (("η", "n"), ("ž", "z"), ("Ž", "Z"), ("ke", "che"),
                  ("ki", "chi"), ("k", "c")):
        forma = forma.replace(da, a)
    return forma


def domanda(d: dict) -> dict:
    riga = {"id": d["id"], "i": maiuscola(d["it"]), "p": maiuscola(d["p"])}
    if d.get("b"):
        riga["b"] = d["b"]
    return riga


def costruisci(fratello: str) -> dict:
    g = revisione(fratello)
    correggi = [{"titolo": titolo, "righe": [
        domanda(d) for d in g["situazioni"] if d.get("t") == tema]}
        for tema, titolo in SITUAZIONI]
    correggi.append({"titolo": "Frasi di tutti i giorni",
                     "righe": [domanda(d) for d in g["frasi"]]})
    correggi.append({"titolo": "Parole di cui dubito", "righe": [
        domanda(d) for d in g["dubbie"] if d["it"] not in SALTA]})
    correggi.append({"titolo": "Uno e tanti", "righe": [
        domanda(d) for d in g["plurali"]]})

    # Da pronunciare: solo forme che vengono da una fonte o da un giudizio.
    with io.open(os.path.join(RADICE, "registrazioni", "pagina.html"),
                 encoding="utf-8") as f:
        scheda = re.findall(r'<li data-id="(\w+)" data-parte="(\w)">([^<]+)<',
                            f.read())
    coppie = {c["id"]: c for c in righe_jsonl(
        os.path.join(fratello, "dati", "coppie.jsonl"))}
    voci = {v["id"]: v for v in righe_jsonl(
        os.path.join(fratello, "dati", "glossario.jsonl"))}
    parole, frasi, modi = [], [], []
    for codice, parte, italiano in scheda:
        if codice in coppie:
            (frasi if parte == "A" else modi).append(
                {"id": codice, "i": italiano,
                 "p": maiuscola(coppie[codice]["ferrarese"])})
        elif codice in voci:
            parole.append({"id": codice, "i": italiano,
                           "p": maiuscola(leggibile(voci[codice]["ferrarese"]))})
    femminili = [{"id": "G-" + x["italiano"], "i": maiuscola(x["italiano"]),
                  "p": maiuscola(x["femminile"] if x["esito"] == "si"
                                 else x["dice"][-1])}
                 for x in righe_jsonl(os.path.join(
                     RADICE, "prove", "giudizi_femminili.jsonl"))]
    pronuncia = [{"titolo": "Parole di casa", "righe": parole},
                 {"titolo": "Parole al femminile", "righe": femminili},
                 {"titolo": "Frasi corte", "righe": frasi},
                 {"titolo": "Modi di dire", "righe": modi}]
    commit = subprocess.run(["git", "-C", fratello, "rev-parse", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    return {"traduttore": commit, "correggi": correggi, "pronuncia": pronuncia}


if __name__ == "__main__":
    dove = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(RADICE), "traduttore-ferrarese")
    dati = costruisci(dove)
    with io.open(USCITA, "w", encoding="utf-8") as f:
        f.write("// Generato da sito/costruisci_domande.py: non si modifica a mano.\n"
                "window.DOMANDE = " + json.dumps(dati, ensure_ascii=False,
                                                 separators=(",", ":")) + ";\n")
    for parte in ("correggi", "pronuncia"):
        print(parte, [(x["titolo"], len(x["righe"])) for x in dati[parte]])
