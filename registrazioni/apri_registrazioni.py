#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apre il file che torna dalla pagina, e prepara le righe del manifesto.

    python3 registrazioni/apri_registrazioni.py FILE.txt [--in CARTELLA]

Se la persona ha mandato piu' volte, si danno tutti i file insieme: vale il piu'
recente, che contiene anche le frasi di prima, e quello che c'era solo in uno
vecchio viene detto.

oppure, se la persona ha risposto con i messaggi vocali di WhatsApp, salvati in
una cartella con il numero della frase come nome (1.opus, 2.opus, ...; 0.opus
e' il messaggio con il consenso):

    python3 registrazioni/apri_registrazioni.py --vocali CARTELLA \\
        --voce "come vuole essere citata" --luogo Bondeno --varieta occidentale

Crea una cartella **fuori da ogni repository** (di norma in
`~/registrazioni-ferrarese/`) con:

- `grezzi/`      l'audio come e' arrivato, piu' la voce del consenso
- `audio/`       un mp3 per frase, preparato con il comando di `audio/README.md`
                 del traduttore; senza ffmpeg resta il grezzo
- `audio.jsonl`  una riga per brano, con i campi di `dati/audio.jsonl` del
                 traduttore
- `LEGGIMI.txt`  che cosa ha scelto la persona, e che cosa manca

Tre cose che questo programma **non** decide:

- `pubblicabile` e' sempre `false`, anche se la persona ha detto di si':
  pubblicare e' una decisione di chi cura il progetto;
- `testo` e' sempre vuoto: la trascrizione la fanno due persone. Quello che ha
  scritto chi parla, se l'ha fatto, sta nella nota;
- `consenso` e' "dalla pagina" se la persona ha toccato il tasto, "verbale" se
  c'e' la voce che dice di si' (vocali, e pagine di prima). "scritto" si
  mette con `--consenso-scritto`, quando si ha in mano il foglio firmato.

Non usa la rete e non ha dipendenze.
"""
from __future__ import annotations

import argparse
import base64
import binascii
import datetime
import json
import math
import os
import re
import shutil
import subprocess
import sys
import zlib

QUI = os.path.dirname(os.path.abspath(__file__))
VARIETA = ("cittadino", "centrale", "occidentale", "orientale", "transpadano")
USI = {"gioco": "nel videogioco", "sito": "sul sito, insieme al testo",
       "interno": "solo uso interno, NON si pubblica"}
PROGRAMMA = {"misura": "si', per la misura",
             "trascrizione": "si', e la trascrizione si puo' pubblicare",
             "claude": "si', e la registrazione si puo' mandare a Claude",
             "no": "NO: nessun programma la puo' ascoltare"}
# Domanda a parte (Pietro, 25/12/2026). I file di prima non ce l'hanno: vale no.
IMITA = {"no": "NO: la voce non si imita",
         "si": "si', solo per dire parole e frasi in ferrarese nel gioco e nel "
               "traduttore, sempre con scritto «voce artificiale»"}
AVVISI = {"interrotta": "si e' fermata da sola, forse per una telefonata",
          "lunga": "fermata dopo un minuto", "muta": "quasi muta",
          "bassa": "voce bassa", "forte": "voce troppo forte, puo' gracchiare",
          "rumore": "rumore intorno"}
MUTO = -36.0        # decibel del punto piu' alto: sotto, non si sente quasi niente
# Dal tipo che dichiara il telefono all'estensione. L'ordine conta.
ESTENSIONI = (("webm", ".webm"), ("ogg", ".ogg"), ("opus", ".ogg"),
              ("mp4", ".m4a"), ("m4a", ".m4a"), ("aac", ".aac"),
              ("mpeg", ".mp3"), ("mp3", ".mp3"), ("wav", ".wav"),
              ("3gp", ".3gp"), ("amr", ".amr"), ("caf", ".caf"),
              ("flac", ".flac"))


class Errore(Exception):
    """Un problema da dire a chi usa il programma, senza traccia di Python."""


class Rovinato(Errore):
    """Un audio solo che non torna: gli altri possono essere buoni."""


def frasi_della_scheda() -> dict:
    """Id -> italiano, nell'ordine della scheda (che e' quello della pagina)."""
    with open(os.path.join(QUI, "SCHEDA-FRASI.md"), encoding="utf-8") as f:
        return dict(re.findall(r"^\| (F\d{4}|V\d{4,5}f?) \| (.+?) \|", f.read(), re.M))


def in_un_repository(cartella: str) -> bool:
    c = os.path.realpath(cartella)
    while True:
        if os.path.exists(os.path.join(c, ".git")):
            return True
        su = os.path.dirname(c)
        if su == c:
            return False
        c = su


def _testo(valore, massimo: int = 500) -> str:
    """Un testo arrivato da fuori: una riga sola, senza caratteri di controllo."""
    if not isinstance(valore, str):
        return ""
    return re.sub(r"[\x00-\x1f\x7f\s]+", " ", valore).strip()[:massimo]


def _voci(valore, ammesse) -> list:
    return [v for v in valore if v in ammesse] if isinstance(valore, list) else []


def estensione(tipo: str) -> str:
    for pezzo, est in ESTENSIONI:
        if pezzo in _testo(tipo).lower():
            return est
    return ".audio"


def _audio(grezzo, dove: str):
    """(byte, estensione, secondi, avvisi) oppure None se non c'e' audio."""
    if grezzo is None:
        return None
    try:
        dati = base64.b64decode(grezzo["base64"], validate=True)
        durata = float(grezzo.get("durata") or 0)
        # I file della prima versione della pagina non hanno la controprova.
        if grezzo.get("byte", len(dati)) != len(dati) \
                or grezzo.get("crc", zlib.crc32(dati)) != zlib.crc32(dati):
            raise ValueError("la controprova non torna")
    except (KeyError, TypeError, AttributeError, ValueError, binascii.Error):
        raise Rovinato("l'audio di %s e' rovinato: il file non e' arrivato "
                       "intero. Fallo rimandare, oppure apri gli altri con "
                       "--lascia-i-rovinati." % dove)
    return (dati, estensione(grezzo.get("tipo", "")),
            durata if math.isfinite(durata) and durata > 0 else 0.0,
            _voci(grezzo.get("avvisi"), AVVISI))


def leggi_file(percorso: str, lascia: bool = False) -> dict:
    """Il file della pagina, controllato. Il nome del file non conta."""
    try:
        with open(percorso, encoding="utf-8-sig") as f:
            testo = f.read()
        d = json.loads(testo[testo.index("{"):])
    except (OSError, UnicodeDecodeError) as e:
        raise Errore("non riesco a leggere il file: %s" % e)
    except ValueError:
        raise Errore("il file non e' intero, o non viene dalla pagina. "
                     "Fallo rimandare.")
    if not isinstance(d, dict) or d.get("formato") != "registrazioni-ferrarese":
        raise Errore("questo file non viene dalla pagina delle registrazioni.")
    if d.get("versione") != 1:
        raise Errore("il file e' della versione %r, questo programma conosce "
                     "la 1." % d.get("versione"))
    consenso, persona = d.get("consenso"), d.get("persona")
    if not isinstance(consenso, dict) or not isinstance(persona, dict) \
            or not isinstance(d.get("frasi"), list):
        raise Errore("nel file mancano dei pezzi.")
    if consenso.get("adulto") is not True or not _testo(consenso.get("accordo")):
        raise Errore("nel file non c'e' il consenso: non si apre.")
    rovinati = []

    def audio(grezzo, dove):
        try:
            return _audio(grezzo, dove)
        except Rovinato:
            if not lascia:
                raise
            rovinati.append(dove)
            return None
    scheda, frasi, visti = frasi_della_scheda(), [], set()
    for f in d["frasi"]:
        ident = f.get("id") if isinstance(f, dict) else None
        if not isinstance(ident, str) or ident not in scheda or ident in visti:
            raise Errore("frase sconosciuta o ripetuta: %r" % (ident,))
        visti.add(ident)
        frasi.append({"id": ident, "scritto": _testo(f.get("scritto")),
                      "saltata": f.get("saltata") is True,
                      "audio": audio(f.get("audio"), ident)})
    return {"creato": _testo(d.get("creato"), 40), "rovinati": rovinati,
            "quando": _testo(consenso["accordo"], 40),
            "usi": _voci(consenso.get("usi"), USI),
            "programma": _voci(consenso.get("programma"), PROGRAMMA),
            "imita": _voci(consenso.get("imita"), IMITA) or ["no"],
            "consenso_a_voce": audio(consenso.get("voce"), "consenso"),
            "col_tasto": consenso.get("come") == "tasto",
            "voce": _testo(persona.get("voce"), 80),
            "luogo": _testo(persona.get("luogo"), 80),
            "varieta": persona.get("varieta")
            if persona.get("varieta") in VARIETA else "",
            "frasi": frasi}


def leggi_insieme(percorsi: list, lascia: bool = False) -> dict:
    """Piu' file della stessa persona: vale il piu' recente, tutto intero.

    Non si mescolano: una frase che c'era prima e ora non c'e' piu' puo' essere
    stata tolta apposta da chi parla.
    """
    letti = sorted((leggi_file(p, lascia) for p in percorsi),
                   key=lambda r: r["creato"])
    ultimo = letti[-1]
    for r in letti[:-1]:
        if any(r[k] != ultimo[k] for k in ("quando", "voce", "luogo",
                                           "varieta", "usi", "programma", "imita")):
            raise Errore("i file non sono dello stesso giro: cambia la persona, "
                         "o le scelte del consenso. Aprili uno alla volta; se "
                         "la persona e' la stessa, valgono le scelte del piu' "
                         "recente.")
    ora = {f["id"]: f["audio"] for f in ultimo["frasi"] if f["audio"]}
    prima = [f for r in letti[:-1] for f in r["frasi"] if f["audio"]]
    ultimo["altri_file"] = len(letti) - 1
    ultimo["solo_prima"] = sorted({f["id"] for f in prima} - set(ora))
    ultimo["rifatte"] = sorted({f["id"] for f in prima if f["id"] in ora
                                and f["audio"][0] != ora[f["id"]][0]})
    return ultimo


def leggi_vocali(cartella: str, voce: str, luogo: str, varieta: str,
                 usi: list, programma: list, imita: str = "no") -> dict:
    """I messaggi vocali: il numero nel nome e' quello della frase."""
    scheda, frasi, consenso, presi = list(frasi_della_scheda()), [], None, {}
    try:
        nomi = sorted(os.listdir(cartella))
    except OSError as e:
        raise Errore("non riesco a leggere la cartella: %s" % e)
    for nome in nomi:
        if nome.startswith("."):
            continue
        base, est = os.path.splitext(nome)
        if not re.fullmatch(r"\d{1,2}", base) or int(base) > len(scheda):
            raise Errore("%s: il nome deve essere il numero della frase, da 1 "
                         "a %d, oppure 0 per il consenso." % (nome, len(scheda)))
        n = int(base)
        if n in presi:
            raise Errore("%s e %s hanno lo stesso numero." % (presi[n], nome))
        presi[n] = nome
        with open(os.path.join(cartella, nome), "rb") as f:
            audio = (f.read(), estensione(est), 0.0, [])
        if n == 0:
            consenso = audio
        else:
            frasi.append({"id": scheda[n - 1], "scritto": "", "saltata": False,
                          "audio": audio})
    if not frasi:
        raise Errore("nella cartella non c'e' nessuna frase.")
    frasi.sort(key=lambda f: scheda.index(f["id"]))
    return {"quando": datetime.date.today().isoformat(), "usi": usi,
            "programma": programma, "imita": [imita],
            "consenso_a_voce": consenso,
            "voce": _testo(voce, 80), "luogo": _testo(luogo, 80),
            "varieta": varieta, "frasi": frasi}


