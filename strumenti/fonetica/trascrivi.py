#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Da una voce umana all'alfabeto fonetico internazionale.

Un file qualunque, o piu' d'uno:

    python3 strumenti/fonetica/trascrivi.py parola.m4a altra.webm

Con la parola che la persona voleva dire, per confrontare quello che si legge
con quello che si sente:

    python3 strumenti/fonetica/trascrivi.py casa.m4a --parola casa

Tutte le voci arrivate dal sito, con l'elenco che scrive
`sito/porta_al_traduttore.py`:

    python3 strumenti/fonetica/trascrivi.py --elenco CARTELLA/voci.jsonl

La prima volta serve `--scarica`, che prende il modello (1,2 GB). Dopo, niente
rete. Installazione: `strumenti/fonetica/README.md`.

Per ogni audio dice:

- **sentito**: l'IPA cosi' come l'ha scritta il modello, senza correzioni;
- **da guardare**: i suoni meno sicuri, e quelli che le regole di lettura del
  progetto non prevedono;
- con una parola: **letture**, cioe' fra le pronunce che la grafia permette
  quale va meglio con l'audio, e **diverso**, dove quello che si sente non e'
  quello che la grafia dice;
- senza: **parole**, le parole del glossario che ci somigliano, o niente.

`--json` scrive una riga JSON per audio. `attendibilita` e' sempre "I": il
modello non conosce il ferrarese, e decide chi lo parla.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

QUI = os.path.dirname(os.path.abspath(__file__))
RADICE = os.path.dirname(os.path.dirname(QUI))
sys.path[:0] = [QUI, os.path.join(RADICE, "sorgenti"),
                os.path.join(RADICE, "prove")]

from ascolto import udito                                        # noqa: E402
from ascolto.vincolo import suoni as stringi                     # noqa: E402

# Sotto questa probabilita' un suono e' da riascoltare; sopra quest'altra una
# lettura si propone. I numeri che le motivano sono in `MISURE.md`.
INCERTO = 0.6
SICURO = 0.9
SCARTO = 0.3
MARGINE = 0.5


def senza_doppie(suoni: list) -> list:
    return [s for k, s in enumerate(suoni) if not k or suoni[k - 1] != s]


def confronto(letti: list, uditi: list) -> list:
    """I punti in cui la lettura e l'ascolto non coincidono."""
    n, m = len(letti), len(uditi)
    c = [[i + j if not i or not j else 0 for j in range(m + 1)]
         for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c[i][j] = min(c[i - 1][j] + 1, c[i][j - 1] + 1,
                          c[i - 1][j - 1] + (letti[i - 1] != uditi[j - 1]))
    i, j, fuori = n, m, []
    while i or j:
        if i and j and c[i][j] == c[i - 1][j - 1] + (
                letti[i - 1] != uditi[j - 1]):
            if letti[i - 1] != uditi[j - 1]:
                fuori.append("/%s/ letta, /%s/ sentita (suono %d)" % (
                    letti[i - 1], uditi[j - 1], i))
            i, j = i - 1, j - 1
        elif i and c[i][j] == c[i - 1][j] + 1:
            fuori.append("/%s/ letta, non sentita (suono %d)" % (
                letti[i - 1], i))
            i -= 1
        else:
            fuori.append("/%s/ sentita, non scritta (dopo il suono %d)" % (
                uditi[j - 1], i))
            j -= 1
    return fuori[::-1]


class Trascrittore:
    def __init__(self, orecchio, fratello: str = ""):
        self.orecchio = orecchio
        self.gruppi = udito.classi(orecchio.simboli)
        self.fratello = fratello
        self._lessico = None
        self._suona = None

    def _dati(self):
        if self._suona is None:
            import lessico_del_fratello as dati
            legge, _ = dati.moduli(self.fratello)

            def suona(forma):
                # Davanti a una lettera che non conosce (`ź`, `η`) `legge` si
                # ferma e rende solo l'inizio: `lèźar` diventerebbe /lɛ/. Una
                # parola letta a meta' non si usa.
                if any("sconosciuta" in legge.leggi(p)["nota"]
                       for p in forma.split("qu") if p):
                    return ""
                return dati.suona(legge, forma)
            self._suona = suona
            self._voci = dati.voci
        return self._suona

    def leggi(self, testo: str) -> list:
        """I suoni che la grafia dice, secondo le regole del fratello."""
        suona = self._dati()
        fuori = []
        for parola in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*'?",
                                 testo.lower().replace("’", "'")):
            ipa = suona(parola)
            if not ipa:
                return []
            fuori += udito.spezza(ipa)
        return senza_doppie(fuori)

    def lessico(self) -> dict:
        if self._lessico is None:
            self._dati()
            self._lessico = {}
            for forma, _, _ in self._voci(self.fratello):
                ipa = self._suona(forma)
                chiave = tuple(udito.semivocali(stringi(ipa)))
                if chiave:
                    self._lessico.setdefault(chiave, set()).add(forma)
        return self._lessico

    def trascrivi(self, audio, parola: str = "") -> dict:
        tabella = self.orecchio.ascolta(audio)
        segni = udito.libera(tabella, self.orecchio.simboli,
                             self.orecchio.vuoto)
        uditi = senza_doppie(udito.ridotta([s for s, _ in segni]))
        esito = {"sentito": "[%s]" % "".join(s for s, _ in segni),
                 "suoni": uditi,
                 "incerti": [[s, p] for s, p in segni if p < INCERTO],
                 "dubbi": udito.dubbi(uditi),
                 "attendibilita": "I", "da_verificare": True}
        if not segni:
            esito["dubbi"].append("nessun suono riconosciuto")
            return esito
        if parola:
            letti = self.leggi(parola)
            esito["parola"], esito["letto"] = parola, "/%s/" % "".join(letti)
            esito["diverso"], esito["letture"], esito["lettura"] = [], [], ""
            if not letti:
                esito["dubbi"].append("la parola ha una lettera che le regole "
                                      "di lettura non conoscono")
                return esito
            esito["diverso"] = confronto(udito.semivocali(letti),
                                         udito.semivocali(uditi))
            voti = udito.confronta(tabella, self.gruppi, udito.letture(letti),
                                   self.orecchio.vuoto)
            esito["letture"] = [["/%s/" % "".join(s), p]
                                for p, s in voti[:3] if p >= 0.05]
            esito["lettura"] = esito["letture"][0][0] if (
                voti and voti[0][0] >= SICURO) else ""
        elif self.fratello:
            lessico = self.lessico()
            chiave = udito.semivocali(stringi("".join(uditi)))
            voti = udito.riconosci(tabella, self.gruppi, chiave, lessico,
                                   self.orecchio.vuoto)
            esito["parole"] = [[sorted(lessico[s]), d] for d, s in voti[:3]
                               if d <= 2 * SCARTO]
            sicura = voti and voti[0][0] <= SCARTO and (
                len(voti) == 1 or voti[1][0] - voti[0][0] >= MARGINE)
            esito["riconosciuta"] = sorted(lessico[voti[0][1]]) if sicura else []
        return esito


