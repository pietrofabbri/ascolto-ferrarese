# -*- coding: utf-8 -*-
"""I modelli acustici: da un file audio alle tabelle dei suoni.

Sono tre, e decidono insieme:

- `facebook/wav2vec2-xlsr-53-espeak-cv-ft` (Meta, licenza Apache 2.0), addestrato
  a scrivere IPA in molte lingue, il piu' bravo da solo;
- MultIPA (Taguchi e altri, 2023), dal progetto `ctaguchi/multipa` con licenza
  MIT. Da solo sbaglia di piu', ma in punti diversi;
- `Cnam-LMSSC/wav2vec2-italian-phonemizer` (licenza MIT), che conosce solo
  l'italiano e per questo sente meglio la `r` e la `n` in fondo alla parola.

**Nessuno dei tre ha mai studiato il ferrarese.** Il quarto si': e' il primo,
rifinito su voci vere, e sta solo sul computer dove e' stato addestrato (vedi
`quali`). Perche' questi, e perche' insieme: vedi `MISURE.md`.

Girano sul computer di chi ha la registrazione. L'audio non esce mai di li'. La
rete si usa una volta sola, per scaricarli, e solo se lo si chiede.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "..", "..", "sorgenti"))
from ascolto import udito                                        # noqa: E402

# (nome, versione, peso). La versione e' esatta: un modello che cambia sotto i
# piedi cambia le misure. I pesi sono scelti su meta' delle voci e
# controllati sull'altra meta'.
MODELLI = (
    ("facebook/wav2vec2-xlsr-53-espeak-cv-ft",
     "2c733782da5604684829819a5eb744c193fe9398", 1.0),
    ("ctaguchi/wav2vec2-large-xlsr-japlmthufielta-ipa1000-ns",
     "f03b7a7370ee2ee8f025190608651be8af082a61", 0.15),
    ("Cnam-LMSSC/wav2vec2-italian-phonemizer",
     "9373b68cac253d695196049f8df3f2985f3db4ae", 0.45),
)
# Quello che non serve: dove i pesi ci sono in due formati si prende il primo.
SALTA = {"Cnam-LMSSC/wav2vec2-italian-phonemizer": ["pytorch_model.bin"]}
CAMPIONI = 16000

# Il primo modello rifinito su voci ferraresi e vicine, con il permesso di chi le
# ha raccolte. I pesi stanno solo sul computer dove e' stato addestrato: non sono
# in nessun repository e il programma non li cerca in rete. Se la cartella c'e',
# prende il posto del primo modello; se non c'e', tutto resta com'era.
LOCALE = os.path.expanduser(os.environ.get(
    "ORECCHIO_FERRARESE", "~/orecchio/ferrarese"))
# Accanto al modello ferrarese resta solo quello da cui viene, che pesa poco:
# l'italiano e MultIPA sulle stesse voci facevano perdere le `e` e le `o`.
PESO_DEL_PRIMO = 0.2


def quali(locale: str = LOCALE) -> tuple:
    """I modelli da usare: con quello ferrarese al primo posto, se c'e'."""
    if not os.path.isfile(os.path.join(locale, "config.json")):
        return MODELLI
    return ((locale, "", 1.0), MODELLI[0][:2] + (PESO_DEL_PRIMO,))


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
    """I modelli caricati. `ascolta` da' quello che serve a `udito.Ascolto`."""

    def __init__(self, scarica: bool = False, modelli=None):
        modelli = quali() if modelli is None else modelli
        # Il modello ferrarese le vocali aperte le ha studiate: niente spinta.
        self.aperte = {} if os.path.isdir(modelli[0][0]) else udito.APERTE
        if not scarica:
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
        import torch
        from huggingface_hub import snapshot_download
        from transformers import Wav2Vec2ForCTC
        self._torch = torch
        self.dove = "mps" if torch.backends.mps.is_available() else "cpu"
        self.modelli = []
        for nome, versione, peso in modelli:
            cartella = nome if os.path.isdir(nome) else snapshot_download(
                                         nome, revision=versione,
                                         ignore_patterns=[
                                             ".gitattributes", "*.md",
                                             *SALTA.get(nome, [])],
                                         local_files_only=not scarica)
            with open(os.path.join(cartella, "vocab.json"),
                      encoding="utf-8") as f:
                vocabolario = json.load(f)
            modello = Wav2Vec2ForCTC.from_pretrained(cartella)
            modello.to(self.dove).eval()
            self.modelli.append((
                modello, sorted(vocabolario, key=vocabolario.get),
                modello.config.pad_token_id, peso))

    def ascolta(self, audio) -> list:
        """(tabella, simboli, vuoto, peso) per ogni modello.

        La tabella ha una riga ogni 20 millesimi di secondo.
        """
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
        fuori = []
        for modello, simboli, vuoto, peso in self.modelli:
            with torch.no_grad():
                y = modello(x[None].to(self.dove)).logits[0].float().cpu()
            fuori.append((torch.log_softmax(y, -1).tolist(), simboli, vuoto,
                          peso))
        return fuori
