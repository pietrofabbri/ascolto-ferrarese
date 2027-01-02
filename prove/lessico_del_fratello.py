# -*- coding: utf-8 -*-
"""Il lessico del vincolo, letto dai dati del repository fratello.

Tre scelte, tutte dichiarate:

- solo la varieta' chiesta (di norma `cittadino`, come il traduttore);
- le voci di Bigoni passano da `grafia.da_bigoni`, perche' il glossario le
  tiene nella grafia della fonte;
- entrano le parole singole con le loro varianti, le forme coniugate di
  `dati/verbi.jsonl` e le parole della grammatica (articoli, pronomi,
  preposizioni) di `dati/grammatica.json`, che nel glossario non ci sono. Le
  locuzioni no: il vincolo sceglie una parola.

- entrano anche le parole che stanno **dentro** le locuzioni (`locuzioni`, in
  `_dalle_locuzioni`), se almeno due locuzioni diverse le scrivono: una fonte
  le scrive, ma non come voce. Chi misura su frasi vere passa quelle frasi in
  `tranne`, e le locuzioni che ne ripetono un pezzo non contano.

A queste, che una fonte **scrive**, se ne possono aggiungere tre famiglie che
una regola **ricava**, e che restano segnate come derivate (`DERIVATE`):

- `femminili`: maschile piu' `a` (`brut`, `bruta`), solo quando il femminile
  italiano e' fra le 10000 forme piu' frequenti di `dati/frequenze.tsv`.
  Nessuna fonte letta qui **dichiara** questa regola: l'ha suggerita il
  glossario stesso, e la confronta `prova_femminili` in `misura_vincolo.py`.
  E' l'unica famiglia accesa di norma (`DI_NORMA`), perche' e' l'unica che
  alla misura rende piu' di quanto costa;
- `plurali`: con `grammatica.plurale_ferrarese` del fratello, cioe' con le
  regole di S015 e S011;
- `verbi`: la prima coniugazione, con le desinenze di `cantàr`, che la fonte
  da' come modello. Il traduttore rifiuta di coniugare da solo, e fa bene:
  scriverebbe forme che nessuno ha scritto. Qui servono solo a **riconoscere**,
  mai a scrivere, e non tornano nei dati di nessuno.
"""
from __future__ import annotations

import collections
import io
import json
import os
import re
import sys
import unicodedata

import controlla_accoppiamento as patto
from ascolto.vincolo import suoni


def moduli(fratello: str) -> tuple:
    """I moduli `legge` e `grafia` del fratello."""
    percorso = os.path.join(fratello, "sorgenti")
    if percorso not in sys.path:
        sys.path.insert(0, percorso)
    from traduttore import grafia, legge
    return legge, grafia


