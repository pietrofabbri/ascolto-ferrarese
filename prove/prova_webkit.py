#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""La pagina delle registrazioni dentro WebKitGTK, il parente piu' vicino a Safari.

    xvfb-run -a python3 prove/prova_webkit.py

Serve il pacchetto `webkit2gtk-driver`. **Non e' un iPhone**: qui il motore e'
lo stesso, ma il microfono e' finto e MediaRecorder non c'e'. Percio' si prova
due volte: com'e' (la pagina deve ripiegare sull'app del telefono), e con un
registratore finto che restituisce un mp4 vero, come farebbe Safari.
"""
from __future__ import annotations

import base64
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BROWSER = "/usr/lib/x86_64-linux-gnu/webkit2gtk-4.1/MiniBrowser"
with open(os.path.join(RADICE, "registrazioni/pagina.html"), "rb") as _f:
    PAGINA = _f.read()

SAFARI = """
<script>
  window.brani = %s; window.giri = 0;
  window.MediaRecorder = function (s, o) {
    this.state = 'inactive'; this.mimeType = 'audio/mp4'; var io = this;
    this.start = function () { io.state = 'recording'; };
    this.stop = function () { io.state = 'inactive'; var t = atob(window.brani[window.giri++]), b = new Uint8Array(t.length), i;
      for (i = 0; i < t.length; i++) b[i] = t.charCodeAt(i);
      setTimeout(function () { io.ondataavailable({ data: new Blob([b], { type: 'audio/mp4' }) }); io.onstop(); }, 50); };
  };
  window.MediaRecorder.isTypeSupported = function (t) { return /^audio\\/mp4/.test(t); };
</script><head>"""


class Servizio(http.server.BaseHTTPRequestHandler):
    brani = "[]"

    def do_GET(self):
        corpo = PAGINA
        if self.path.startswith("/safari"):
            corpo = PAGINA.replace(b"<head>", (SAFARI % self.brani).encode(), 1)
        self.send_response(200)
        self.send_header("content-type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *a):
        pass


class Finestra:
    def __init__(self, porta: int):
        self.base = "http://127.0.0.1:%d" % porta
        s = self.chiedi("POST", "/session", {"capabilities": {"alwaysMatch": {
            "webkitgtk:browserOptions": {"binary": BROWSER, "args": [
                "--automation", "--enable-media-stream=true",
                "--enable-mock-capture-devices=true"]}}}})
        self.s = "/session/" + s["sessionId"]

    def chiedi(self, modo, via, dati=None):
        r = urllib.request.Request(
            self.base + via, method=modo,
            data=None if dati is None else json.dumps(dati).encode())
        return json.load(urllib.request.urlopen(r, timeout=40))["value"]

    def js(self, codice, *a):
        return self.chiedi("POST", self.s + "/execute/sync",
                           {"script": codice, "args": list(a)})

    def attesa(self, codice, *a):
        return self.chiedi("POST", self.s + "/execute/async",
                           {"script": codice, "args": list(a)})

    def vai(self, indirizzo):
        self.chiedi("POST", self.s + "/url", {"url": indirizzo})

    def aspetta(self, testo, quanto=10.0):
        fine = time.time() + quanto
        while time.time() < fine:
            visto = self.js("return document.getElementById('app').innerText")
            if testo in visto:
                return visto
            time.sleep(0.1)
        raise AssertionError("non compare «%s». Si vede:\n%s" % (testo, visto))

    def tocca(self, testo):
        """Un tocco vero del motore, sull'elemento che contiene il testo."""
        time.sleep(0.4)      # piu' lento di un tocco doppio
        e = self.js(
            "var t = arguments[0]; return [].filter.call(document.querySelectorAll("
            "'#app button, #app .scelta'), function (b) { return b.innerText.indexOf(t) >= 0; })[0]", testo)
        assert e, "manca il tasto «%s»" % testo
        self.chiedi("POST", "%s/element/%s/click" % (self.s, list(e.values())[0]), {})

    def scrivi(self, scelta, testo):
        e = self.chiedi("POST", self.s + "/element",
                        {"using": "css selector", "value": scelta})
        self.chiedi("POST", "%s/element/%s/value" % (self.s, list(e.values())[0]),
                    {"text": testo})

    def consenso(self):
        self.tocca("Cominciamo")
        self.tocca("Avanti")
        self.tocca("Si può usare nel videogioco")
        self.tocca("Avanti")
        self.tocca("Sì, la registrazione può")
        self.tocca("Avanti")
        self.tocca("No, la mia voce")
        self.tocca("Avanti")
        self.scrivi("#nome", "prova")
        self.tocca("Avanti")
        self.scrivi("#luogo", "Goro")
        self.tocca("Verso il mare")
        self.tocca("Avanti")
        self.tocca("Ho più di 18 anni")
        self.tocca("Ho letto, e sono")
        self.tocca("Avanti")
        self.aspetta("Una prova, prima di cominciare")


# Il file che la pagina ha preparato, preso mentre lo salva.
PRENDI = """
var c = arguments[arguments.length - 1], vero = URL.createObjectURL;
URL.createObjectURL = function (f) { var r = new FileReader();
  r.onload = function () { c(r.result); }; r.readAsText(f); return vero.call(URL, f); };
HTMLAnchorElement.prototype.click = function () {};
[].filter.call(document.querySelectorAll('#app button'), function (b) {
  return /Salva il file|altro modo/.test(b.innerText); })[0].click();"""


def apri(testo, temp, nome):
    file, uscita = os.path.join(temp, nome + ".txt"), os.path.join(temp, nome)
    with open(file, "w", encoding="utf-8") as f:
        f.write(testo)
    subprocess.run([sys.executable, os.path.join(
        RADICE, "registrazioni/apri_registrazioni.py"), file, "--in", uscita],
        check=True, stdout=subprocess.PIPE)
    with open(os.path.join(uscita, "audio.jsonl"), encoding="utf-8") as f:
        return uscita, [json.loads(r) for r in f]


def com_e(w, u, temp, brani):
    """MediaRecorder non va: si passa all'app del telefono, senza bloccarsi."""
    w.vai(u + "/vera")
    w.aspetta("Cominciamo")
    w.consenso()
    w.tocca("Registra")
    w.aspetta("Registra con l'app del telefono")
    w.aspetta("Riprova con il microfono")


def come_safari(w, u, temp, brani):
    w.vai(u + "/safari")
    w.aspetta("Avevi già cominciato")
    w.tocca("Continua da dove eri")
    for i in range(4):
        if i:
            w.aspetta("Frase %d di 12" % i)
        w.tocca("Registra")
        w.aspetta("Parla adesso")
        time.sleep(0.8)
        w.tocca("Ho finito")
        visto = w.aspetta("Registrata")
        assert "fermata da sola" not in visto and "quasi niente" not in visto, visto
        if i < 3:
            w.tocca("Avanti" if i == 0 else "Va bene, avanti")
    w.tocca("Riascolta")            # qui l'mp4 non si puo' sentire: lo deve dire
    time.sleep(0.6)
    # Chiusa e riaperta: gli audio stanno nell'archivio del motore.
    w.js("window.onbeforeunload = null")
    w.vai(u + "/safari")
    w.aspetta("hai fatto 3 frasi")
    w.tocca("Continua da dove eri")
    w.tocca("Per oggi basta")
    w.aspetta("Salva il file")
    time.sleep(0.4)
    uscita, righe = apri(w.attesa(PRENDI), temp, "safari")
    assert [r["riferimento"] for r in righe] == ["F0001", "F0002", "F0003"]
    for i, r in enumerate(righe):
        with open(os.path.join(uscita, "grezzi", r["id"] + ".m4a"), "rb") as f:
            assert f.read() == base64.b64decode(brani[i + 1]), r["id"]
        assert r["file"].endswith(".mp3") and abs(r["durata"] - 1.2) < 0.2, r
    with open(os.path.join(uscita, "grezzi", "consenso.m4a"), "rb") as f:
        assert f.read() == base64.b64decode(brani[0])


def main() -> int:
    with tempfile.TemporaryDirectory() as temp:
        brani = []
        for i in range(5):
            m = os.path.join(temp, "%d.m4a" % i)
            subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                            "sine=f=%d:d=1.2" % (300 + 50 * i), "-c:a", "aac", m],
                           check=True)
            with open(m, "rb") as f:
                brani.append(base64.b64encode(f.read()).decode())
        Servizio.brani = json.dumps(brani)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Servizio)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        porta = 20000 + os.getpid() % 30000
        guida = subprocess.Popen(["WebKitWebDriver", "--port=%d" % porta],
                                 stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
        male, w = 0, None
        try:
            time.sleep(1)
            w = Finestra(porta)
            for prova in (com_e, come_safari):
                try:
                    prova(w, "http://localhost:%d" % server.server_port, temp, brani)
                    print("ok     " + prova.__name__)
                except (AssertionError, urllib.error.HTTPError) as e:
                    male += 1
                    corpo = e.read().decode() if hasattr(e, "read") else ""
                    print("MALE   %s: %s %s" % (prova.__name__, e, corpo[:500]))
        finally:
            if w:
                w.chiedi("DELETE", w.s)
            guida.terminate()
            guida.wait()
            server.shutdown()
        return 1 if male else 0


if __name__ == "__main__":
    sys.exit(main())