def _esegui(comando: list):
    try:
        return subprocess.run(comando, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              timeout=120)
    except (OSError, subprocess.TimeoutExpired):
        return None


def in_mp3(grezzo: str, mp3: str) -> bool:
    """Il comando di `audio/README.md` del traduttore, senza video e metadati."""
    e = _esegui(["ffmpeg", "-nostdin", "-v", "error", "-n",
                 "-protocol_whitelist", "file", "-i", grezzo, "-vn",
                 "-map_metadata", "-1", "-ac", "1", "-ar", "22050",
                 "-b:a", "48k", "-af", "highpass=f=80, loudnorm", mp3])
    if e is not None and e.returncode == 0 and os.path.exists(mp3) \
            and os.path.getsize(mp3) > 0:
        return True
    if os.path.exists(mp3):
        os.remove(mp3)
    return False


def secondi(percorso: str) -> float:
    e = _esegui(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                 "-show_entries", "format=duration", "-of", "csv=p=0", percorso])
    try:
        return round(float(e.stdout), 1)
    except (AttributeError, ValueError):
        return 0.0


def punto_piu_alto(percorso: str):
    """In decibel, sul grezzo: l'mp3 e' gia' stato alzato. None se non si sa."""
    e = _esegui(["ffmpeg", "-nostdin", "-hide_banner", "-protocol_whitelist",
                 "file", "-i", percorso, "-vn", "-af", "volumedetect",
                 "-f", "null", "-"])
    m = re.search(rb"max_volume: (-?[\d.]+|-inf) dB", e.stderr if e else b"")
    return float(m.group(1)) if m else None


