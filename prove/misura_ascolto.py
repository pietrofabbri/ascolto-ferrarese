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
- **con il vincolo di lessico**: giusta, astenuta, sbagliata o persa;
- **vincolo + frequenza** e **vincolo + contesto**: lo stesso vincolo, che
  dove era ambiguo sceglie la parola piu' comune, o quella che sta meglio con
  le parole accanto (`ascolto/contesto.py`). Nella simulazione il contesto non
  ripaga: qui si vede se vale anche con una voce vera.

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
import misura_contesto
from ascolto.contesto import ascolta_frase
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


def confronta(brani: list, ascolti: dict, lessico: Lessico, suona,
              modelli=None) -> dict:
    """I conti su tutti i brani. `suona` va dalla parola scritta all'IPA.

    `modelli`: nome -> (`Contesto`, sicurezza), da provare oltre al vincolo.
    """
    def in_suoni(testo):
        return [suoni(suona(p)) for p in fratello_dati.parole(testo)]

    solo = {"giuste": 0, "fa finta": 0, "perse": 0}
    vuoto = {"giuste": 0, "astenute": 0, "sbagliate": 0, "perse": 0}
    con = {nome: dict(vuoto) for nome in ["con il vincolo"] +
           list(modelli or {})}
    dette = inventate = 0
    for brano in brani:
        udite = in_suoni(ascolti[brano["id"]])
        esiti = {"con il vincolo": [lessico.ascolta(u) for u in udite]}
        for nome, (modello, sicurezza) in (modelli or {}).items():
            esiti[nome] = ascolta_frase(lessico, udite, modello, sicurezza)
        posto = -1      # quale parola udita: `allinea` ne tiene l'ordine
        for detta, udita in allinea(in_suoni(brano["testo"]), udite):
            posto += udita is not None
            if detta is None:
                inventate += 1
                continue
            dette += 1
            if udita is None:
                solo["perse"] += 1
                for conto in con.values():
                    conto["perse"] += 1
                continue
            solo["giuste" if udita == detta else "fa finta"] += 1
            for nome, conto in con.items():
                scelta = esiti[nome][posto]["suoni"]
                conto["astenute" if scelta is None else
                      "giuste" if scelta == detta else "sbagliate"] += 1
    return dict({"dette": dette, "inventate": inventate,
                 "modello da solo": solo}, **con)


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
    # Fra le frasi da registrare ci sono le coppie: non insegnano al lessico.
    lessico = Lessico(fratello_dati.voci(
        fratello, tranne=fratello_dati.testi_veri(fratello)))
    # Le locuzioni che ripetono una frase da dire non insegnano niente: chi
    # legge la scheda dice proprio quelle frasi.
    dette = [misura_contesto.in_suoni(legge, b["testo"]) for b in brani]
    impara, _ = misura_contesto.locuzioni(
        fratello, misura_contesto.frasi_vere(fratello) + dette)
    modelli = {"vincolo + " + nome.replace("solo ", ""):
               (misura_contesto.impara_da(impara, lessico, coppie), sicurezza)
               for nome, coppie, sicurezza in misura_contesto.SCELTE}
    e = confronta(brani, ascolti, lessico,
                  lambda p: fratello_dati.suona(legge, p), modelli)
    if not e["dette"]:
        print("MISURA NON FATTA: i brani non hanno una trascrizione.")
        return 1
    print("brani %d, parole dette %d, parole inventate dal modello %d"
          % (len(brani), e["dette"], e["inventate"]))
    for nome in ["modello da solo", "con il vincolo"] + list(modelli):
        print("%-19s %s" % (nome, "  ".join(
            "%s %d (%.0f%%)" % (k, v, 100.0 * v / e["dette"])
            for k, v in e[nome].items())))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
