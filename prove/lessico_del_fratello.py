# -*- coding: utf-8 -*-
"""Il lessico del vincolo, letto dai dati del repository fratello.

Tre scelte, tutte dichiarate:

- solo la varieta' chiesta (di norma `cittadino`, come il traduttore);
- le voci di Bigoni passano da `grafia.da_bigoni`, perche' il glossario le
  tiene nella grafia della fonte;
- entrano le parole singole con le loro varianti, le forme coniugate di
  `dati/verbi.jsonl` e le parole della grammatica (articoli, pronomi,
  preposizioni) di `dati/grammatica.json`, che nel glossario non ci sono. Le
  locuzioni no: il vincolo sceglie una parola.
"""
from __future__ import annotations

import io
import json
import os
import re
import sys

import controlla_accoppiamento as patto
from ascolto.vincolo import suoni


def moduli(fratello: str) -> tuple:
    """I moduli `legge` e `grafia` del fratello."""
    percorso = os.path.join(fratello, "sorgenti")
    if percorso not in sys.path:
        sys.path.insert(0, percorso)
    from traduttore import grafia, legge
    return legge, grafia


def parole(testo: str) -> list:
    """Le parole di una frase. L'apostrofo resta dentro: `n'agh` e' una."""
    testo = (testo or "").lower().replace("’", "'")
    return [p for p in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*'?", testo) if p]


def _della_grammatica(fratello: str) -> list:
    """Articoli, parole grammaticali e pronomi atoni, come li scrive il file."""
    with io.open(os.path.join(fratello, "dati/grammatica.json"),
                 encoding="utf-8") as f:
        dati = json.load(f)
    forme = [a.get(k, "") for a in dati["articoli"]
             for k in ("consonante", "vocale")]
    forme += [p.get("ferrarese", "") for p in dati["parole"]]
    forme += [p.get("a_cons", "")
              for p in dati["pronomi_atoni"]["forme"].values()]
    return forme


def voci(fratello: str, varieta: str = "cittadino") -> list:
    """Le coppie (forma, IPA) del lessico, senza doppioni."""
    legge, grafia = moduli(fratello)
    grezze = []
    for voce in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        if voce.get("varieta") != varieta:
            continue
        for forma in [voce.get("ferrarese", "")] + voce.get("varianti", []):
            if grafia.e_di_bigoni(voce.get("fonte", "")):
                forma = grafia.da_bigoni(forma)
            grezze.append(forma)
    if varieta == "cittadino":
        # Verbi e grammatica il fratello li da' per il ferrarese di citta'.
        grezze += [v.get("forma", "") for v in patto._righe(
            os.path.join(fratello, "dati/verbi.jsonl"))]
        grezze += _della_grammatica(fratello)
    forme = set()
    for forma in grezze:
        forma = (forma or "").strip().lower().replace("’", "'")
        # Le forme elise (`l'`, `d'`) da sole non sono una parola udibile.
        if parole(forma) == [forma] and not forma.endswith("'"):
            forme.add(forma)
    lette = [(f, legge.leggi(f)["ipa"]) for f in sorted(forme)]
    # `legge` non sa leggere qualche forma (per esempio `ha`) e risponde con
    # una trascrizione vuota: senza suono il vincolo non puo' cercarla.
    return [(f, ipa) for f, ipa in lette if suoni(ipa)]