def prepara(r: dict, uscita: str, primo: int, scritto: bool) -> list:
    """Scrive la cartella e restituisce le righe del manifesto."""
    scheda = frasi_della_scheda()
    os.makedirs(os.path.join(uscita, "grezzi"))
    os.makedirs(os.path.join(uscita, "audio"))
    consenso = "scritto" if scritto else \
        "verbale" if r["consenso_a_voce"] else \
        "dalla pagina" if r.get("col_tasto") else ""
    if r["consenso_a_voce"]:
        with open(os.path.join(uscita, "grezzi",
                               "consenso" + r["consenso_a_voce"][1]), "wb") as f:
            f.write(r["consenso_a_voce"][0])
    anno = r["quando"][:4]
    righe, rotti, dubbi = [], [], []
    for frase in r["frasi"]:
        if not frase["audio"]:
            continue
        dati, est, durata, avvisi = frase["audio"]
        ident = "A%04d" % (primo + len(righe))
        grezzo = os.path.join(uscita, "grezzi", ident + est)
        with open(grezzo, "wb") as f:
            f.write(dati)
        nome = ident + ".mp3"
        if not in_mp3(grezzo, os.path.join(uscita, "audio", nome)):
            nome = ident + est
            shutil.copyfile(grezzo, os.path.join(uscita, "audio", nome))
            rotti.append(ident)
        nota = "frase chiesta in italiano, non letta; registrata da sola"
        # Il manifesto non ha un posto per le scelte: stanno qui, cosi' la riga
        # non viaggia mai senza.
        nota += "; uso scelto: %s; programma: %s" % (
            ", ".join(r["usi"]) or "non detto",
            ", ".join(r["programma"]) or "non detto")
        nota += "; voce artificiale: %s" % r["imita"][0]
        if frase["id"].endswith("f"):
            nota += "; contiene la voce %s" % frase["id"][:-1]
        if frase["scritto"]:
            nota += "; chi parla la scrive: «%s»" % frase["scritto"]
        vera = secondi(os.path.join(uscita, "audio", nome))
        dubbio = [AVVISI[a] for a in avvisi]
        alto = punto_piu_alto(grezzo)
        if alto is not None and alto < MUTO and "muta" not in avvisi:
            dubbio.append(AVVISI["muta"])
        if vera and durata and vera < durata * 0.6 - 0.5:
            dubbio.append("dura %.1f secondi invece di %.1f" % (vera, durata))
        if dubbio:
            dubbi.append("%s (%s): %s" % (ident, frase["id"], ", ".join(dubbio)))
        righe.append({
            "id": ident,
            # Una frase con dentro la parola non e' la parola: cercandola, non
            # deve suonare la frase intera.
            "riferimento": "" if frase["id"].endswith("f") else frase["id"],
            "file": nome, "testo": "",
            "italiano": scheda[frase["id"]],
            # Il traduttore vuole che si sappia chi parla: basta una voce anonima.
            "voce": r["voce"] or ("una voce ferrarese" if consenso else ""),
            "luogo": "%s, %s" % (r["luogo"], anno) if r["luogo"] else anno,
            "varieta": r["varieta"], "contesto": "lista di parole",
            "licenza": "solo uso interno", "consenso": consenso,
            "pubblicabile": False, "lettibilita": "A1",
            "durata": vera or durata,
            "nota": nota})
    with open(os.path.join(uscita, "audio.jsonl"), "w", encoding="utf-8") as f:
        for riga in righe:
            f.write(json.dumps(riga, ensure_ascii=False) + "\n")
    with open(os.path.join(uscita, "LEGGIMI.txt"), "w", encoding="utf-8") as f:
        f.write(racconto(r, righe, rotti, consenso, dubbi))
    return righe


