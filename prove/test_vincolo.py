#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""I test del vincolo di lessico, delle sue misure e della scheda delle frasi."""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RADICE, "prove"), os.path.join(RADICE, "sorgenti")]

import controlla_accoppiamento as patto                      # noqa: E402
import lessico_del_fratello as fratello_dati                 # noqa: E402
import misura_ascolto                                        # noqa: E402
import misura_vincolo                                        # noqa: E402
from ascolto.vincolo import Lessico, distanza, suoni         # noqa: E402

VOCI = [("magnàr", "/maˈɲnar/"), ("portàr", "/porˈtar/"), ("pan", "/pan/"),
        ("can", "/kan/"), ("brisa", "/brisa/"), ("brisà", "/briˈsa/"),
        ("desideràr", "/deziˈderar/")]


class TestISuoni(unittest.TestCase):

    def test_accento_barre_e_doppie_non_contano(self):
        self.assertEqual(suoni("/ˈgatt/"), ("g", "a", "t"))
        self.assertEqual(suoni("/bɛl/"), suoni("/bel/"))

    def test_un_suono_scritto_con_due_segni_e_uno(self):
        self.assertEqual(suoni("/dʒal/"), ("dʒ", "a", "l"))

    def test_la_distanza(self):
        self.assertEqual(distanza(tuple("pan"), tuple("pan")), 0)
        self.assertEqual(distanza(tuple("pan"), tuple("kan")), 1)
        self.assertEqual(distanza(tuple("pan"), ()), 3)


class TestIlVincolo(unittest.TestCase):

    def setUp(self):
        self.lessico = Lessico(VOCI)

    def test_un_errore_su_una_parola_lunga_si_recupera(self):
        esito = self.lessico.ascolta("/portare/")
        self.assertEqual(esito["forma"], "portàr")
        self.assertEqual(esito["distanza"], 1)

    def test_due_parole_alla_stessa_distanza_si_elencano(self):
        esito = self.lessico.ascolta("/tan/")
        self.assertEqual(esito["motivo"], "ambiguo")
        self.assertEqual(esito["candidate"], ["can", "pan"])
        self.assertEqual(esito["forma"], "")

    def test_una_parola_lontana_e_un_astensione(self):
        for ipa in ("/televizjone/", "", "//"):
            esito = self.lessico.ascolta(ipa)
            self.assertEqual(esito["motivo"], "lontano")
            self.assertTrue(esito["dubbi"])

    def test_stesso_suono_e_due_grafie_non_si_sceglie(self):
        esito = self.lessico.ascolta("/brisa/")
        self.assertEqual(esito["suoni"], suoni("/brisa/"))
        self.assertEqual(esito["forma"], "")
        self.assertEqual(esito["candidate"], ["brisa", "brisà"])

    def test_l_indice_trova_le_stesse_parole_del_confronto_completo(self):
        lessico = Lessico(VOCI, 2)
        for udita in ("pa", "brina", "portr", "an", "deziderare"):
            udita = tuple(udita)
            attese = sorted((distanza(udita, s), s) for s in lessico.forme
                            if distanza(udita, s) <= 2)
            self.assertEqual(lessico.vicine(udita), attese)


    def test_la_piu_comune_solo_se_richiesto_e_lo_dice(self):
        pesi = {suoni("/pan/"): 900, suoni("/kan/"): 8}
        self.assertEqual(self.lessico.ascolta("/tan/")["motivo"], "ambiguo")
        esito = self.lessico.ascolta("/tan/", pesi=pesi, scarto=100)
        self.assertEqual(esito["forma"], "pan")
        self.assertIn("comune", " ".join(esito["dubbi"]))
        self.assertEqual(self.lessico.ascolta(
            "/tan/", pesi=pesi, scarto=200)["motivo"], "ambiguo")

    def test_una_forma_derivata_lo_dichiara(self):
        lessico = Lessico([("brut", "/brut/", "attestata"),
                           ("bruta", "/bruta/", "derivata")])
        self.assertIn("regola", " ".join(
            lessico.ascolta("/bruta/")["dubbi"]))
        self.assertEqual(lessico.ascolta("/brut/")["dubbi"], [])


