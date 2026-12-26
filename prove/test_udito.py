#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L'orecchio fonetico, senza modello: tabelle finte, risposte note.

Il modello vero si misura con `strumenti/fonetica/misura_modello.py`.
"""
from __future__ import annotations

import math
import os
import sys
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for cartella in ("sorgenti", "strumenti/fonetica", "prove"):
    sys.path.insert(0, os.path.join(RADICE, cartella))

from ascolto import udito                                        # noqa: E402
import trascrivi                                                 # noqa: E402

SIMBOLI = ["<pad>", "k", "a", "aː", "s", "z", "p", "ɑ̃", "aɪ", "tʃ", "ɛ", "n",
           "θ"]


def tabella(*istanti) -> list:
    fuori = []
    for istante in istanti:
        pesi = [istante.get(s, 0.001) for s in SIMBOLI]
        fuori.append([math.log(p / sum(pesi)) for p in pesi])
    return fuori


class FintoOrecchio:
    simboli, vuoto = SIMBOLI, 0

    def ascolta(self, audio):
        return audio


CASA = tabella({"k": 9}, {"aː": 5, "a": 4}, {"<pad>": 9}, {"z": 6, "s": 3},
               {"a": 9}, {"a": 9})


class TestUdito(unittest.TestCase):
    def setUp(self):
        self.gruppi = udito.classi(SIMBOLI)

    def test_spezza(self):
        self.assertEqual(udito.spezza("/maˈɲnar/"), list("maɲnar"))
        self.assertEqual(udito.spezza("vˈɛtʃ"), ["v", "ɛ", "tʃ"])
        self.assertEqual(udito.spezza("ɡat͡ʃː"), ["g", "a", "tʃ"])
        self.assertEqual(udito.spezza(""), [])

    def test_libera(self):
        self.assertEqual([s for s, _ in udito.libera(CASA, SIMBOLI)],
                         ["k", "aː", "z", "a"])

    def test_libera_silenzio(self):
        self.assertEqual(udito.libera(tabella({"<pad>": 9}), SIMBOLI), [])

    def test_due_volte_lo_stesso_suono(self):
        t = tabella({"a": 9}, {"<pad>": 9}, {"a": 9})
        self.assertEqual(len(udito.libera(t, SIMBOLI)), 2)

    def test_vocale_nasale(self):
        self.assertEqual(udito.ridotta(["p", "ɑ̃"]), ["p", "a", "n"])
        self.assertEqual(udito.ridotta(["ɑ̃", "n"]), ["a", "n"])
        t = tabella({"p": 9}, {"ɑ̃": 9})
        con = udito.compatibilita(t, self.gruppi, list("pan"))
        self.assertGreater(con, udito.compatibilita(t, self.gruppi,
                                                    list("pas")))

    def test_confronta_sceglie_quello_che_si_sente(self):
        voti = udito.confronta(CASA, self.gruppi, [list("kasa"), list("kaza")])
        self.assertEqual(voti[0][1], list("kaza"))
        self.assertAlmostEqual(sum(p for p, _ in voti), 1, places=3)

    def test_compatibilita_e_una_probabilita(self):
        # Con un istante solo i casi si contano a mano.
        t = tabella({"a": 1, "k": 1})
        a = math.exp(udito.compatibilita(t, self.gruppi, ["a"]))
        self.assertAlmostEqual(a, sum(math.exp(t[0][SIMBOLI.index(s)])
                                      for s in ("a", "aː", "ɑ̃")), places=6)

    def test_segno_che_vale_due_suoni(self):
        t = tabella({"aɪ": 9})
        self.assertGreater(udito.compatibilita(t, self.gruppi, ["a", "j"]),
                           -0.1)

    def test_affricata_in_uno_o_due_segni(self):
        simboli = ["<pad>", "a", "d", "z"]
        t = [[math.log(p) for p in r] for r in (
            (.01, .97, .01, .01), (.01, .01, .97, .01), (.01, .01, .01, .97))]
        g = udito.classi(simboli)
        self.assertGreater(udito.compatibilita(t, g, ["a", "dz"]), -0.2)

    def test_piu_suoni_che_istanti(self):
        t = tabella({"a": 9})
        self.assertEqual(udito.compatibilita(t, self.gruppi, list("kasa")),
                         udito.NIENTE)
        self.assertEqual(udito.confronta(t, self.gruppi, [list("kasa")]), [])

    def test_letture(self):
        self.assertEqual(udito.letture(list("kasa"))[0], list("kasa"))
        self.assertIn(list("kaza"), udito.letture(list("kasa")))
        self.assertLessEqual(len(udito.letture(["z"] * 9)), 64)
        # Fra vocale aperta e chiusa il modello indovina due volte su tre:
        # non si propone una lettura che non si sa sentire.
        self.assertEqual(udito.letture(list("beto")), [list("beto")])

    def test_riconosci(self):
        lessico = {tuple("kaza"): {"casa"}, tuple("pan"): {"pan"}}
        voti = udito.riconosci(CASA, self.gruppi, list("kaza"), lessico)
        self.assertEqual(voti[0][1], tuple("kaza"))
        self.assertLess(voti[0][0], 0.01)

    def test_semivocali(self):
        self.assertEqual(udito.semivocali(list("biank")), list("bjank"))
        self.assertEqual(udito.semivocali(list("putin")), list("putin"))
        self.assertEqual(trascrivi.confronto(
            udito.semivocali(list("biank")), udito.semivocali(list("bjank"))),
            [])

    def test_dubbi(self):
        self.assertEqual(udito.dubbi(list("kasa")), [])
        self.assertIn("/dz/", udito.dubbi(list("kaza"))[0])
        self.assertEqual(len(udito.dubbi(["θ", "a", "θ"])), 1)


class TestTrascrivi(unittest.TestCase):
    def finto(self):
        t = trascrivi.Trascrittore(FintoOrecchio())
        t.leggi = lambda parola: udito.spezza(
            {"casa": "kasa", "ca": "ka"}[parola])
        return t

    def test_con_la_parola(self):
        e = self.finto().trascrivi(CASA, "casa")
        self.assertEqual(e["sentito"], "[kaːza]")
        self.assertEqual(e["diverso"], ["/s/ letta, /z/ sentita (suono 3)"])
        self.assertEqual(e["letture"][0][0], "/kaza/")
        self.assertEqual(e["attendibilita"], "I")

    def test_parola_che_non_si_sa_leggere(self):
        t = trascrivi.Trascrittore(FintoOrecchio())
        t.leggi = lambda parola: []
        e = t.trascrivi(CASA, "lèźar")
        self.assertEqual((e["diverso"], e["lettura"]), ([], ""))
        self.assertTrue(any("lettera" in d for d in e["dubbi"]))

    def test_silenzio_non_inventa(self):
        e = self.finto().trascrivi(tabella({"<pad>": 9}), "casa")
        self.assertEqual(e["suoni"], [])
        self.assertIn("nessun suono riconosciuto", e["dubbi"])

    def test_confronto(self):
        self.assertEqual(trascrivi.confronto(list("kasa"), list("kasa")), [])
        self.assertEqual(len(trascrivi.confronto(list("ka"), list("kan"))), 1)
        self.assertEqual(len(trascrivi.confronto(list("kan"), list("ka"))), 1)

    def test_parola_sconosciuta_non_si_forza(self):
        t = trascrivi.Trascrittore(FintoOrecchio(), "finto")
        t._lessico = {tuple("tut"): {"tut"}}
        self.assertEqual(t.trascrivi(CASA)["riconosciuta"], [])
        t._lessico = {tuple("kaza"): {"casa"}, tuple("tut"): {"tut"}}
        self.assertEqual(t.trascrivi(CASA)["riconosciuta"], ["casa"])


if __name__ == "__main__":
    unittest.main()