def racconto(r: dict, righe: list, rotti: list, consenso: str,
             dubbi: list = ()) -> str:
    scheda = frasi_della_scheda()
    t = ["CHE COSA HA SCELTO CHI PARLA", ""]
    t.append("Si fa chiamare: %s" % (r["voce"] or "(la pagina non lo chiede: --voce)"))
    t.append("Consenso dato il %s" % r["quando"][:10])
    for titolo, scelte, nomi in (("La registrazione", r["usi"], USI),
                                 ("Il programma", r["programma"], PROGRAMMA),
                                 ("La voce artificiale", r["imita"], IMITA)):
        t.append("%s: %s" % (titolo, "; ".join(nomi[s] for s in scelte)
                             or "NON DETTO: va chiesto prima di usarla"))
    t += ["", "CHE COSA C'E'", "", "Brani: %d" % len(righe)]
    solo = [f for f in r["frasi"] if not f["audio"] and f["scritto"]]
    if solo:
        t.append("Solo scritte, senza voce:")
        t += ["  %s  %s  ->  %s" % (f["id"], scheda[f["id"]], f["scritto"])
              for f in solo]
    saltate = [f["id"] for f in r["frasi"] if f["saltata"] and not f["audio"]]
    if saltate:
        t.append("Saltate, o non conosciute: " + ", ".join(saltate))
    if r.get("altri_file"):
        t.append("Aperti insieme %d file: vale il piu' recente."
                 % (r["altri_file"] + 1))
        if r["rifatte"]:
            t.append("Rifatte dopo il primo invio: " + ", ".join(r["rifatte"]))
    t += ["", "CHE COSA MANCA", ""]
    if r.get("solo_prima"):
        t.append("- Solo in un file piu' vecchio, forse tolte apposta: %s. "
                 "Chiedere prima di usarle." % ", ".join(r["solo_prima"]))
    if r.get("rovinati"):
        t.append("- Rovinati nel viaggio, lasciati fuori: %s. Far rimandare il "
                 "file." % ", ".join(r["rovinati"]))
    if dubbi:
        t.append("- Da riascoltare per primi:")
        t += ["    " + d for d in dubbi]
    if not consenso:
        t.append("- Il consenso a voce non c'e'. Finche' non c'e' anche il "
                 "foglio firmato, i brani non si usano.")
    elif consenso == "verbale":
        t.append("- Riascoltare grezzi/consenso: dev'esserci davvero la voce che "
                 "dice di si'.")
    if not r["varieta"]:
        t.append("- La varieta' non e' dichiarata: il traduttore ne vuole una "
                 "delle cinque. Riapri il file aggiungendo per esempio "
                 "--varieta centrale --luogo Villanova; se non la sai, "
                 "chiedila, non inventarla.")
    if rotti:
        t.append("- Non convertiti in mp3 (manca ffmpeg, o l'audio non si "
                 "apre), da riascoltare: " + ", ".join(rotti))
    t.append("- `testo`: lo trascrivono due persone, ognuna per conto suo "
             "(registrazioni/PROTOCOLLO.md).")
    t.append("- `lettibilita`: A1 e' un segnaposto, va deciso ascoltando.")
    t.append("- `licenza` e `pubblicabile`: ora dicono che non si pubblica. "
             "Si cambiano a mano, solo entro le scelte scritte qui sopra.")
    if "claude" not in r["programma"]:
        t.append("- ATTENZIONE: questi audio NON si mandano a Claude ne' ad altre "
                 "aziende: chi parla non l'ha scelto.")
    if r["imita"] != ["si"]:
        t.append("- ATTENZIONE: con questi audio NON si fa nessuna voce "
                 "artificiale: chi parla non l'ha scelto.")
    elif "interno" in r["usi"]:
        t.append("- La voce artificiale resta interna: chi parla ha scelto solo "
                 "l'uso interno.")
    if "misura" not in r["programma"]:
        t.append("- ATTENZIONE: questi brani NON vanno in misura_ascolto.py.")
    return "\n".join(t) + "\n"