def parole(testo: str) -> list:
    """Le parole di una frase. L'apostrofo resta dentro: `n'agh` e' una."""
    testo = (testo or "").lower().replace("’", "'")
    return [p for p in re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*'?", testo) if p]


def _italiano(voce: dict) -> str:
    return (voce.get("principale_italiano") or voce.get("italiano")
            or "").strip().lower()


def _della_grammatica(fratello: str) -> list:
    """Articoli, parole grammaticali e pronomi atoni, come li scrive il file."""
    with io.open(os.path.join(fratello, "dati/grammatica.json"),
                 encoding="utf-8") as f:
        dati = json.load(f)
    forme = [a.get(k, "") for a in dati["articoli"]
             for k in ("consonante", "vocale")]
    forme += [p.get("ferrarese", "") for p in dati["parole"]]
    forme += [p.get("a_cons", "")
              for p in dati["pronomi_atoni"]["forme"].values()]
    return forme


DERIVATE = ("femminili", "plurali", "verbi")
DI_NORMA = ("femminili",)
MINIME_LOCUZIONI = 2    # con una sola entrano soprattutto errori di scansione
VOCALI_FINALI = "aàeéèiìíoòóuùú"


def suona(legge, forma: str) -> str:
    """L'IPA di una forma, `qu` compresa.

    `legge` non legge la `q`, perche' la sua fonte non ne parla; la
    conversione da Bigoni del fratello (`grafia.ipa_da_bigoni`) si', e `qu` vi
    vale /kw/. Qui si usa la stessa regola.
    """
    if forma.endswith("c"):
        # In fondo alla parola la `c` e' dolce: `vèc` (vecchio) e' /vɛtʃ/. Lo
        # dice un parlante (`giudizi_femminili.jsonl`) e lo scrive cosi' anche
        # la conversione da Bigoni, che per la dura usa `ch` (`biànch`).
        # `legge`, nel fratello, la legge ancora dura.
        inizio = suona(legge, forma.rstrip("c") + "a").rstrip("/")
        return inizio[:-1] + "tʃ/" if len(inizio) > 2 else "//"
    if "qu" not in forma:
        return legge.leggi(forma)["ipa"]
    # Davanti a `qu` la `c` e' dura, e si fonde con la /k/ che segue.
    *prima, ultima = forma.split("qu")
    scritti = [p.rstrip("c") for p in prima] + [ultima]
    pezzi = [legge.leggi(p)["ipa"].strip("/") if p else "" for p in scritti]
    if any(p and not ipa for p, ipa in zip(scritti, pezzi)):
        return "//"
    return "/%s/" % "kw".join(pezzi)


def senza_accenti(testo: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", testo)
                   if not unicodedata.combining(c))


def desinenze(fratello: str, modello: str = "cantàr") -> list:
    """(desinenza, accento sulla radice?) del verbo modello in -àr."""
    radice = senza_accenti(modello)[:-2]
    fuori = set()
    for voce in patto._righe(os.path.join(fratello, "dati/verbi.jsonl")):
        forma = voce.get("forma", "")
        if voce["lemma"] == modello and \
                senza_accenti(forma).startswith(radice):
            fine = forma[len(radice):]
            fuori.add((fine, fine == senza_accenti(fine)))
    return sorted(fuori)


def coniugate(infinito: str, fini: list) -> set:
    """Le forme di un verbo in -àr, con le desinenze del modello.

    Quando l'accento cade sulla radice la vocale puo' cambiare (`purtàr`,
    `pòrta`), e nessuna fonte letta qui dice come. Il modello ha una `a`:
    quelle forme si ricavano solo per le radici che hanno una `a` anche loro.
    """
    radice = senza_accenti(infinito)[:-2]
    vocali = [c for c in radice if c in "aeiou"]
    return {radice + fine for fine, sulla_radice in fini
            if vocali and (not sulla_radice or vocali[-1] == "a")}


def testi_veri(fratello: str) -> list:
    """Le frasi vere, scritte: servono a misurare, quindi non insegnano."""
    return [v.get("ferrarese", "")
            for nome in ("dati/coppie.jsonl", "dati/proverbi.jsonl")
            for v in patto._righe(os.path.join(fratello, nome))]


def frequenze(fratello: str) -> dict:
    """Quante volte compare ogni forma italiana nel corpus del fratello."""
    fuori = {}
    with io.open(os.path.join(fratello, "dati/frequenze.tsv"),
                 encoding="utf-8") as f:
        for riga in f:
            if riga.strip() and not riga.startswith("#"):
                forma, quante = riga.rstrip("\n").split("\t")
                fuori[forma] = int(quante)
    return fuori


def giudizi() -> list:
    """Che cosa ha detto un parlante dei femminili ricavati."""
    return patto._righe(os.path.join(os.path.dirname(os.path.abspath(
        __file__)), "giudizi_femminili.jsonl"))


def femminile(forma: str) -> str:
    """Il maschile piu' `a`, o niente se finisce gia' in vocale.

    Le uscite in `-ar` senza accento sono escluse: la vocale li' cade
    (`màgar`, `màgra`) e la regola sbaglierebbe.
    """
    if forma[-1:] in VOCALI_FINALI or forma.endswith("ar"):
        return ""
    if forma.endswith(("gh", "ch")):
        forma = forma[:-1]      # `lungh`, `lunga`: davanti ad `a` l'h non serve
    elif forma.endswith("c"):
        forma += "i"            # `vèc`, `vècia`: la c resta dolce
    return forma + "a"


def pezzi_di_locuzioni(fratello: str, varieta: str = "cittadino") -> list:
    """Le locuzioni del glossario, una lista di parole per pezzo.

    Virgole e parentesi separano varianti, non parole di fila.
    """
    _, grafia = moduli(fratello)
    fuori = set()
    for voce in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        if voce.get("varieta") != varieta:
            continue
        testo = voce.get("ferrarese", "")
        if grafia.e_di_bigoni(voce.get("fonte", "")):
            testo = grafia.da_bigoni(testo)
        for pezzo in re.split(r"[,;:.()/=]|\s-|-\s", testo):
            dentro = tuple(parole(pezzo))
            if len(dentro) > 1:
                fuori.add(dentro)
    return sorted(fuori)


def _italiane(fratello: str) -> set:
    """Parole italiane, dalle frequenze e dalle traduzioni del glossario.

    L'OCR del Ferri lascia pezzi di definizione attaccati alla voce: senza
    questo filtro entrerebbero `uomo` e `specie`, e qualcuna passa lo
    stesso (`fanciullo`). Si perdono anche parole ferraresi scritte come in
    italiano: e' il lato prudente.
    """
    fuori = set(frequenze(fratello))
    for voce in patto._righe(os.path.join(fratello, "dati/italiano.jsonl")):
        fuori.add(voce.get("forma", "").lower())
    for voce in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        fuori.update(parole(voce.get("italiano", "")))
    return fuori


def _dalle_locuzioni(fratello: str, varieta: str, tranne=()) -> set:
    """Le parole che almeno `MINIME_LOCUZIONI` locuzioni diverse scrivono."""
    vietate = {tuple(parole(f)[i:i + 3]) for f in tranne
               for i in range(max(1, len(parole(f)) - 2))}
    frasi = [" %s " % " ".join(parole(f)) for f in tranne]
    quante = collections.Counter()
    for pezzo in pezzi_di_locuzioni(fratello, varieta):
        terne = {pezzo[i:i + 3] for i in range(max(1, len(pezzo) - 2))}
        if terne & vietate or any(" %s " % " ".join(pezzo) in f
                                  for f in frasi):
            continue
        quante.update(set(pezzo))
    italiane = _italiane(fratello)
    return {p for p, n in quante.items()
            if n >= MINIME_LOCUZIONI and len(p) > 1 and p not in italiane
            and re.search("[%s]" % VOCALI_FINALI, p)}


def _ricavate(fratello: str, attestate: set, infiniti: set, nomi: dict,
              quali) -> set:
    fuori = set()
    if "femminili" in quali:
        comuni = frequenze(fratello)
        fuori |= {femminile(n) for n, italiani in nomi.items()
                  if any(i.endswith("o") and i[:-1] + "a" in comuni
                         for i in italiani)} - {""}
    if "plurali" in quali:
        from traduttore import grammatica
        fuori |= {grammatica.plurale_ferrarese(n)[0] for n in nomi}
    if "verbi" in quali:
        fini = desinenze(fratello)
        for infinito in infiniti:
            fuori |= coniugate(infinito, fini)
    return fuori - attestate


def voci(fratello: str, varieta: str = "cittadino", derivate=DI_NORMA,
         locuzioni: bool = True, tranne=()) -> list:
    """Le terne (forma, IPA, origine) del lessico, senza doppioni.

    `origine` e' `attestata` o `derivata`. `derivate` dice quali famiglie
    aggiungere, fra `DERIVATE`; `locuzioni` e `tranne` sono spiegati in testa.
    """
    legge, grafia = moduli(fratello)
    grezze = []
    infiniti, nomi = set(), collections.defaultdict(set)
    for voce in patto._righe(os.path.join(fratello, "dati/glossario.jsonl")):
        if voce.get("varieta") != varieta:
            continue
        for forma in [voce.get("ferrarese", "")] + voce.get("varianti", []):
            if grafia.e_di_bigoni(voce.get("fonte", "")):
                forma = grafia.da_bigoni(forma)
            elif grafia.e_del_treb(voce.get("fonte", "")) and \
                    forma.endswith("c"):
                forma += "h"    # `póc`, `séc`: li' la c semplice e' dura
            grezze.append(forma)
            pulita = forma.strip().lower()
            if parole(pulita) == [pulita]:
                # L'infinito si riconosce dall'italiano, non solo da -àr:
                # `altàr` non e' un verbo.
                if senza_accenti(pulita).endswith("ar") and \
                        _italiano(voce).endswith("are"):
                    infiniti.add(pulita)
                elif not _italiano(voce).endswith(("are", "ere", "ire", "rsi",
                                                   "mente")):
                    nomi[pulita].add(_italiano(voce))
    if varieta == "cittadino":
        # Verbi e grammatica il fratello li da' per il ferrarese di citta'.
        for voce in patto._righe(os.path.join(fratello, "dati/verbi.jsonl")):
            # Il lemma e' in grafia di Bigoni (`kaŋtàr`) o gia' in quella del
            # progetto, che la conversione lascia com'e'.
            grezze += [voce.get("forma", ""), grafia.da_bigoni(voce["lemma"])]
        grezze += _della_grammatica(fratello)
        for giudizio in giudizi():
            grezze += giudizio["dice"]
            if giudizio["esito"] == "si":
                grezze.append(giudizio["femminile"])
    if locuzioni:
        grezze += sorted(_dalle_locuzioni(fratello, varieta, tranne))
    forme = set()
    for forma in grezze:
        forma = (forma or "").strip().lower().replace("’", "'")
        # Le forme elise (`l'`, `d'`) da sole non sono una parola udibile.
        if parole(forma) == [forma] and not forma.endswith("'"):
            forme.add(forma)
    lette = [(f, suona(legge, f), "attestata") for f in sorted(forme)]
    lette += [(f, suona(legge, f), "derivata") for f in sorted(
        _ricavate(fratello, forme, infiniti, nomi, derivate)
        - {g["femminile"] for g in giudizi() if g["esito"] == "no"})]
    # `legge` non sa leggere qualche forma (per esempio `hrùl`) e risponde con
    # una trascrizione vuota: senza suono il vincolo non puo' cercarla.
    return [v for v in lette if suoni(v[1])]
