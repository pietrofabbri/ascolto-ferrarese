#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""I test della pagina per registrare e del programma che apre il suo file.

L'audio di prova e' un fischio fabbricato qui, in una cartella temporanea:
nessuna voce, e niente che resti nel repository. La pagina dentro un browser
la prova `prove/prova_pagina.js`, che la CI non fa girare.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import io
import json
import math
import os
import re
import struct
import sys
import tempfile
import unittest
import wave
import zlib

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(RADICE, "prove"),
                os.path.join(RADICE, "registrazioni")]

import apri_registrazioni as apri                            # noqa: E402
import controlla_accoppiamento as patto                      # noqa: E402

with io.open(os.path.join(RADICE, "registrazioni/pagina.html"),
             encoding="utf-8") as _f:
    PAGINA = _f.read()

# Due refusi della fonte che sulla pagina si leggono corretti.
CORRETTE = {
    "F0029": "Furbo come l'oca di Fergnani, che era in Po ed è andata a casa "
             "a bere",
    "F0032": "Innamorarsi come i gatti",
}


def fischio(secondi: float = 1.0, forza: int = 9000) -> bytes:
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(8000)
        w.writeframes(b"".join(
            struct.pack("<h", int(forza * math.sin(i * 0.35)))
            for i in range(int(8000 * secondi))))
    return b.getvalue()


def brano() -> dict:
    return {"tipo": "audio/wav", "durata": 1.0, "quando": "",
            "base64": base64.b64encode(fischio()).decode()}


def arrivato(**cambi) -> dict:
    d = {"formato": "registrazioni-ferrarese", "versione": 1,
         "creato": "2026-12-24T10:00:00.000Z",
         "consenso": {"testo": "2026-12-24", "usi": ["gioco", "sito"],
                      "programma": ["misura"], "adulto": True,
                      "accordo": "2026-12-24T09:00:00.000Z", "voce": brano()},
         "persona": {"voce": "una voce di prova", "luogo": "Bondeno",
                     "varieta": "occidentale"},
         "frasi": [{"id": "F0002", "scritto": "a n'agh ved\nbrisa",
                    "saltata": False, "audio": brano()},
                   {"id": "F0003", "scritto": "", "saltata": True},
                   {"id": "F0005", "scritto": "am son scurdà", "saltata": False},
                   {"id": "F0061", "scritto": "", "saltata": False,
                    "audio": brano()}]}
    d.update(cambi)
    return d


class LaPagina(unittest.TestCase):
    def test_le_frasi_sono_quelle_della_scheda(self):
        with io.open(os.path.join(RADICE, "registrazioni/SCHEDA-FRASI.md"),
                     encoding="utf-8") as f:
            a, b = f.read().split("## Parte B")
        a, p = a.split("## Parte P")
        attese = [(i, parte, CORRETTE.get(i, t[0].upper() + t[1:]))
                  for parte, pezzo in (("A", a), ("P", p), ("B", b))
                  for i, t in re.findall(r"^\| ([FV]\d{4,5}f?) \| (.+?) \|", pezzo,
                                         re.M)]
        trovate = re.findall(
            r'<li data-id="([FV]\d+f?)" data-parte="([APB])">(.+?)</li>', PAGINA)
        self.assertEqual(trovate, attese)

    def test_chi_parla_non_vede_il_ferrarese(self):
        with io.open(os.path.join(RADICE, "registrazioni/SCHEDA-FRASI.md"),
                     encoding="utf-8") as f:
            righe = re.findall(r"^\| F\d{4} \| (.+?) \| (.+?) \|$", f.read(),
                               re.M)
        for italiano, ferrarese in righe:
            if ferrarese.lower() != italiano.lower():
                self.assertNotIn(ferrarese.lower(), PAGINA.lower())

    def test_niente_rete(self):
        self.assertEqual(re.findall(r"https?://", PAGINA), [])
        self.assertIn("default-src 'none'", PAGINA)
        self.assertIn("connect-src 'none'", PAGINA)
        for vietato in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket",
                        "EventSource", "<iframe", " src=", "@import", "url("):
            self.assertNotIn(vietato, PAGINA)

    def test_il_tasto_vale_quello_che_dice_il_testo(self):
        # La pagina non fa scegliere: il file deve dire quello che c'e' scritto.
        scelte = re.search(r"var SCELTE = \{(.+?)\};", PAGINA).group(1)
        self.assertEqual(
            {k: re.findall(r"'(\w+)'", v)
             for k, v in re.findall(r"(\w+): \[(.+?)\]", scelte)},
            {"usi": ["interno"], "imita": ["no"],
             "programma": ["misura", "trascrizione", "claude"]})
        for detto in ("non si pubblica e non si imita", "Claude",
                      "trasforma la voce in testo", "si possono pubblicare scritte"):
            self.assertIn(detto, PAGINA)
        self.assertNotIn("'checkbox'", PAGINA)

    def test_il_consenso_approvato_non_cambia(self):
        # Pietro, 25/12/2026: una schermata e un tasto; serve la pronuncia, la voce
        # non si pubblica e non si imita. Se cambia, cambia anche la data in
        # TESTO_CONSENSO, e lo decide lui.
        testo = "".join(re.findall(
            r'<section id="t-\w+">.*?</section>', PAGINA, re.S))
        self.assertEqual(hashlib.sha256(testo.encode()).hexdigest(),
                         "aa8184363e39d2009d085a70dd466b188e0dd9955e8a77a249e303981425de77")