def main(argomenti: list = None) -> int:
    p = argparse.ArgumentParser(
        description="Apre il file che torna dalla pagina delle registrazioni.")
    p.add_argument("file", nargs="*",
                   help="il file .txt arrivato su WhatsApp, o tutti quelli "
                        "della stessa persona")
    p.add_argument("--lascia-i-rovinati", action="store_true",
                   help="apre lo stesso, senza gli audio arrivati rotti")
    p.add_argument("--in", dest="uscita", metavar="CARTELLA",
                   help="dove scrivere (una cartella nuova, fuori dai repository)")
    p.add_argument("--primo", type=int, default=1, metavar="N",
                   help="numero del primo brano: 1 vuol dire A0001")
    p.add_argument("--consenso-scritto", action="store_true",
                   help="ho in mano il foglio firmato")
    p.add_argument("--vocali", metavar="CARTELLA",
                   help="cartella di messaggi vocali: 0.opus, 1.opus, ...")
    p.add_argument("--voce", default="", help="come citare chi parla")
    p.add_argument("--luogo", default="", help="il paese di chi parla")
    p.add_argument("--varieta", default="", choices=VARIETA + ("",),
                   help="di dove e' il suo ferrarese")
    p.add_argument("--usi", nargs="+", default=[], choices=list(USI),
                   help="con --vocali: le scelte dette a voce")
    p.add_argument("--programma", nargs="+", default=[], choices=list(PROGRAMMA),
                   help="con --vocali: le scelte dette a voce")
    p.add_argument("--imita", default="no", choices=list(IMITA),
                   help="con --vocali: un programma puo' imparare la voce?")
    a = p.parse_args(argomenti)
    if bool(a.file) == bool(a.vocali):
        p.error("serve il file .txt, oppure --vocali CARTELLA")
    if not 1 <= a.primo <= 9900:
        p.error("--primo va da 1 a 9900")
    try:
        r = leggi_insieme(a.file, a.lascia_i_rovinati) if a.file else leggi_vocali(
            a.vocali, a.voce, a.luogo, a.varieta, a.usi, a.programma,
            a.imita)
        if a.file:      # la pagina non li chiede: li sa chi riapre il file
            for campo in ("voce", "luogo", "varieta"):
                r[campo] = _testo(getattr(a, campo), 80) or r[campo]
        uscita = os.path.abspath(a.uscita or os.path.join(
            os.path.expanduser("~"), "registrazioni-ferrarese",
            datetime.datetime.now().strftime("%Y-%m-%d-%H%M%S")))
        if in_un_repository(uscita):
            raise Errore("%s e' dentro un repository: le voci non ci entrano "
                         "mai. Scegli un'altra cartella." % uscita)
        if os.path.exists(uscita):
            raise Errore("%s esiste gia': non ci scrivo sopra." % uscita)
        righe = prepara(r, uscita, a.primo, a.consenso_scritto)
    except (Errore, OSError) as e:
        print("ERRORE: %s" % e, file=sys.stderr)
        return 1
    with open(os.path.join(uscita, "LEGGIMI.txt"), encoding="utf-8") as f:
        print(f.read())
    print("%d brani in %s" % (len(righe), uscita))
    return 0


if __name__ == "__main__":
    sys.exit(main())
