#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""I test del contesto della frase e della sua misura."""
from __future__ import annotations

import contextlib
import io
import itertools
import json
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RADICE, "prove"), os.path.join(RADICE, "sorgenti")]

import controlla_accoppiamento as patto                      # noqa: E402
import misura_ascolto                                        # noqa: E402
import misura_contesto as misura                             # noqa: E402
import misura_vincolo                                        # noqa: E402
from ascolto.contesto import BORDO, Contesto, ascolta_frase  # noqa: E402
from ascolto.vincolo import Lessico, suoni                   # noqa: E402

LESSICO = Lessico([("pan", "/pan/"), ("can", "/kan/"), ("magna", "/maɲa/"),
                   ("al", "/al/")])
PAN, CAN, MAGNA, AL = (tuple("pan"), tuple("kan"), tuple("maɲa"), tuple("al"))
FRASI = [(MAGNA, PAN)] * 8 + [(AL, CAN)] * 8
UDITA = tuple("tan")        # a un suono sia da `pan` sia da `can`


class TestIlContesto(unittest.TestCase):

    def setUp(self):
        self.modello = Contesto(FRASI, 4, peso_da_sola=1, base=0.1)

    def test_le_probabilita_sono_quelle_della_conta_a_mano(self):
        scelte = [[MAGNA, AL], [PAN, CAN], [None], [PAN, AL]]
        pesi = {}
        for lettura in itertools.product(*scelte):
            p = 1.0
            for a, b in zip((BORDO,) + lettura, lettura + (BORDO,)):
                p *= self.modello.dopo(a, b)
            pesi[lettura] = p
        tutto = sum(pesi.values())
        for i, posto in enumerate(self.modello.probabilita(scelte)):
            self.assertAlmostEqual(sum(posto.values()), 1.0)
            for parola, quanto in posto.items():
                self.assertAlmostEqual(quanto, sum(
                    p for l, p in pesi.items() if l[i] == parola) / tutto)

    def test_dopo_ogni_parola_le_probabilita_fanno_uno(self):
        tutte = [PAN, CAN, MAGNA, AL, BORDO]
        for prima in tutte[:4]:
            self.assertAlmostEqual(1.0, sum(
                self.modello.dopo(prima, p) for p in tutte))

    def test_la_parola_accanto_scioglie_l_ambiguita_e_lo_dice(self):
        for prima, attesa in ((MAGNA, "pan"), (AL, "can")):
            esito = ascolta_frase(LESSICO, [prima, UDITA], self.modello, 0.8)[1]
            self.assertEqual(esito["forma"], attesa)
            self.assertEqual(esito["motivo"], "")
            self.assertEqual(esito["candidate"], [attesa])
            self.assertIn("accanto", " ".join(esito["dubbi"]))
            self.assertNotIn("alla stessa distanza", " ".join(esito["dubbi"]))

    def test_senza_un_vicino_che_aiuta_resta_l_astensione(self):
        esiti = ascolta_frase(LESSICO, [UDITA], self.modello, 0.8)
        self.assertEqual(esiti, [LESSICO.ascolta(UDITA)])

    def test_dove_il_vincolo_risponde_o_e_lontano_non_cambia_niente(self):
        udite = [MAGNA, CAN, tuple("televizor"), ()]
        self.assertEqual(ascolta_frase(LESSICO, udite, self.modello, 0),
                         [LESSICO.ascolta(u) for u in udite])
        self.assertEqual(ascolta_frase(LESSICO, [], self.modello), [])

    def test_solo_frequenza_non_guarda_accanto(self):
        modello = Contesto(FRASI + [(CAN,)] * 90, 4, coppie=False)
        for prima in (MAGNA, AL):
            esito = ascolta_frase(LESSICO, [prima, UDITA], modello, 0.8)[1]
            self.assertEqual(esito["forma"], "can")
            self.assertIn("comune", " ".join(esito["dubbi"]))


class TestLaMisura(unittest.TestCase):

    def setUp(self):
        self.fratello = patto._fratello()
        self.vere = misura.frasi_vere(self.fratello)

    def test_le_frasi_sono_le_stesse_dell_altra_misura(self):
        self.assertEqual([p for f in self.vere for p in f],
                         misura_vincolo.parole_vere(self.fratello))

    def test_nessuna_frase_vera_insegna(self):
        impara, tolte = misura.locuzioni(self.fratello, self.vere)
        self.assertGreater(len(impara), 1000)
        self.assertGreater(tolte, 0)
        self.assertFalse(set(impara) & set(self.vere))
        lunghe = {f[i:i + 3] for f in self.vere for i in range(len(f) - 2)}
        for f in impara:
            self.assertFalse(lunghe & {f[i:i + 3]
                                       for i in range(len(f) - 2)}, f)

    def test_ripete(self):
        frase = tuple("abcde")
        for pezzo, atteso in (("bc", True), ("xbcdy", True), ("xbcy", False),
                              ("ac", False), ("abcdef", True)):
            self.assertEqual(misura.ripete(tuple(pezzo), frase), atteso, pezzo)

    def test_la_regola_della_scelta(self):
        prove = [(90, 10, "buona"), (95, 5, "meglio"), (300, 100, "tante"),
                 (10, 0, "poche")]
        self.assertEqual(misura.migliore(prove), (prove[1], True))
        self.assertEqual(misura.migliore(prove[2:]), (prove[2], False))


class TestConLAudio(unittest.TestCase):

    def test_il_contesto_si_conta_accanto_al_vincolo(self):
        leggi = {"magna": "maɲa", "pan": "pan", "tan": "tan", "eh": "eeo"}
        e = misura_ascolto.confronta(
            [{"id": "A1", "testo": "magna pan"}], {"A1": "eh magna tan"},
            LESSICO, leggi.get,
            {"contesto": (Contesto(FRASI, 4, 1, 0.1), 0.8)})
        self.assertEqual(e["inventate"], 1)
        self.assertEqual(e["con il vincolo"]["astenute"], 1)
        self.assertEqual(e["contesto"], {"giuste": 2, "astenute": 0,
                                         "sbagliate": 0, "perse": 0})

    def test_la_misura_gira_dall_inizio_alla_fine(self):
        """Con un brano finto, in una copia del fratello."""
        with tempfile.TemporaryDirectory() as t:
            for cartella in ("dati", "sorgenti"):
                shutil.copytree(os.path.join(patto._fratello(), cartella),
                                os.path.join(t, cartella))
            brano = {"id": "A1", "testo": "magnar al pan", "consenso": True,
                     "varieta": "cittadino"}
            ascolti = os.path.join(t, "ascolti.jsonl")
            for dove, riga in ((os.path.join(t, "dati/audio.jsonl"), brano),
                               (ascolti, {"id": "A1", "testo": "magnar pan"})):
                with io.open(dove, "w", encoding="utf-8") as f:
                    f.write(json.dumps(riga) + "\n")
            uscita = io.StringIO()
            with mock.patch.dict(os.environ, TRADUTTORE=t), \
                    contextlib.redirect_stdout(uscita):
                self.assertEqual(misura_ascolto.main([ascolti]), 0)
        for nome in ("con il vincolo", "vincolo + frequenza",
                     "vincolo + contesto"):
            self.assertIn(nome, uscita.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
