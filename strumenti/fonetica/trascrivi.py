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

- **sentito**: l'IPA su cui i due modelli arrivano insieme, e se da soli
  avevano scritto la stessa cosa;
- **dubbio**: i suoni che le regole di lettura del progetto non prevedono;
- con una parola: **lettura**, cioe' per ogni `s` e `z` quale suono si sente, e
  **diverso**, dove quello che si sente non e' quello che la grafia dice;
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

# Da quando una lettura si propone, quanto puo' essere tirata una parola per
# essere riconosciuta e quanto deve staccare la seconda, fin dove si dice che
# «somiglia», e da dove si dice che e' un'altra parola. I numeri che motivano le
# soglie sono in `MISURE.md`.
SICURO = 0.9
SCARTO = 0.3
MARGINE = 0.5
SIMILE = 0.6
ALTRA = 2.5


def confronto(letti: list, uditi: list) -> list:
    """I punti in cui la lettura e l'ascolto non coincidono."""
    fuori = []
    for k, a, b in udito.differenze(letti, uditi):
        if a and b:
            fuori.append("/%s/ letta, /%s/ sentita (suono %d)" % (a, b, k + 1))
        elif a:
            fuori.append("/%s/ letta, non sentita (suono %d)" % (a, k + 1))
        else:
            fuori.append("/%s/ sentita, non scritta (dopo il suono %d)" % (
                b, k))
    return fuori


class Trascrittore:
    def __init__(self, orecchio, fratello: str = ""):
        self.orecchio = orecchio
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
        return udito.senza_doppie(fuori)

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
        ascolto = udito.Ascolto(
            self.orecchio.ascolta(audio),
            getattr(self.orecchio, "aperte", udito.APERTE))
        uditi = ascolto.uditi
        esito = {"sentito": "[%s]" % "".join(uditi), "suoni": uditi,
                 "accordo": ascolto.accordo,
                 "ogni_modello": ["[%s]" % "".join(s for s, _ in segni)
                                  for segni in ascolto.segni],
                 "dubbi": udito.dubbi(uditi),
                 "attendibilita": "I", "da_verificare": True}
        if not uditi:
            esito["dubbi"].append("nessun suono riconosciuto")
            return esito
        if parola:
            self._con_la_parola(esito, ascolto, parola)
        elif self.fratello:
            lessico = self.lessico()
            voti = ascolto.riconosci(lessico)
            esito["parole"] = [[sorted(lessico[s]), d] for d, s in voti[:3]
                               if d <= SIMILE]
            sicura = voti and voti[0][0] <= SCARTO and (
                len(voti) == 1 or voti[1][0] - voti[0][0] >= MARGINE)
            esito["riconosciuta"] = sorted(lessico[voti[0][1]]) if sicura else []
        return esito

    def _con_la_parola(self, esito: dict, ascolto, parola: str) -> None:
        letti = self.leggi(parola)
        esito.update(parola=parola, letto="/%s/" % "".join(letti), diverso=[],
                     letture=[], lettura="")
        if not letti:
            esito["dubbi"].append("la parola ha una lettera che le regole di "
                                  "lettura non conoscono")
            return
        esito["diverso"] = confronto(
            udito.semivocali(udito.come_si_scrive(letti)),
            udito.semivocali(udito.come_si_scrive(ascolto.uditi)))
        scelte = udito.scegli_letture(ascolto.voto, letti)
        migliore = list(letti)
        for k, _, scala in scelte:
            migliore[k] = scala[0][1]
        esito["scarto"] = ascolto.scarto(migliore)
        if esito["scarto"] > ALTRA:
            if esito["scarto"] == float("inf"):
                esito["scarto"] = None      # JSON non ha l'infinito
            esito["dubbi"].append("quello che si sente e' lontano dalla parola "
                                  "scritta: forse e' stato detto altro")
            return
        esito["letture"] = [{"suono": k + 1, "scritto": s, "sentito": [
            [x, p] for p, x in scala if p >= 0.05]} for k, s, scala in scelte]
        if any(s == "z" and scala[0][1] == "s" for _, s, scala in scelte):
            # Sulle voci ferraresi la `z` fra i denti esce /s/ due volte su
            # tre: qui una /s/ sicura non vuol dire niente.
            esito["dubbi"].append("la `z` detta fra i denti si confonde con "
                                  "la /s/: ascoltala")
        elif all(scala[0][0] >= SICURO for _, _, scala in scelte):
            esito["lettura"] = "/%s/" % "".join(migliore)


def racconta(nome: str, e: dict) -> str:
    righe = [nome, "  sentito      %s   %s" % (
        e["sentito"], "i due modelli principali sono d'accordo" if e["accordo"] else
        "da soli: " + " ".join(e["ogni_modello"]))]
    righe += ["  dubbio       " + d for d in e["dubbi"]]
    if "letto" in e:
        righe.append("  si legge     %s   (%s)" % (e["letto"], e["parola"]))
        righe += ["  diverso      " + d for d in e["diverso"]]
        for v in e["letture"]:
            righe.append("  lettura      %s scritta (suono %d): %s" % (
                v["scritto"], v["suono"], ", ".join(
                    "/%s/ %d%%" % (x, round(100 * p)) for x, p in v["sentito"])))
    if "parole" in e:
        somiglia = ", ".join(" / ".join(f) for f, _ in e["parole"])
        righe.append("  parola       " + (
            " / ".join(e["riconosciuta"]) or "non l'ho capita" + (
                "; somiglia a " + somiglia if somiglia else "")))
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
