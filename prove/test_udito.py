#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L'orecchio fonetico, senza modello: tabelle finte, risposte note.

Il modello vero si misura con `strumenti/fonetica/misura_modello.py`.
"""
from __future__ import annotations

import collections
import itertools
import json
import math
import os
import random
import sys
import tempfile
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for cartella in ("sorgenti", "strumenti/fonetica", "prove"):
    sys.path.insert(0, os.path.join(RADICE, cartella))

from ascolto import udito                                        # noqa: E402
import modello                                                   # noqa: E402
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
        return [(audio, SIMBOLI, 0, 1.0)]


def ascolto(*tabelle, pesi=(1.0, 0.3)):
    return udito.Ascolto([(t, SIMBOLI, 0, p) for t, p in zip(tabelle, pesi)])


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
        voti = ascolto(CASA).confronta([list("kasa"), list("kaza")])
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

    def test_compatibilita_contro_la_forza_bruta(self):
        # Tutti i modi di riempire gli istanti, sommati uno per uno.
        simboli = ["<pad>", "a", "i", "t", "ʃ", "tʃ", "aɪ"]
        g, caso = udito.classi(simboli), random.Random(3)
        for istanti in (1, 2, 3, 4):
            t = []
            for _ in range(istanti):
                pesi = [caso.random() for _ in simboli]
                t.append([math.log(p / sum(pesi)) for p in pesi])
            somme = collections.Counter()
            for strada in itertools.product(range(7), repeat=istanti):
                detta = "".join(simboli[c] for k, c in enumerate(strada)
                                if c and (not k or strada[k - 1] != c))
                somme[detta.replace("ɪ", "i")] += math.exp(
                    sum(t[k][c] for k, c in enumerate(strada)))
            for suoni in (["a"], ["a", "i"], ["tʃ"], ["tʃ", "a", "i"]):
                x = udito.compatibilita(t, g, suoni)
                self.assertAlmostEqual(math.exp(x) if x > udito.NIENTE else 0,
                                       somme["".join(suoni)], places=9)

    def test_piu_suoni_che_istanti(self):
        t = tabella({"a": 9})
        self.assertEqual(udito.compatibilita(t, self.gruppi, list("kasa")),
                         udito.NIENTE)
        self.assertEqual(ascolto(t).confronta([list("kasa")]), [])
        self.assertEqual(ascolto(t).scarto(list("kasa")), float("inf"))

    def test_ogni_dubbio_per_conto_suo(self):
        a = ascolto(CASA)
        (k, scritto, scala), = udito.scegli_letture(a.voto, list("kasa"))
        self.assertEqual((k, scritto, scala[0][1]), (2, "s", "z"))
        # Fra vocale aperta e chiusa il modello indovina due volte su tre:
        # non si propone una lettura che non si sa sentire.
        self.assertEqual(udito.scegli_letture(a.voto, list("keke")), [])

    def test_frase_lunga(self):
        # Dodici `s`, una su due sonora: prima, oltre le 64 combinazioni, le
        # ultime non si guardavano piu'.
        istanti = []
        for k in range(12):
            istanti += [{"a": 9}, {"z" if k % 2 else "s": 9}]
        a = ascolto(tabella(*istanti))
        scelte = udito.scegli_letture(a.voto, ["a", "s"] * 12)
        self.assertEqual([scala[0][1] for _, _, scala in scelte],
                         ["s", "z"] * 6)

    def test_s_arretrata(self):
        # La `s` ferrarese suona quasi /ʃ/: la parola si trova lo stesso.
        simboli = ["<pad>", "a", "s", "ʃ"]
        t = [[math.log(p) for p in riga] for riga in (
            (.01, .97, .01, .01), (.01, .01, .03, .95), (.01, .97, .01, .01))]
        a = udito.Ascolto([(t, simboli, 0, 1.0)])
        self.assertEqual(a.uditi, ["a", "ʃ", "a"])
        self.assertEqual(a.riconosci({("a", "s", "a"): {"asa"}})[0][0], 0.0)

    def test_registrazione_lunga_a_pezzi(self):
        # Sette secondi con le pause: stesso risultato, una pausa per volta.
        v = {"<pad>": 9}
        t = tabella(*([v] * 20 + [{"k": 9}, {"a": 9}, {"z": 9}, {"a": 9}]
                      + [v] * 80) * 4)
        self.assertEqual(len(udito.pause(t)), 3)
        self.assertEqual(ascolto(t, t).uditi, list("kaza") * 4)

    def test_due_modelli(self):
        # Il primo perde la `n`, il secondo la sente bene: insieme resta.
        senza = tabella({"p": 9}, {"a": 9}, {"<pad>": 5, "n": 4})
        con = tabella({"p": 9}, {"a": 9}, {"n": 9})
        a = ascolto(senza, con)
        self.assertEqual(a.da_soli, [["p", "a"], ["p", "a", "n"]])
        self.assertEqual(a.uditi, ["p", "a", "n"])
        self.assertFalse(a.accordo)
        self.assertTrue(ascolto(con, con).accordo)
        self.assertFalse(ascolto(con).accordo)

    def test_segno_che_non_e_un_suono(self):
        simboli = ["<pad>", "|", "a", "ː"]
        t = [[math.log(p) for p in riga] for riga in (
            (.1, .7, .1, .1), (.1, .7, .1, .1), (.1, .1, .7, .1),
            (.1, .1, .1, .7), (.1, .1, .1, .7))]
        self.assertEqual([x for x, _ in udito.libera(t, simboli)], ["a"])

    def test_chi_non_conosce_un_suono_non_vota_contro(self):
        # Il secondo modello non ha /θ/: deve pesare uguale su /s/ e su /θ/.
        senza = ["<pad>", "a", "s"]
        t = [[math.log(p) for p in riga] for riga in (
            (.02, .96, .02), (.02, .02, .96), (.02, .96, .02))]
        a = udito.Ascolto([(tabella({"a": 9}, {"θ": 9}, {"a": 9}), SIMBOLI, 0,
                            1.0), (t, senza, 0, 0.6)])
        self.assertEqual(a.uditi, ["a", "θ", "a"])

    def test_vocali_aperte(self):
        # La chiusa vince di poco: il modello la preferisce sempre, e quel
        # poco non basta a crederle.
        simboli = ["<pad>", "p", "e", "ɛ"]
        def voce(e, aperta):
            return udito.Ascolto([([[math.log(p) for p in riga] for riga in (
                (.01, .97, .01, .01), (.01, .01, e, aperta),
                (.01, .97, .01, .01))], simboli, 0, 1.0)])
        self.assertEqual(voce(.6, .38).uditi, ["p", "ɛ", "p"])
        self.assertEqual(voce(.96, .02).uditi, ["p", "e", "p"])

    def test_vocali_aperte_senza_spinta(self):
        simboli = ["<pad>", "p", "e", "ɛ"]
        righe = [[math.log(p) for p in r] for r in (
            (.01, .97, .01, .01), (.01, .01, .6, .38), (.01, .97, .01, .01))]
        a = udito.Ascolto([(righe, simboli, 0, 1.0)], {})
        self.assertEqual(a.uditi, ["p", "e", "p"])

    def test_modello_ferrarese_solo_se_c_e(self):
        with tempfile.TemporaryDirectory() as c:
            self.assertEqual(modello.quali(c), modello.MODELLI)
            open(os.path.join(c, "config.json"), "w").close()
            self.assertEqual(modello.quali(c)[0][0], c)

    def test_un_modello_muto_non_mette_il_veto(self):
        muto = tabella({"<pad>": 9}, {"<pad>": 9}, {"<pad>": 9})
        a = ascolto(tabella({"p": 9}, {"a": 9}, {"n": 9}), muto)
        self.assertEqual(a.uditi, ["p", "a", "n"])
        self.assertFalse(a.accordo)

    def test_riconosci(self):
        lessico = {tuple("kaza"): {"casa"}, tuple("pan"): {"pan"}}
        voti = ascolto(CASA).riconosci(lessico)
        self.assertEqual(voti[0][1], tuple("kaza"))
        self.assertLess(voti[0][0], 0.01)

    def test_vocale_aperta_non_allontana_la_parola(self):
        a = ascolto(tabella({"p": 9}, {"ɛ": 9}, {"n": 9}))
        self.assertLess(a.scarto(list("pen")), 0.05)
        self.assertGreater(a.scarto(list("pan")), 1)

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
        self.assertEqual(e["sentito"], "[kaza]")
        self.assertEqual(e["ogni_modello"], ["[kaːza]"])
        self.assertEqual(e["diverso"], ["/s/ letta, /z/ sentita (suono 3)"])
        self.assertEqual(e["letture"][0]["sentito"][0][0], "z")
        json.dumps(e, allow_nan=False)
        self.assertIn("kaza", trascrivi.racconta("x", e))
        self.assertEqual(e["attendibilita"], "I")

    def test_parola_che_non_si_sa_leggere(self):
        t = trascrivi.Trascrittore(FintoOrecchio())
        t.leggi = lambda parola: []
        e = t.trascrivi(CASA, "lèźar")
        self.assertEqual((e["diverso"], e["lettura"]), ([], ""))
        self.assertTrue(any("lettera" in d for d in e["dubbi"]))

    def test_z_scritta_e_s_sentita(self):
        t = tabella({"k": 9}, {"a": 9}, {"s": 9}, {"a": 9})
        e = self.finto()
        e.leggi = lambda parola: list("kaza")
        e = e.trascrivi(t, "x")
        self.assertEqual(e["lettura"], "")
        self.assertTrue(any("fra i denti" in d for d in e["dubbi"]))

    def test_e_stato_detto_altro(self):
        e = self.finto().trascrivi(CASA, "ca")
        self.assertEqual(e["lettura"], "")
        e = self.finto()
        e.leggi = lambda parola: list("pɛnapɛna")
        e = e.trascrivi(CASA, "x")
        self.assertTrue(any("detto altro" in d for d in e["dubbi"]))
        self.assertEqual(e["letture"], [])
        json.dumps(e, allow_nan=False)

    def test_silenzio_non_inventa(self):
        e = self.finto().trascrivi(tabella({"<pad>": 9}), "casa")
        self.assertEqual(e["suoni"], [])
        trascrivi.racconta("x", e)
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
