#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""I test del sito che non hanno bisogno di un browser né della rete.

Il giro intero, con un microfono e un server finti, lo fa `prova_sito.js`.
"""
from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITO = os.path.join(RADICE, "sito")
sys.path.insert(0, SITO)

import porta_al_traduttore as porta                          # noqa: E402


def leggi(nome: str) -> str:
    with io.open(os.path.join(SITO, nome), encoding="utf-8") as f:
        return f.read()


RIGA = {"chi": "parlante-1a2b3c4d", "varieta": "", "id": "P1",
        "parte": "correggi", "domanda": "P1", "italiano": "Tempo",
        "proposta": "Scutianella", "ferrarese": "Témp", "esito": "cambiata",
        "data": "2026-12-26", "tipo": "audio/webm;codecs=opus", "durata": 1.2,
        "avvisi": [], "voce": base64.b64encode(b"suono").decode()}


class TestDomande(unittest.TestCase):
    def setUp(self):
        testo = leggi("domande.js").split("window.DOMANDE = ", 1)[1]
        self.dati = json.loads(testo.strip().rstrip(";"))

    def test_ogni_domanda_ha_id_italiano_e_ferrarese(self):
        visti = set()
        for parte in ("correggi", "pronuncia"):
            for gruppo in self.dati[parte]:
                self.assertTrue(gruppo["righe"], gruppo["titolo"])
                for d in gruppo["righe"]:
                    self.assertRegex(d["id"], r"^[A-Za-z0-9_-]{1,64}$")
                    self.assertTrue(d["i"] and d["p"], d)
                    self.assertNotIn(d["id"], visti)
                    visti.add(d["id"])

    def test_da_leggere_non_ci_sono_lettere_da_linguisti(self):
        for gruppo in self.dati["pronuncia"]:
            for d in gruppo["righe"]:
                self.assertNotRegex(d["p"], "[ηžŽkK]", d)
                self.assertNotIn("b", d)


class TestPagina(unittest.TestCase):
    def test_parla_solo_con_il_server_della_raccolta(self):
        host = re.search(r"connect-src (\S+);", leggi("index.html")).group(1)
        self.assertIn("const SERVER = '%s/" % host, leggi("sito.js"))
        self.assertEqual(
            {host}, set(re.findall(r"https://[\w.-]+",
                                   leggi("sito.js") + leggi("index.html"))))

    def test_nessuna_chiave_segreta(self):
        tutto = "".join(leggi(n) for n in os.listdir(SITO)
                        if os.path.isfile(os.path.join(SITO, n)))
        self.assertNotRegex(tutto, r"sb_secret_|service_role|eyJhbGci|#k=[\w-]{20}")

    def test_l_accordo_dice_chi_riceve(self):
        testo = leggi("index.html")
        for parola in ("Supabase", "Anthropic", "non si pubblica", "Germania"):
            self.assertIn(parola, testo)


class TestPorta(unittest.TestCase):
    def test_apre_la_risposta_del_connettore(self):
        dentro = json.dumps([{"righe": [RIGA]}])
        incartata = json.dumps([{"type": "text", "text": json.dumps(
            {"result": "Attenzione.\n<untrusted-data-1>\n%s\n"
                       "</untrusted-data-1>\nFine" % dentro})}])
        self.assertEqual(porta.righe(incartata), [RIGA])

    def test_scrive_correzione_e_voce(self):
        solo_voce = dict(RIGA, id="P2", esito="detta", ferrarese="")
        with tempfile.TemporaryDirectory() as d:
            conti = porta.scrivi([RIGA, solo_voce], d)
            self.assertEqual(conti, {"correzioni": 1, "da guardare": 1, "voci": 2})
            with io.open(os.path.join(d, "correzioni.jsonl"),
                         encoding="utf-8") as f:
                riga = json.loads(f.read())
            self.assertEqual((riga["tipo"], riga["ferrarese"], riga["varieta"]),
                             ("correzione", "Témp", "cittadino"))
            with open(os.path.join(d, "voci", "parlante-1a2b3c4d_P1.webm"),
                      "rb") as f:
                self.assertEqual(f.read(), b"suono")
            with io.open(os.path.join(d, "voci.jsonl"), encoding="utf-8") as f:
                voci = [json.loads(x) for x in f]
            self.assertEqual([(v["audio"], v["ferrarese"], v["esito"])
                              for v in voci],
                             [("voci/parlante-1a2b3c4d_P1.webm", "Témp",
                               "cambiata"),
                              ("voci/parlante-1a2b3c4d_P2.webm", "", "detta")])

    def test_un_nome_cattivo_non_esce_dalla_cartella(self):
        self.assertEqual(porta.nome_audio(dict(RIGA, id="../../x")),
                         "parlante-1a2b3c4d_x.webm")

    def test_le_voci_non_entrano_nel_repository(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(porta.main(["x", os.path.join(RADICE, "v")]), 1)


if __name__ == "__main__":
    unittest.main()