def racconta(nome: str, e: dict) -> str:
    righe = ["%s" % nome, "  sentito      %s" % e["sentito"]]
    if e.get("incerti"):
        righe.append("  da guardare  " + ", ".join(
            "%s (%d%%)" % (s, round(100 * p)) for s, p in e["incerti"]))
    for d in e["dubbi"]:
        righe.append("  dubbio       " + d)
    if "letto" in e:
        righe.append("  si legge     %s   (%s)" % (e["letto"], e["parola"]))
        righe += ["  diverso      " + d for d in e["diverso"]]
        righe.append("  letture      " + (", ".join(
            "%s %d%%" % (s, round(100 * p)) for s, p in e["letture"]) or "-"))
    if "parole" in e:
        righe.append("  parola       " + (
            " / ".join(e["riconosciuta"]) or "non l'ho capita" + (
                "; somiglia a " + ", ".join(
                    " / ".join(f) for f, _ in e["parole"])
                if e["parole"] else "")))
    return "\n".join(righe)


def main(argomenti: list) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("audio", nargs="*")
    p.add_argument("--parola", default="", help="quello che voleva dire")
    p.add_argument("--elenco", help="voci.jsonl con audio e parola")
    p.add_argument("--fratello", default=os.path.join(
        os.path.dirname(RADICE), "traduttore-ferrarese"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--scarica", action="store_true",
                   help="permette di scaricare il modello, la prima volta")
    a = p.parse_args(argomenti)
    lavoro = [(f, f, {"ferrarese": a.parola}) for f in a.audio]
    if a.elenco:
        base = os.path.dirname(os.path.abspath(a.elenco))
        with open(a.elenco, encoding="utf-8") as f:
            for riga in f:
                if riga.strip():
                    v = json.loads(riga)
                    lavoro.append((v["audio"], os.path.join(base, v["audio"]),
                                   v))
    if not lavoro and not a.scarica:
        p.error("serve almeno un file audio, o --elenco")
    fratello = a.fratello if os.path.isdir(
        os.path.join(a.fratello, "dati")) else ""
    if not fratello:
        if any(v.get("ferrarese") or v.get("proposta") for _, _, v in lavoro):
            print("ERRORE: per leggere la parola serve il traduttore; "
                  "indicalo con --fratello", file=sys.stderr)
            return 1
        print("senza il traduttore: solo IPA, nessuna parola", file=sys.stderr)
    import modello
    trascrittore = Trascrittore(modello.Orecchio(a.scarica), fratello)
    male = 0
    for nome, percorso, voce in lavoro:
        parola = (voce.get("ferrarese") or voce.get("proposta") or "").strip()
        try:
            e = trascrittore.trascrivi(modello.leggi_audio(percorso), parola)
        except ValueError as errore:
            male += 1
            e = {"errore": str(errore)}
        if parola and not (voce.get("ferrarese") or "").strip():
            e.setdefault("dubbi", []).append(
                "la persona ha letto una proposta: puo' averla detta a modo suo")
        if a.json:
            tieni = {k: voce[k] for k in ("id", "chi", "varieta", "data",
                                          "italiano") if voce.get(k)}
            print(json.dumps(dict(tieni, audio=nome, **e), ensure_ascii=False))
        elif "errore" in e:
            print("%s\n  ERRORE       %s" % (nome, e["errore"]))
        else:
            print(racconta(nome, e))
    return 1 if male else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
