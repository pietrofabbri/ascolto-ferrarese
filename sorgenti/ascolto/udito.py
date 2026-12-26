# -*- coding: utf-8 -*-
"""Che cosa ha sentito il modello acustico, letto con i suoni del progetto.

E' la parte senza modelli del passo (1) del README. Il modello acustico sta
fuori, in `strumenti/fonetica/`, e per ogni istante di audio dice quanto e'
probabile ciascun suono. Qui si fanno due cose con quella tabella:

- **la trascrizione libera** (`libera`): il suono piu' probabile, istante per
  istante. Nessun lessico e nessuna grafia: e' quello che si e' sentito;
- **il confronto fra letture** (`confronta`): date due o piu' pronunce
  possibili della **stessa** parola (`casa` con /s/ o con /z/), quanto e'
  compatibile l'audio con ciascuna. E' una domanda piu' facile della prima, ed
  e' quella che serve dove la grafia non dice il suono.

Il modello non conosce il ferrarese. Quello che esce da qui e' un'ipotesi da
far controllare a un parlante, con `attendibilita: "I"` come tutto il resto.

Nessuna dipendenza, nessuna rete.
"""
from __future__ import annotations

import math
import unicodedata

NIENTE = float("-inf")

# I simboli che i modelli usano e che qui valgono come uno dei suoni del
# progetto. Sono varianti di uno stesso suono, non suoni diversi: la `r` che
# il modello sente vibrante, battuta o uvulare per il progetto e' una /r/.
UGUALI = {
    "ɡ": "g", "ɑ": "a", "ɐ": "a", "ɪ": "i", "ʊ": "u", "ɾ": "r", "ʀ": "r",
    "ʁ": "r", "ɹ": "r", "ʋ": "v", "ŋ": "n", "ɱ": "n", "ɫ": "l", "ʧ": "tʃ",
    "ʤ": "dʒ", "ʦ": "ts", "ʣ": "dz", "S": "ʃ", "N": "n",
}
DOPPI = ("tʃ", "dʒ", "ts", "dz")

# I suoni che le regole di lettura del fratello sanno scrivere, piu' le due
# vocali aperte. Un suono fuori di qui **non si corregge**: si segnala, perche'
# o il modello ha sbagliato o la grafia nasconde un suono che non dichiara.
NOTI = frozenset("a e ɛ i o ɔ u b d f k g l m n p r t v j w ɲ s z".split()
                 + list(DOPPI))

# Dove la grafia non dice il suono: le letture da mettere a confronto. E' il
# dubbio della regola 6 di `dati/fonetica.jsonl` del fratello. Le vocali aperte
# e chiuse (/e/ e /ɛ/, /o/ e /ɔ/) **non ci sono**: su parole trascritte da
# fonetisti il modello ne indovina due su tre, troppo poco per proporre
# qualcosa (`strumenti/fonetica/MISURE.md`). Manca anche /dz/: il modello la
# scambia quasi sempre per /z/, quindi una /z/ sentita puo' essere una /dz/.
DUBBIE = {"s": ("s", "z"), "z": ("z", "s", "ts", "θ", "ð")}


def spezza(ipa: str) -> list:
    """L'IPA come lista di suoni, senza accento, lunghezza e segni minuti."""
    pulita = "".join(UGUALI.get(c, c)
                     for c in unicodedata.normalize("NFD", ipa or "")
                     if unicodedata.category(c)[0] in "L"
                     and unicodedata.category(c) != "Lm")
    fuori, i = [], 0
    while i < len(pulita):
        suono = pulita[i:i + 2] if pulita[i:i + 2] in DOPPI else pulita[i]
        i += len(suono)
        fuori.append(suono)
    return fuori