class IlProgramma(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.dove = self._t.name

    def apri(self, d, *altro, testa="Registrazioni in ferrarese.\n"):
        percorso = os.path.join(self.dove, "un nome qualunque.txt")
        with io.open(percorso, "w", encoding="utf-8") as f:
            f.write(testa + (d if isinstance(d, str)
                             else json.dumps(d, ensure_ascii=False)))
        return self.lancia(percorso, *altro)

    def lancia(self, *argomenti):
        self.uscita = os.path.join(self.dove, "uscita")
        self.detto = io.StringIO()
        with contextlib.redirect_stdout(self.detto), \
                contextlib.redirect_stderr(self.detto):
            return apri.main(list(argomenti) + ["--in", self.uscita])

    def righe(self):
        with io.open(os.path.join(self.uscita, "audio.jsonl"),
                     encoding="utf-8") as f:
            return [json.loads(r) for r in f]

    def test_apre_e_prepara_le_righe(self):
        self.assertEqual(self.apri(arrivato(), "--primo", "7"), 0,
                         self.detto.getvalue())
        righe = self.righe()
        self.assertEqual([(r["id"], r["riferimento"]) for r in righe],
                         [("A0007", "F0002"), ("A0008", "F0061")])
        r = righe[0]
        self.assertEqual(r["italiano"], "non ci vedo niente")
        self.assertEqual(r["luogo"], "Bondeno, 2026")
        self.assertEqual(r["testo"], "")
        self.assertIn("a n'agh ved brisa", r["nota"])
        self.assertIn("uso scelto: gioco, sito; programma: misura", r["nota"])
        self.assertEqual(r["consenso"], "verbale")
        self.assertAlmostEqual(r["durata"], 1.0, delta=0.2)
        for r in righe:
            self.assertIs(r["pubblicabile"], False)
            self.assertTrue(os.path.getsize(
                os.path.join(self.uscita, "audio", r["file"])))
        self.assertIn("am son scurdà", self.detto.getvalue())

    def test_i_controlli_del_traduttore_le_accettano(self):
        self.assertEqual(self.apri(arrivato()), 0)
        fratello = patto._fratello()
        self.assertIsNotNone(fratello, "serve il repository fratello")
        sys.path.insert(0, os.path.join(fratello, "sorgenti"))
        self.addCleanup(sys.path.remove, os.path.join(fratello, "sorgenti"))
        from traduttore import audio
        archivio = audio.Archivio.da_file(
            os.path.join(self.uscita, "audio.jsonl"))
        self.assertEqual(len(archivio), 2)
        self.assertEqual(audio.controlla_archivo(
            archivio, os.path.join(self.uscita, "audio")), [])
        with io.open(os.path.join(fratello, "dati/audio.jsonl"),
                     encoding="utf-8") as f:
            esempio = [r for r in f if r.startswith('// {"id"')][0]
        self.assertEqual(list(self.righe()[0]), list(json.loads(esempio[3:])))

    def test_senza_la_voce_il_consenso_resta_vuoto(self):
        d = arrivato()
        d["consenso"]["voce"] = None
        self.assertEqual(self.apri(d), 0)
        self.assertEqual({r["consenso"] for r in self.righe()}, {""})
        self.assertIn("foglio firmato", self.detto.getvalue())

    def test_il_tasto_basta_e_il_resto_lo_dice_chi_riapre(self):
        def dalla_pagina():
            d = arrivato(persona={"voce": "", "luogo": "", "varieta": ""})
            d["consenso"].update(come="tasto", voce=None, usi=["interno"],
                                 imita=["no"])
            return d
        self.assertEqual(self.apri(dalla_pagina()), 0)
        r = self.righe()[0]
        self.assertEqual((r["consenso"], r["voce"], r["varieta"], r["luogo"]),
                         ("dalla pagina", "una voce ferrarese", "", "2026"))
        self.assertIs(r["pubblicabile"], False)
        self.assertIn("--varieta", self.detto.getvalue())
        self.assertNotIn("foglio firmato", self.detto.getvalue())
        self.setUp()
        self.assertEqual(self.apri(dalla_pagina(), "--varieta", "centrale",
                                   "--luogo", "Villanova"), 0)
        r = self.righe()[0]
        self.assertEqual((r["varieta"], r["luogo"]),
                         ("centrale", "Villanova, 2026"))

    def test_col_foglio_firmato_e_scritto(self):
        self.assertEqual(self.apri(arrivato(), "--consenso-scritto"), 0)
        self.assertEqual({r["consenso"] for r in self.righe()}, {"scritto"})

    def test_chi_dice_no_al_programma_si_vede(self):
        d = arrivato()
        d["consenso"]["programma"] = ["no"]
        self.assertEqual(self.apri(d), 0)
        self.assertIn("NON vanno in misura_ascolto", self.detto.getvalue())
        self.assertIn("programma: no", self.righe()[0]["nota"])

    def test_a_claude_solo_se_lo_sceglie(self):
        d = arrivato()
        d["consenso"]["programma"] = ["misura"]
        self.assertEqual(self.apri(d), 0)
        self.assertIn("NON si mandano a Claude", self.detto.getvalue())

    def test_a_claude_se_lo_sceglie(self):
        d = arrivato()
        d["consenso"]["programma"] = ["misura", "claude"]
        self.assertEqual(self.apri(d), 0)
        self.assertNotIn("NON si mandano a Claude", self.detto.getvalue())
        self.assertIn("programma: misura, claude", self.righe()[0]["nota"])

    def test_la_voce_artificiale_solo_se_la_sceglie(self):
        for scelta, detto in ((None, "NON si fa nessuna voce"),
                              (["no"], "NON si fa nessuna voce"),
                              (["boh"], "NON si fa nessuna voce"),
                              (["no", "si"], "NON si fa nessuna voce"),
                              (["si"], "si', solo per dire parole")):
            with self.subTest(scelta):
                d = arrivato()
                if scelta is not None:
                    d["consenso"]["imita"] = scelta
                r = apri.racconto(self.letto(d), [], [], "verbale")
                self.assertIn(detto, r)
                self.assertEqual("NON si fa nessuna voce" in r,
                                 scelta != ["si"])

    def letto(self, d):
        percorso = os.path.join(self.dove, "x.txt")
        with io.open(percorso, "w", encoding="utf-8") as f:
            f.write(json.dumps(d))
        return apri.leggi_file(percorso)

    def test_senza_la_misura_il_foglio_lo_dice(self):
        # Successo davvero alla prima prova: scelto Claude, e non la misura.
        for scelte, vietato in ((["claude"], True), (["trascrizione"], True),
                                (["no"], True), (["misura"], False),
                                (["misura", "claude"], False)):
            with self.subTest(scelte):
                d = arrivato()
                d["consenso"]["programma"] = scelte
                r = apri.racconto(self.letto(d), [], [], "verbale")
                self.assertEqual("NON vanno in misura_ascolto.py" in r, vietato)

    def test_la_parola_si_cerca_e_la_sua_frase_no(self):
        d = arrivato()
        d["frasi"] = [{"id": i, "scritto": "", "saltata": False,
                       "audio": brano()} for i in ("V0019", "V0019f")]
        self.assertEqual(self.apri(d), 0)
        a, b = self.righe()
        self.assertEqual((a["riferimento"], a["italiano"]), ("V0019", "Pane"))
        self.assertEqual((b["riferimento"], b["italiano"]),
                         ("", "Compra il pane"))
        self.assertIn("contiene la voce V0019", b["nota"])

    def test_quello_che_non_si_apre(self):
        senza = arrivato()
        senza["consenso"]["accordo"] = ""
        strana = arrivato()
        strana["frasi"][0]["id"] = "../../F0002"
        rovinata = arrivato()
        rovinata["frasi"][0]["audio"]["base64"] = "non e' base64"
        for d in (senza, strana, rovinata, arrivato(versione=2),
                  arrivato(formato="altro"), arrivato(frasi=None),
                  json.dumps(arrivato())[:-900], "niente", "[1]"):
            self.assertEqual(self.apri(d), 1)
            self.assertIn("ERRORE", self.detto.getvalue())
            self.assertFalse(os.path.exists(self.uscita))

    def test_un_audio_cambiato_nel_viaggio(self):
        # Un carattere diverso resta base64 valido: lo vede solo la controprova.
        d = arrivato()
        for f in (d["frasi"][0], d["frasi"][3]):
            f["audio"].update(byte=len(fischio()), crc=zlib.crc32(fischio()))
        self.assertEqual(self.apri(d), 0, self.detto.getvalue())
        self.assertNotIn("Rovinati", self.detto.getvalue())
        self.setUp()
        b = d["frasi"][0]["audio"]["base64"]
        d["frasi"][0]["audio"]["base64"] = \
            b[:900] + ("B" if b[900] != "B" else "C") + b[901:]
        self.assertEqual(self.apri(d), 1)
        self.assertIn("F0002 e' rovinato", self.detto.getvalue())
        self.assertEqual(self.apri(d, "--lascia-i-rovinati"), 0)
        self.assertEqual([r["riferimento"] for r in self.righe()], ["F0061"])
        self.assertRegex(self.detto.getvalue(), r"lasciati fuori: F0002\.")

    def test_un_audio_muto_o_piu_corto_si_segnala(self):
        d = arrivato()
        d["frasi"][0]["audio"]["base64"] = \
            base64.b64encode(fischio(forza=100)).decode()
        d["frasi"][3]["audio"].update(durata=9, avvisi=["interrotta", "x"])
        self.assertEqual(self.apri(d), 0)
        self.assertRegex(self.detto.getvalue(), r"A0001 \(F0002\): quasi muta")
        self.assertRegex(self.detto.getvalue(),
                         r"A0002 \(F0061\): si e' fermata.*1\.\d secondi invece")

    def piu_file(self, *quali):
        nomi = []
        for i, d in enumerate(quali):
            nomi.append(os.path.join(self.dove, "file (%d).txt" % i))
            with io.open(nomi[-1], "w", encoding="utf-8") as f:
                json.dump(d, f)
        return self.lancia(*nomi)

    def test_mandato_due_volte(self):
        vecchio, nuovo = arrivato(), arrivato(creato="2026-12-25T10:00:00.000Z")
        self.assertEqual(self.piu_file(vecchio, vecchio), 0)
        self.assertEqual(len(self.righe()), 2)
        self.assertNotIn("Rifatte", self.detto.getvalue())
        self.setUp()
        nuovo["frasi"][0]["audio"]["base64"] = \
            base64.b64encode(fischio(2)).decode()
        del nuovo["frasi"][3]
        for ordine in ((vecchio, nuovo), (nuovo, vecchio)):
            self.setUp()
            self.assertEqual(self.piu_file(*ordine), 0)
            self.assertAlmostEqual(self.righe()[0]["durata"], 2, delta=0.2)
            self.assertEqual(len(self.righe()), 1)
            self.assertIn("Rifatte dopo il primo invio: F0002",
                          self.detto.getvalue())
            self.assertIn("forse tolte apposta: F0061", self.detto.getvalue())

    def test_due_persone_non_si_mescolano(self):
        altra = arrivato(persona={"voce": "un'altra", "luogo": "Goro",
                                  "varieta": "orientale"})
        self.assertEqual(self.piu_file(arrivato(), altra), 1)
        self.assertIn("uno alla volta", self.detto.getvalue())
        self.assertFalse(os.path.exists(self.uscita))

    def test_non_scrive_in_un_repository_ne_sopra(self):
        os.mkdir(os.path.join(self.dove, ".git"))
        self.assertEqual(self.apri(arrivato()), 1)
        self.assertIn("dentro un repository", self.detto.getvalue())
        os.rmdir(os.path.join(self.dove, ".git"))
        os.mkdir(os.path.join(self.dove, "uscita"))
        self.assertEqual(self.apri(arrivato()), 1)
        self.assertIn("esiste gia'", self.detto.getvalue())

    def test_un_audio_illeggibile_non_ferma_gli_altri(self):
        d = arrivato()
        d["frasi"][0]["audio"]["base64"] = base64.b64encode(b"x" * 900).decode()
        self.assertEqual(self.apri(d), 0)
        self.assertEqual(len(self.righe()), 2)
        self.assertRegex(self.detto.getvalue(), r"non si apre\).*A0001")

    def test_i_messaggi_vocali(self):
        c = os.path.join(self.dove, "vocali")
        os.mkdir(c)
        for n in ("0", "2", "37"):
            with open(os.path.join(c, n + ".wav"), "wb") as f:
                f.write(fischio())
        self.assertEqual(self.lancia(
            "--vocali", c, "--voce", "x", "--luogo", "Goro",
            "--varieta", "orientale", "--usi", "interno",
            "--programma", "misura"), 0, self.detto.getvalue())
        self.assertEqual([(r["riferimento"], r["consenso"])
                          for r in self.righe()],
                         [("F0002", "verbale"), ("F0021", "verbale")])
        with open(os.path.join(c, "PTT-1.wav"), "wb") as f:
            f.write(b"")
        self.uscita = None
        self.assertEqual(self.lancia("--vocali", c), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
