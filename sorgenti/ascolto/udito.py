# -*- coding: utf-8 -*-
"""Che cosa ha sentito il modello acustico, letto con i suoni del progetto.

E' la parte senza modelli del passo (1) del README. Il modello acustico sta
fuori, in `strumenti/fonetica/`, e per ogni istante di audio dice quanto e'
probabile ciascun suono. Qui si fanno due cose con quella tabella:

- **la trascrizione libera** (`libera`): il suono piu' probabile, istante per
  istante. Nessun lessico e nessuna grafia: e' quello che si e' sentito;
- **il confronto fra letture** (`Ascolto.confronta`): date due o piu' pronunce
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
# e chiuse (/e/ e /ɛ/, /o/ e /ɔ/) **non ci sono**: i modelli scrivono quasi
# sempre la chiusa, qualunque sia stata detta (`strumenti/fonetica/MISURE.md`).
# Per quelle c'e' `Ascolto.apre`, che sposta la soglia ma da' solo un indizio.
# Manca anche /dz/, scambiata quasi sempre per /z/: una /z/ sentita puo' essere
# una /dz/.
# Un modello che non ha mai visto un suono non puo' votargli contro: al suo posto
# giudica il piu' vicino fra quelli che conosce. L'italiano non ha /θ/ e /ð/.
VICINO = {"θ": "s", "ð": "z"}

# Di quanto la vocale chiusa deve battere l'aperta per crederci, guardando il
# solo primo modello. Senza, /ɛ/ e /ɔ/ non uscirebbero quasi mai. Scelte su otto
# voci della provincia di Ferrara, controllate su altre otto.
APERTE = {"e": ("ɛ", 1.5), "o": ("ɔ", 2.0)}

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


def _e_un_suono(simbolo: str) -> bool:
    return not simbolo.startswith(("<", "[")) and bool(spezza(simbolo))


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
        if not _e_un_suono(simbolo):
            continue
        suoni = "".join(spezza(simbolo))
        fuori.setdefault(suoni, []).append(colonna)
        if nasale(simbolo):
            fuori.setdefault(suoni + "n", []).append(colonna)
    return fuori


def stesse_vocali(suoni) -> list:
    """/ɛ/ come /e/ e /ɔ/ come /o/: la grafia non le distingue."""
    return [s.replace("ɛ", "e").replace("ɔ", "o") for s in suoni]


def larghe(gruppi: dict) -> dict:
    """Le classi di `classi`, con le vocali aperte e chiuse insieme."""
    fuori = {}
    for nome, colonne in gruppi.items():
        nome = "".join(stesse_vocali(nome))
        fuori[nome] = fuori.get(nome, []) + [
            c for c in colonne if c not in fuori.get(nome, [])]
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
    if len(valori) < 2:
        return valori[0] if valori else NIENTE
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
        if colonna != vuoto and _e_un_suono(simboli[colonna]):
            if colonna == prima:
                fuori[-1][1] = max(fuori[-1][1], p)
            else:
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


def scegli_letture(voto, letti: list) -> list:
    """Per ogni suono dubbio della parola letta, quale va meglio con l'audio.

    `voto` e' la funzione che dice la compatibilita' di una sequenza. I dubbi si
    guardano **uno per uno**, tenendo fermi gli altri suoni: cosi' una frase con
    dieci `s` costa dieci confronti e non mille, e ogni `s` ha la sua risposta.
    Si passa due volte, perche' la scelta di un suono puo' spostare il vicino.

    Restituisce (posizione, suono scritto, [(probabilita', suono), ...]).
    """
    ora, fuori = list(letti), []
    for _ in range(2):
        fuori = []
        for k, scritto in enumerate(letti):
            if scritto not in DUBBIE:
                continue
            voti = [voto(ora[:k] + [s] + ora[k + 1:])
                    for s in DUBBIE[scritto]]
            totale = _somma(voti)
            if totale == NIENTE:
                continue
            scala = sorted(((round(math.exp(v - totale), 4), s)
                            for v, s in zip(voti, DUBBIE[scritto])),
                           key=lambda x: -x[0])
            ora[k] = scala[0][1]
            fuori.append((k, scritto, scala))
    return fuori


def senza_doppie(suoni: list) -> list:
    return [s for k, s in enumerate(suoni) if not k or suoni[k - 1] != s]


def differenze(a: list, b: list) -> list:
    """Le mosse che portano da `a` a `b`: (posizione in a, suono, suono).

    Un suono vuoto vuol dire tolto o aggiunto.
    """
    n, m = len(a), len(b)
    c = [[i + j if not i or not j else 0 for j in range(m + 1)]
         for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            c[i][j] = min(c[i - 1][j] + 1, c[i][j - 1] + 1,
                          c[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    i, j, fuori = n, m, []
    while i or j:
        if i and j and c[i][j] == c[i - 1][j - 1] + (a[i - 1] != b[j - 1]):
            if a[i - 1] != b[j - 1]:
                fuori.append((i - 1, a[i - 1], b[j - 1]))
            i, j = i - 1, j - 1
        elif i and c[i][j] == c[i - 1][j] + 1:
            fuori.append((i - 1, a[i - 1], ""))
            i -= 1
        else:
            fuori.append((i, "", b[j - 1]))
            j -= 1
    return fuori[::-1]


def pause(tabella: list, vuoto: int = 0, minima: int = 10) -> list:
    """Gli istanti a meta' di ogni pausa di almeno `minima` istanti."""
    fuori, inizio = [], None
    for t, riga in enumerate(tabella):
        if max(range(len(riga)), key=riga.__getitem__) == vuoto:
            inizio = t if inizio is None else inizio
        else:
            if inizio and t - inizio >= minima:     # non prima del primo suono
                fuori.append((inizio + t) // 2)
            inizio = None
    return fuori


class Ascolto:
    """Un audio sentito da uno o piu' modelli, che decidono insieme.

    `orecchie` e' un elenco di (tabella, simboli, vuoto, peso). Ogni modello
    dice quanto l'audio e' compatibile con una sequenza di suoni; il voto e' la
    somma pesata. Modelli diversi sbagliano in punti diversi, e dove da soli
    arrivano alla stessa trascrizione ci si puo' fidare di piu'.
    """

    # Per una sequenza che un modello ritiene impossibile: tanto, ma non
    # infinito, altrimenti un modello solo potrebbe mettere il veto.
    PAVIMENTO = -200.0
    # Oltre questa durata (istanti da 20 ms) si decide una pausa per volta: il
    # conto cresce con il quadrato, e un minuto di voce costerebbe minuti.
    LUNGO = 250

    def __init__(self, orecchie: list):
        self.orecchie = [(t, classi(s), larghe(classi(s)), v, p)
                         for t, s, v, p in orecchie]
        self.segni = [libera(t, s, v) for t, s, v, _ in orecchie]
        self.da_soli = [senza_doppie(ridotta([x for x, _ in segni]))
                        for segni in self.segni]
        self._voti = {}
        tagli = pause(orecchie[0][0], orecchie[0][2]) \
            if len(orecchie[0][0]) > self.LUNGO else []
        if tagli:
            self.uditi = [s for a, b in zip([0] + tagli, tagli + [None])
                          for s in Ascolto([(t[a:b], *resto)
                                            for t, *resto in orecchie]).uditi]
        else:
            self.uditi = self.apre(self._insieme())

    @property
    def accordo(self) -> bool:
        """I due modelli piu' pesanti, ognuno da solo, scrivono gli stessi suoni."""
        primi = sorted(range(len(self.orecchie)),
                       key=lambda k: -self.orecchie[k][4])[:2]
        return len(primi) > 1 and bool(self.uditi) and \
            self.da_soli[primi[0]] == self.da_soli[primi[1]]

    def _uno(self, quale: int, suoni, larghi: bool = False) -> float:
        tabella, gruppi, larghi_, vuoto, _ = self.orecchie[quale]
        gruppi = larghi_ if larghi else gruppi
        return compatibilita(tabella, gruppi, [
            VICINO[s] if s in VICINO and s not in gruppi else s
            for s in suoni], vuoto)

    def apre(self, suoni) -> list:
        """La stessa pronuncia, con ogni `e` e `o` decisa aperta o chiusa.

        Guarda solo il primo modello: gli altri, su questo, lo peggiorano.
        """
        ora = list(suoni)
        for k, suono in enumerate(stesse_vocali(suoni)):
            if suono in APERTE:
                aperta, soglia = APERTE[suono]
                chiusa, larga = (self._uno(0, ora[:k] + [v] + ora[k + 1:])
                                 for v in (suono, aperta))
                if chiusa > NIENTE or larga > NIENTE:
                    ora[k] = suono if chiusa - larga >= soglia else aperta
        return ora

    def voto(self, suoni, larghi: bool = False) -> float:
        """Con `larghi`, le vocali aperte e chiuse valgono uguale."""
        if larghi:
            suoni = stesse_vocali(suoni)
        chiave = (tuple(suoni), larghi)
        if chiave not in self._voti:
            voti = [(self._uno(k, suoni, larghi), o[4])
                    for k, o in enumerate(self.orecchie)]
            self._voti[chiave] = NIENTE if all(
                x == NIENTE for x, _ in voti) else sum(
                    p * max(x, self.PAVIMENTO) for x, p in voti)
        return self._voti[chiave]

    def _insieme(self) -> list:
        """La sequenza che mette meglio d'accordo i modelli.

        Si parte dalla migliore fra quelle che ognuno ha scritto da solo e si
        provano le differenze con le altre, tenendo subito quelle che
        migliorano. Una frase lunga ha molte differenze: rifare tutte le prove
        a ogni passo costava quasi un minuto per dodici parole.
        """
        proposte = [d for d in self.da_soli if d]
        if not proposte:
            return []
        ora, prima_di = max(proposte, key=self.voto), None
        while ora != prima_di:
            prima_di = ora
            for altra in proposte:
                # Dal fondo, cosi' le posizioni che restano sono ancora giuste.
                for k, prima, dopo in reversed(differenze(ora, altra)):
                    prova = senza_doppie(ora[:k] + ([dopo] if dopo else [])
                                         + ora[k + bool(prima):])
                    if prova and self.voto(prova) > self.voto(ora):
                        ora = prova
        return ora

    def scarto(self, suoni) -> float:
        """Quanto `suoni` spiega l'audio peggio di quello che si e' sentito.

        E' diviso per i suoni: vicino a zero va bene quanto l'ascolto libero,
        piu' e' alto piu' e' tirato. Le vocali aperte e chiuse non contano.
        """
        if not self.uditi or not suoni or self.voto(suoni, True) == NIENTE:
            return float("inf")
        return round((self.voto(self.uditi, True) - self.voto(suoni, True))
                     / max(len(self.uditi), len(suoni)), 3)

    def confronta(self, pronunce: list) -> list:
        """(probabilita', suoni) delle pronunce date, dalla piu' compatibile.

        Le probabilita' sommano a uno **fra le pronunce date**: se nessuna e'
        quella giusta, la meno sbagliata sembra sicura lo stesso. Per questo
        chi chiama guarda sempre anche lo `scarto`.
        """
        totale = _somma([self.voto(p) for p in pronunce])
        if totale == NIENTE:
            return []
        return sorted(((round(math.exp(self.voto(p) - totale), 4), p)
                       for p in pronunce), key=lambda x: -x[0])

    def riconosci(self, lessico: dict, quante: int = 40) -> list:
        """(scarto, suoni) delle parole del lessico, dalla piu' compatibile.

        `lessico` va da una sequenza di suoni (una tupla) alle sue scritture.
        Prima si tengono le `quante` parole piu' vicine a quello che si e'
        sentito, poi per ognuna si torna all'audio.
        """
        from .vincolo import distanza, suoni as stringi
        uditi = tuple(semivocali(stringi("".join(self.uditi))))
        if not uditi:
            return []
        # Una parola lunga meno di meta' non puo' essere tutta la registrazione:
        # davanti a una frase si risparmiano quaranta confronti inutili.
        lunghe = [s for s in lessico if 2 * len(s) + 2 >= len(uditi)]
        vicine = sorted(lunghe, key=lambda s: (
            distanza(uditi, s) / max(len(uditi), len(s)), s))[:quante]
        return sorted((self.scarto(s), s) for s in vicine
                      if self.scarto(s) < float("inf"))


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