class TestLeRegole(unittest.TestCase):

    def test_il_femminile(self):
        self.assertEqual(fratello_dati.femminile("brut"), "bruta")
        self.assertEqual(fratello_dati.femminile("lungh"), "lunga")
        for forma in ("màgar", "cà", ""):
            self.assertEqual(fratello_dati.femminile(forma), "")

    def test_la_c_in_fondo_e_dolce(self):
        legge, _ = fratello_dati.moduli(patto._fratello())
        for forma, attesa in (("vèc", ("v", "e", "tʃ")),
                              ("ranòcc", ("r", "a", "n", "o", "tʃ")),
                              ("biànch", ("b", "i", "a", "n", "k"))):
            self.assertEqual(suoni(fratello_dati.suona(legge, forma)), attesa)
        self.assertEqual(fratello_dati.femminile("vèc"), "vècia")

    def test_i_giudizi_del_parlante_valgono_piu_della_regola(self):
        voci = {f: o for f, _, o in fratello_dati.voci(patto._fratello())}
        for forma in ("vècia", "èlta", "difarenta", "sarà", "bruta"):
            self.assertEqual(voci.get(forma), "attestata", forma)
        for forma in ("vèca", "ciusa", "àlta"):
            self.assertNotIn(forma, voci)

    def test_l_accento_sulla_radice_solo_con_la_a(self):
        fini = [("a", True), ("ò", False)]
        self.assertEqual(fratello_dati.coniugate("magnàr", fini),
                         {"magna", "magnò"})
        self.assertEqual(fratello_dati.coniugate("purtàr", fini), {"purtò"})

    def test_la_qu(self):
        legge, _ = fratello_dati.moduli(patto._fratello())
        self.assertEqual(suoni(fratello_dati.suona(legge, "quel")),
                         ("k", "w", "e", "l"))
        # La `c` prima di `qu` non e' in fondo alla parola: resta dura.
        self.assertEqual(suoni(fratello_dati.suona(legge, "acquavita")),
                         suoni("/akwavita/"))

    def test_le_parole_dentro_le_locuzioni(self):
        fratello = patto._fratello()
        senza = {f for f, *_ in fratello_dati.voci(fratello, locuzioni=False)}
        con = {f: o for f, _, o in fratello_dati.voci(fratello)}
        for forma in ("tutt", "sempar", "drè"):
            self.assertNotIn(forma, senza)
            self.assertEqual(con.get(forma), "attestata", forma)
        # Italiano rimasto attaccato dalla scansione, e abbreviazioni.
        for forma in ("uomo", "specie", "sf", "sm"):
            self.assertNotIn(forma, con)

    def test_le_frasi_da_misurare_non_insegnano(self):
        fratello = patto._fratello()
        tutte = fratello_dati._dalle_locuzioni(fratello, "cittadino")
        tutti = [" ".join(p) for p in
                 fratello_dati.pezzi_di_locuzioni(fratello) if "tutt" in p]
        self.assertIn("tutt", tutte)
        self.assertNotIn("tutt", fratello_dati._dalle_locuzioni(
            fratello, "cittadino", tutti))


class TestLeMisure(unittest.TestCase):

    def test_la_simulazione_da_sempre_lo_stesso_numero(self):
        self.assertEqual(misura_vincolo.simula(VOCI, (1,), 5),
                         misura_vincolo.simula(VOCI, (1,), 5))

    def test_i_conti_dell_ascolto(self):
        # Quattro parole dette: una giusta, una recuperata, una fuori portata,
        # una che il modello non ha scritto.
        leggi = {"pan": "pan", "portàr": "portar", "portare": "portare",
                 "desideràr": "deziderar", "televisore": "televizore",
                 "brisa": "brisa"}
        brani = [{"id": "A1", "testo": "pan portàr desideràr"},
                 {"id": "A2", "testo": "brisa"}]
        ascolti = {"A1": "pan portare televisore", "A2": ""}
        e = misura_ascolto.confronta(brani, ascolti, Lessico(VOCI),
                                     leggi.get)
        self.assertEqual(e["dette"], 4)
        self.assertEqual(e["inventate"], 0)
        self.assertEqual(e["modello da solo"],
                         {"giuste": 1, "fa finta": 2, "perse": 1})
        self.assertEqual(e["con il vincolo"],
                         {"giuste": 2, "astenute": 1, "sbagliate": 0,
                          "perse": 1})

    def test_una_parola_in_piu_e_inventata(self):
        pan, can = tuple("pan"), tuple("kan")
        self.assertEqual(misura_ascolto.allinea([pan], [can, pan]),
                         [(None, can), (pan, pan)])

    def test_senza_brani_la_misura_non_passa(self):
        if patto._righe(os.path.join(patto._fratello(), "dati/audio.jsonl")):
            self.skipTest("adesso i brani ci sono")
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl") as f:
            f.write(json.dumps({"id": "A0001", "testo": "pane"}))
            f.flush()
            uscita = io.StringIO()
            with contextlib.redirect_stdout(uscita):
                self.assertEqual(misura_ascolto.main([f.name]), 1)
        self.assertIn("MISURA NON FATTA", uscita.getvalue())


class TestIlLessicoVero(unittest.TestCase):

    def test_solo_parole_singole_e_leggibili(self):
        voci = fratello_dati.voci(patto._fratello())
        self.assertGreater(len(voci), 10000)
        for forma, ipa, origine in voci:
            self.assertIn(origine, ("attestata", "derivata"))
            self.assertNotIn(" ", forma)
            self.assertTrue(suoni(ipa), "%s non ha suono" % forma)

    def test_la_scheda_ripete_le_coppie_del_fratello(self):
        coppie = {c["id"]: c for c in patto._righe(
            os.path.join(patto._fratello(), "dati/coppie.jsonl"))}
        with io.open(os.path.join(RADICE, "registrazioni/SCHEDA-FRASI.md"),
                     encoding="utf-8") as f:
            testo = f.read()
        righe = re.findall(r"^\| (F\d{4}) \| (.+?) \| (.+?) \|$", testo, re.M)
        self.assertEqual(len(righe), 37)
        for ident, italiano, ferrarese in righe:
            self.assertEqual((italiano, ferrarese),
                             (coppie[ident]["italiano"],
                              coppie[ident]["ferrarese"]))
        self.assertEqual(set(re.findall(r"F\d{4}", testo)), set(coppie),
                         "ogni coppia e' nella scheda o fra quelle escluse")


if __name__ == "__main__":
    unittest.main(verbosity=2)
