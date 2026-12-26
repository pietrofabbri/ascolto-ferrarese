# -*- coding: utf-8 -*-
"""Il modello acustico: da un file audio alla tabella dei suoni.

E' `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (Xu e altri, 2021; licenza Apache
2.0), addestrato a scrivere IPA in molte lingue. **Non ha mai sentito il
ferrarese.** Perche' questo e non un altro: vedi `MISURE.md`.

Gira sul computer di chi ha la registrazione. L'audio non esce mai di li'. La
rete si usa una volta sola, per scaricare il modello, e solo se lo si chiede.
"""
from __future__ import annotations

import json
import os
import subprocess

NOME = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
# La versione esatta: un modello che cambia sotto i piedi cambia le misure.
VERSIONE = "2c733782da5604684829819a5eb744c193fe9398"
CAMPIONI = 16000


def leggi_audio(percorso: str):
    """Qualunque formato (webm, m4a, wav) a 16 kHz, un canale. Serve ffmpeg."""
    import numpy
    fatto = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", percorso, "-f", "f32le",
         "-ac", "1", "-ar", str(CAMPIONI), "-"], capture_output=True)
    if fatto.returncode:
        raise ValueError("ffmpeg non legge %s: %s" % (
            percorso, fatto.stderr.decode("utf-8", "replace").strip()[-300:]))
    return numpy.frombuffer(fatto.stdout, dtype="float32")


class Orecchio:
    """Il modello caricato. `simboli` sono i segni, nell'ordine delle colonne."""

    vuoto = 0

    def __init__(self, scarica: bool = False):
        if not scarica:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import torch
        from huggingface_hub import snapshot_download
        from transformers import Wav2Vec2ForCTC
        cartella = snapshot_download(NOME, revision=VERSIONE,
                                     local_files_only=not scarica)
        with open(os.path.join(cartella, "vocab.json"), encoding="utf-8") as f:
            vocabolario = json.load(f)
        self.simboli = sorted(vocabolario, key=vocabolario.get)
        self._torch = torch
        self.dove = "mps" if torch.backends.mps.is_available() else "cpu"
        self.modello = Wav2Vec2ForCTC.from_pretrained(cartella)
        self.modello.to(self.dove).eval()

    def ascolta(self, audio) -> list:
        """La tabella: una riga ogni 20 millesimi di secondo."""
        torch = self._torch
        # Il modello ha una finestra di 25 ms e ne vuole piu' d'una: sotto il
        # decimo di secondo non c'e' una parola, e sarebbe un errore oscuro.
        if len(audio) < CAMPIONI // 10:
            raise ValueError("audio troppo corto: %.2f secondi"
                             % (len(audio) / CAMPIONI))
        if float(abs(audio).max()) < 1e-4:
            raise ValueError("audio muto")
        x = torch.tensor(audio)
        x = (x - x.mean()) / torch.sqrt(x.var(unbiased=False) + 1e-7)
        with torch.no_grad():
            y = self.modello(x[None].to(self.dove)).logits[0].float().cpu()
        return torch.log_softmax(y, -1).tolist()