def classi(simboli: list) -> dict:
    """Da ogni segno elementare alle colonne del modello che lo dicono.

    `simboli` e' l'elenco dei segni del modello, nell'ordine delle colonne.
    `a`, `aː` e `ɐ` finiscono insieme: la probabilita' di /a/ e' la loro somma.

    Una vocale nasale vale sia come vocale sia come vocale piu' `n`: in fondo
    alla parola (`pan`) la `n` spesso si sente solo cosi', e un modello che
    scrive /ã/ non ha perso un suono.
    """
    fuori = {}
    for colonna, simbolo in enumerate(simboli):
        if simbolo.startswith("<") or simbolo.startswith("["):
            continue
        suoni = spezza(simbolo)
        if suoni:
            fuori.setdefault("".join(suoni), []).append(colonna)
            if nasale(simbolo):
                fuori.setdefault("".join(suoni) + "n", []).append(colonna)
    return fuori


def nasale(simbolo: str) -> bool:
    return "\u0303" in unicodedata.normalize("NFD", simbolo)


def ridotta(segni: list) -> list:
    """I segni sentiti, ridotti ai suoni del progetto, per cercare la parola.

    Una vocale nasale diventa vocale piu' `n`, se la `n` non c'e' gia'.
    """
    fuori = []
    for k, segno in enumerate(segni):
        suoni = spezza(segno)
        if nasale(segno):
            dopo = spezza("".join(segni[k + 1:k + 2]))
            if dopo[:1] not in (["n"], ["m"], ["ɲ"]):
                suoni.append("n")
        fuori += [s for s in suoni if not (fuori and fuori[-1] == s)]
    return fuori


def semivocali(suoni: list) -> list:
    """/i/ e /u/ davanti a un'altra vocale, scritte tutte /j/ e /w/."""
    fuori = list(suoni)
    for k in range(len(fuori) - 1):
        if fuori[k] in "iu" and fuori[k + 1] in "aeɛioɔu" and \
                fuori[k] != fuori[k + 1]:
            fuori[k] = {"i": "j", "u": "w"}[fuori[k]]
    return fuori


def _somma(valori) -> float:
    valori = [v for v in valori if v > NIENTE]
    if not valori:
        return NIENTE
    alto = max(valori)
    return alto + math.log(sum(math.exp(v - alto) for v in valori))


def libera(tabella: list, simboli: list, vuoto: int = 0) -> list:
    """(segno, sicurezza) per ogni suono sentito, nell'ordine.

    `tabella` ha una riga per istante e un logaritmo di probabilita' per ogni
    segno. La sicurezza e' la probabilita' piu' alta raggiunta dal segno: non e'
    la probabilita' di aver ragione, serve a dire dove guardare per primo.
    """
    fuori, prima = [], vuoto
    for riga in tabella:
        colonna = max(range(len(riga)), key=riga.__getitem__)
        p = math.exp(riga[colonna])
        if colonna == prima and colonna != vuoto:
            fuori[-1][1] = max(fuori[-1][1], p)
        elif colonna != vuoto and not simboli[colonna].startswith(("<", "[")):
            fuori.append([simboli[colonna].replace("▁", ""), p])
        prima = colonna
    return [(s, round(p, 3)) for s, p in fuori if s]


def _chiave(suoni: list) -> str:
    """Il nome di uno o due suoni: /i/ e /j/ valgono uguale, e cosi' /u/ e /w/.

    `biànch` si legge /biank/ e si sente /bjank/: e' la stessa pronuncia.
    """
    return "".join(suoni).replace("j", "i").replace("w", "u")


