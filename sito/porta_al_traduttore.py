#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Dal server al traduttore: le risposte diventano correzioni, le voci file.

Claude legge il server con il connettore Supabase e salva la risposta in un
file. Questo programma la apre e scrive, in una cartella **fuori dai
repository**:

- `correzioni.jsonl`, da importare nel traduttore con
  `python3 -m traduttore.cli correzioni importa FILE --origine "sito"`;
- `da_guardare.jsonl`: le parole libere senza italiano, le voci senza scritto,
  i «non lo so». Non diventano dati da sole;
- `voci/`: un file audio per ogni registrazione, e `voci.jsonl`, che dice di
  ognuno la parola, la proposta letta e chi parla (per `strumenti/fonetica`).

    python3 sito/porta_al_traduttore.py RISPOSTA.json CARTELLA

La domanda da fare al server la stampa `--sql`. Il nome di chi parla non esce
dal server: nelle correzioni compare solo l'etichetta (`parlante-1a2b3c4d`).
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import sys

SQL = """select json_agg(x) as righe from (
  select 'parlante-' || left(i.id::text, 8) as chi, i.varieta, r.id, r.parte, r.domanda,
         r.italiano, r.proposta, r.ferrarese, r.esito, r.quando::date as data,
         v.tipo, v.durata, v.avvisi, encode(v.dati, 'base64') as voce
  from raccolta.risposte r join raccolta.inviti i on i.id = r.invito
  left join raccolta.voci v on v.invito = r.invito and v.id = r.id
  where r.lavorata is null and i.chi not ilike 'prova%'
  order by r.quando limit 100) x;"""
# Dopo averle importate:
FATTE = """update raccolta.risposte set lavorata = now()
where lavorata is null and ricevuta <= '<ora della lettura>';"""

ESTENSIONI = {"webm": "webm", "ogg": "ogg", "mp4": "m4a", "mpeg": "mp3",
              "wav": "wav", "3gpp": "3gp", "aac": "aac", "x-m4a": "m4a"}


def righe(testo: str) -> list:
    """Le righe dentro la risposta, comunque l'abbia incartata il connettore."""
    trovate = []

    def cerca(x):
        if isinstance(x, dict):
            if "esito" in x and "parte" in x:
                trovate.append(x)
            else:
                for v in x.values():
                    cerca(v)
        elif isinstance(x, list):
            for v in x:
                cerca(v)
        elif isinstance(x, str) and "esito" in x:
            try:
                cerca(json.loads(x))
            except ValueError:
                m = re.search(r"<untrusted-data-[^>]*>\s*(\[.*\])\s*</untrusted",
                              x, re.S)
                if m:
                    cerca(json.loads(m.group(1)))
    cerca(testo)
    return trovate


def correzione(r: dict):
    """La riga nel formato di `dati/correzioni/`, o None se non basta."""
    if r["esito"] not in ("giusta", "cambiata", "scritta"):
        return None
    if not (r.get("italiano") or "").strip() or \
            not (r.get("ferrarese") or "").strip():
        return None
    riga = {"tipo": "correzione", "data": str(r["data"])[:10], "chi": r["chi"],
            "varieta": r.get("varieta") or "cittadino",
            "italiano": r["italiano"].strip(),
            "ferrarese": r["ferrarese"].strip(),
            "nota": "dal sito, %s%s" % (r["parte"],
                                        ", con la voce" if r.get("voce") else "")}
    if (r.get("proposta") or "").strip():
        riga["proposta"] = r["proposta"].strip()
    return riga


def nome_audio(r: dict) -> str:
    sotto = re.sub(r";.*", "", r.get("tipo") or "").split("/")[-1]
    pulito = re.sub(r"[^A-Za-z0-9_-]", "", "%s_%s" % (r["chi"], r["id"]))
    return "%s.%s" % (pulito, ESTENSIONI.get(sotto, "audio"))


def scrivi(tutte: list, cartella: str) -> dict:
    os.makedirs(os.path.join(cartella, "voci"), exist_ok=True)
    conti = {"correzioni": 0, "da guardare": 0, "voci": 0}
    with io.open(os.path.join(cartella, "correzioni.jsonl"), "w",
                 encoding="utf-8") as buone, \
            io.open(os.path.join(cartella, "da_guardare.jsonl"), "w",
                    encoding="utf-8") as altre, \
            io.open(os.path.join(cartella, "voci.jsonl"), "w",
                    encoding="utf-8") as elenco:
        for r in tutte:
            audio = ""
            if r.get("voce"):
                audio = nome_audio(r)
                with open(os.path.join(cartella, "voci", audio), "wb") as f:
                    f.write(base64.b64decode(r["voce"]))
                conti["voci"] += 1
                elenco.write(json.dumps({
                    "audio": "voci/" + audio, "id": r["id"],
                    "esito": r["esito"], "ferrarese": r.get("ferrarese") or "",
                    "proposta": r.get("proposta") or "",
                    "italiano": r.get("italiano") or "",
                    "varieta": r.get("varieta") or "cittadino",
                    "chi": r["chi"], "data": str(r["data"])[:10],
                }, ensure_ascii=False) + "\n")
            riga = correzione(r)
            if riga:
                buone.write(json.dumps(riga, ensure_ascii=False) + "\n")
                conti["correzioni"] += 1
            else:
                resto = {k: v for k, v in r.items() if k != "voce"}
                altre.write(json.dumps(dict(resto, audio=audio),
                                       ensure_ascii=False) + "\n")
                conti["da guardare"] += 1
    return conti


def main(argomenti: list) -> int:
    if argomenti == ["--sql"]:
        print(SQL + "\n\n-- quando sono nel traduttore:\n" + FATTE)
        return 0
    if len(argomenti) != 2:
        print(__doc__)
        return 2
    qui = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    uscita = os.path.abspath(argomenti[1])
    if os.path.commonpath([qui, uscita]) == qui:
        print("ERRORE: le voci non entrano nel repository. Scegli una cartella "
              "fuori.")
        return 1
    with io.open(argomenti[0], encoding="utf-8") as f:
        print(scrivi(righe(f.read()), uscita))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