def compatibilita(tabella: list, gruppi: dict, suoni: list,
                  vuoto: int = 0) -> float:
    """Quanto l'audio e' compatibile con questa pronuncia (logaritmo).

    E' la somma su tutti i modi di distribuire i suoni nel tempo, cioe' la
    regola con cui questi modelli vengono addestrati (CTC). Un segno del
    modello puo' coprire due suoni di fila (`aɪ`), e allora valgono entrambe
    le strade; lo stesso per le affricate, che un modello scrive /tʃ/ con un
    segno o con due. `gruppi` viene da `classi`.
    """
    suoni = [c for s in suoni for c in s]
    n = len(suoni)
    if not n or not tabella:
        return NIENTE
    due = {}
    for nome, colonne in gruppi.items():
        due.setdefault(_chiave(spezza(nome)), []).extend(colonne)
    # Gli stati: ("-", k) e' il silenzio dopo k suoni; (i, l) e' il segno che
    # copre i suoni da i a i+l.
    segni = {(i, l): due[_chiave(suoni[i:i + l])]
             for i in range(n) for l in (1, 2)
             if i + l <= n and _chiave(suoni[i:i + l]) in due}
    arrivi = {("-", k): [("-", k)] + [s for s in segni if s[0] + s[1] == k]
              for k in range(n + 1)}
    for s in segni:
        arrivi[s] = [s, ("-", s[0])] + [
            p for p in segni if p[0] + p[1] == s[0] and segni[p] != segni[s]]
    ora = {}
    for t, riga in enumerate(tabella):
        dopo = {}
        for stato, da in arrivi.items():
            if t:
                prima = _somma(ora.get(p, NIENTE) for p in da)
            else:
                prima = 0.0 if stato[0] in ("-", 0) and (
                    stato[0] == 0 or stato[1] == 0) else NIENTE
            if prima == NIENTE:
                continue
            colonne = [vuoto] if stato[0] == "-" else segni[stato]
            dopo[stato] = prima + _somma(riga[c] for c in colonne)
        ora = dopo
    return _somma([ora.get(("-", n), NIENTE)]
                  + [ora.get(s, NIENTE) for s in segni if s[0] + s[1] == n])


def letture(suoni: list, massimo: int = 64) -> list:
    """Le pronunce che la stessa grafia permette, la scritta per prima."""
    fuori = [[]]
    for suono in suoni:
        scelte = DUBBIE.get(suono, (suono,))
        if len(fuori) * len(scelte) > massimo:
            scelte = (suono,)
        fuori = [f + [s] for f in fuori for s in scelte]
    return fuori


def confronta(tabella: list, gruppi: dict, pronunce: list,
              vuoto: int = 0) -> list:
    """(probabilita', suoni) delle pronunce date, dalla piu' compatibile.

    Le probabilita' sommano a uno **fra le pronunce date**: se nessuna e'
    quella giusta, la meno sbagliata sembra sicura lo stesso. Per questo chi
    chiama guarda sempre anche la trascrizione libera.
    """
    voti = [(compatibilita(tabella, gruppi, p, vuoto), p) for p in pronunce]
    totale = _somma(v for v, _ in voti)
    if totale == NIENTE:
        return []
    return sorted(((round(math.exp(v - totale), 4), p) for v, p in voti),
                  key=lambda x: -x[0])


def dubbi(suoni: list) -> list:
    """I suoni sentiti che le regole del progetto non sanno scrivere."""
    fuori = ["/%s/: suono che le regole di lettura non prevedono" % s
             for s in dict.fromkeys(suoni) if s not in NOTI]
    if "z" in suoni:
        fuori.append("/z/: puo' essere una /dz/, il modello non le distingue")
    return fuori


def riconosci(tabella: list, gruppi: dict, uditi: list, lessico: dict,
              vuoto: int = 0, quante: int = 40) -> list:
    """(scarto, suoni) delle parole del lessico, dalla piu' compatibile.

    `lessico` va da una sequenza di suoni (una tupla) alle sue scritture.
    Prima si tengono le `quante` parole piu' vicine ai suoni `uditi`, poi per
    ognuna si torna all'audio. Lo **scarto** e' quanto la parola spiega l'audio
    peggio dei suoni uditi liberamente, diviso per i suoni: vicino a zero la
    parola va bene quanto l'ascolto libero, piu' e' alto piu' e' tirata.
    """
    from .vincolo import distanza
    base = compatibilita(tabella, gruppi, uditi, vuoto)
    if not uditi or base == NIENTE:
        return []
    vicine = sorted(lessico, key=lambda s: (
        distanza(tuple(uditi), s) / max(len(uditi), len(s)), s))[:quante]
    fuori = []
    for suoni in vicine:
        voto = compatibilita(tabella, gruppi, list(suoni), vuoto)
        if voto > NIENTE:
            fuori.append((round((base - voto) / max(len(uditi), len(suoni)), 3),
                          suoni))
    return sorted(fuori)
