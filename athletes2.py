#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Athletes 2 · carica gli atleti dai risultati degli agenti – repo map-q-la28       versione 0.10 (01/01/2027)

CHE COSA FA
  1. Legge i 31 database dei risultati («Agente Judo», «Agente Vela», ...) e ricava l'elenco degli atleti:
     nome, NOC, sport, discipline disputate, codice della federazione.
  2. Legge Athletes (SOLO LETTURA) e copia due cose: la data di nascita (DOB) e tutti gli ELO.
     Nome, NOC, Disciplina e codici di Athletes servono solo a riconoscere la riga giusta.
  3. SOLO nel lancio vero (DRY_RUN=false) scrive in «Athletes 2»: crea gli atleti che mancano e, in quelli
     che ci sono già, completa le celle vuote, aggiunge le discipline nuove e aggiorna ELO e vittorie.
     Non cancella mai nulla.

NOVITÀ DELLA 0.10
  - Skateboarding (scheda 92, db «Agente Skateboarding»): `Sport` = `Skateboarding`, `Disciplina` = «Men's / Women's Park»
    o «Street». Vittoria = `Posizione` 1. Si copia `ELO Skate`. I PDF scrivono lo stesso skater in modi diversi: i nomi
    si uniscono con le regole già decise per l'ELO (funzione riconosci_persone di elo_skateboarding.py).
  - Ciclismo su strada (scheda 85, db «Agente Cycling Road»): `Sport` = `Cycling` (come BMX e MTB: una riga sola per chi fa
    più specialità), `Disciplina` = «Men's / Women's Road Race» o «Time Trial». Le classifiche finali delle corse a tappe
    (`General Classification`) non sono olimpiche: disciplina con 🔴. Nelle tappe a cronometro il nome della gara porta la
    tappa («Tour de France 2026 (FRA) · Stage 16»). Vittoria = `Posizione` 1: gare, tappe e classifiche finali.

NOVITÀ DELLA 0.9.1 (dopo l'esempio della «Solo prova»)
  - Equitazione: nelle classifiche parziali dei campionati il 1° non ha la medaglia («1° (classifica parziale)»).
  - Tennis: nelle gare a squadre (Davis, BJK, United Cup) niente medaglie: «finale persa (gara a squadre)» oppure
    «2 vinti, 1 persi (gara a squadre)».

NOVITÀ DELLA 0.9
  - RISULTATI NELLA PAGINA: nel corpo della pagina di ogni atleta di «Agents Athletes» una tabella con tutte le gare
    trovate nei db degli agenti, dalla più recente: data, gara, disciplina, risultato finale (un rigo per gara).
    Negli sport a incontri il risultato è il turno in cui l'atleta è stato eliminato (o la medaglia); negli sport
    a classifica il piazzamento finale. La tabella sta tra il titolo «🏅 Risultati dagli agenti» e la riga
    «— fine dei risultati —»: lo script cambia SOLO quella parte, il resto della pagina non lo tocca.
    Quando i risultati di un atleta cambiano, la vecchia tabella si toglie e se ne scrive una nuova.
  - Un'impronta (#…) scritta sotto il titolo e il file athletes2_risultati_cache.json (conservato da GitHub tra un
    lancio e l'altro) evitano di riscrivere le pagine che non sono cambiate.
  - Il primo carico richiede più lanci (circa 47.000 pagine): ogni lancio si ferma da solo prima del limite di
    GitHub e il successivo riprende dalle pagine che mancano.

NOVITÀ DELLA 0.8
  - BMX Freestyle (scheda 95, db «Agente BMX-Freestyle»): `Sport` = `Cycling` (come BMX Racing e MTB),
    `Disciplina` = «Men's / Women's Freestyle Park», come in Athletes. Vittoria = `Posizione` 1. Si copia `ELO BMX Free`.
  - Canoa sprint (scheda 94, db «Agente Canoe Sprint»): `Sport` = `Canoe Sprint`, `Disciplina` = colonna `Specialità`
    (nomi identici ad Athletes). K1 e C1 = una riga; K2 e C2 = una riga di coppia; K4 = la disciplina va a ogni
    componente. Vittoria = 1° nella Final A. Barche miste di due nazioni (`AUS/TAH`): la coppia resta senza NOC.
  - I nomi segnaposto delle fonti («ATHLETE UNKNOWN») non diventano atleti.

NOVITÀ DELLA 0.7.1
  - Taekwondo: la stessa persona scritta in modi diversi («Jafar ALDAOUD» / «Ja'afar ALDAOUD») ma con lo stesso
    codice `ID WT` e lo stesso genere diventa una riga sola. Prima nascevano 2-3 righe (74 righe doppie trovate da
    Claude il 27/12/2026). Lo script non cancella le righe doppie già scritte: si tolgono a mano, con il permesso di Gualtiero.

NOVITÀ DELLA 0.7
  - Tuffi (scheda 89, db «Agente Diving»): `Sport` = `Diving`; `Disciplina` = genere + `Specialità`, con i nomi
    di Athletes (compreso il refuso «Men's 10m Plaftorm», da usare così). Sincro = una riga di coppia, come in Athletes.
    Nessun codice: i tuffatori si riconoscono da nome + NOC + genere. Vittoria = `Posizione` 1. Si copia `ELO Div`.

NOVITÀ DELLA 0.6
  - Ginnastica artistica e ritmica (schede 90 e 91, db «Agente Gym Artistic» e «Agente Gym Rhythmic»):
    `Sport` = `Gym Artistic` / `Gym Rhythmic`, `Disciplina` = colonna `Specialità` (nomi identici ad Athletes),
    codice `ID FIG`. Squadre dell'artistica (`MAG Team`, `WAG Team`) e gruppi della ritmica (`Group All-Around`):
    la disciplina va a ogni componente. Vittoria = `Posizione` 1; ai Mondiali Juniores la vittoria porta «Junior».
  - ELO copiati anche dalle colonne nate in Athletes dopo il 17/12/2026: le 9 `ELO Gym …` e `ELO Pent`.
  - Nei codici dei componenti un posto vuoto («89788,,94047») non fa più perdere i codici degli altri.

NOVITÀ DELLA 0.5
  - Canottaggio (scheda 87, db «🚣 Agente Rowing»): `Sport` = `Rowing` (acqua piatta) o `Rowing Coastal` (beach sprint),
    come in Athletes; `Disciplina` = colonna `Specialità` dell'agente. Singolo = una riga; barche a due = una riga di
    coppia; quattro e otto = la disciplina va a ogni componente (timoniere compreso). Vittoria = 1° nella Final A.
    Nessun codice federale: in Athletes e in Athletes 2 non c'è una colonna per il codice World Rowing.

NOVITÀ DELLA 0.4.1
  - Due edizioni di un torneo con lo stesso nome nello stesso anno (es. «Coppa del Mondo Wuxi 2026» di febbraio
    e di novembre: stagioni di scherma diverse) restano due vittorie distinte: al nome si aggiunge il mese.

NOVITÀ DELLA 0.4
  - VITTORIE: «Wins 🔥» elenca i tornei e le gare vinti (dal più recente), «Wins 🔢» li conta. In Athletes 2 le due
    colonne sono un testo e un numero (in Athletes sono formule): le riscrive lo script a ogni lancio.
    Vittoria = finale vinta negli sport a incontri, 1° posto nella classifica finale negli altri.

NOVITÀ DELLA 0.3
  - Le discipline che in Athletes non esistono si creano in Athletes 2, con 🔴 davanti se non sono olimpiche.
  - Pugilato e vela: le scritture diverse della stessa persona si riuniscono in una riga («FERREIRA Beatriz» e
    «SOARES FERREIRA Beatriz»), con le regole degli ELO (schede 34 e 66).
  - «WT», «IJF», «UIPM», «FIE» e «TRI» sono riconosciuti come codici di atleti neutrali.

NOVITÀ DELLA 0.2
  - Le coppie restano una riga sola («Nome COGNOME/Nome COGNOME»), senza data di nascita.
  - Copia tutti gli ELO da Athletes; quelli rimasti fuori sono elencati in athletes2_elo_mancanti.csv.
  - Equitazione: il suo db non ha la colonna Gender e la 0.1 lo saltava.
  - Codici dei tornei IBA: «IBN-IND» = «IND».
  - Lancio automatico ogni giorno (workflow 2): se trova troppi atleti nuovi si ferma senza scrivere.

SICUREZZA: ATHLETES NON PUÒ ESSERE TOCCATO
  Tutte le chiamate a Notion passano da chiama(). Prima di ogni scrittura controlla_scrittura() verifica che la
  destinazione sia «Athletes 2»: qualunque altra scrittura ferma il programma.
  Dalla 0.9 sono ammessi anche: aggiungere blocchi in fondo a una pagina di Athletes 2 e cancellare i blocchi della
  sezione «🏅 Risultati dagli agenti» trovati in quelle pagine. Nessun altro blocco si può cancellare.

REGOLE
  - Una riga per atleta nelle gare individuali, una riga per COPPIA nelle gare a due: doppi di badminton e
    tennistavolo, barche a due, beach volley, Madison, squadre miste di tiro e tiro con l'arco.
  - Squadre di 3 o più (arco, inseguimento, velocità a squadre, staffetta): la disciplina va ai singoli componenti.
  - Le squadre nazionali senza nomi (es. scherma a squadre) non si scrivono.
  - Il NOC usa il valore esatto con la bandiera. Se il codice non esiste (AIN, UWW...), la cella resta vuota.
  - Disciplina usa le opzioni di Athletes; quelle che mancano si creano solo in Athletes 2 (elenco nel rapporto).
  - DOB solo per i singoli: se in Athletes ci sono più candidati con date diverse la cella resta vuota.
    Nel BMX, se in Athletes manca, si usa la data di nascita scritta dall'agente.

USO
  NOTION_TOKEN=... DRY_RUN=true SPORT=tutti RISULTATI=true python athletes2.py
  RISULTATI=false salta le tabelle dei risultati; RICONTROLLA=true ignora la memoria e rilegge ogni pagina.
Non servono librerie da installare. Se il tempo finisce basta rilanciare: riparte dagli atleti mancanti.
"""
import csv
import hashlib
import math
import datetime as dt
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
AVVIO = time.monotonic()
NOTION_VERSION = "2025-09-03"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"     # SOLO LETTURA
DS_ATHLETES2 = "439f48c9-aad9-81ec-bf27-000b32e7ba50"    # l'unico database in cui si scrive
DS_NATIONS = "2c6f48c9-aad9-803e-aec2-000bfad9cd3a"      # solo lettura: bandiere che mancano in Athletes
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI") or 320)
FINESTRA = 9000                # una ricerca di Notion dà al massimo 10.000 righe: dopo 9.000 si riparte
MAX_NUOVI_AUTOMATICO = 3000    # nel lancio automatico, oltre questo numero di righe nuove non si scrive
INTERVALLO = 0.36              # secondi tra due chiamate: Notion ne accetta circa 3 al secondo
# neutrali: possono essere atleti RUS o BLR (a volte la fonte scrive la sigla della federazione)
NEUTRI = {"", "AIN", "NEU", "UWW", "IJF", "WT", ".WT", "UIPM", "FIE", "TRI"}
SENZA_NAZIONE = NEUTRI | {"EOR", "IRT", "TRT", "RTA", "BRT", "REF"}      # e squadre dei rifugiati
OPERAI = 4                     # scritture in parallelo (il ritmo resta quello di INTERVALLO)

# ====================================================================== GLI AGENTI
G = {"Men": "Men's", "Women": "Women's"}
TIRO = {"ARM": "Men's 10m Air Rifle", "ARW": "Women's 10m Air Rifle", "R3PM": "Men's 50m Rifle 3 Positions",
        "R3PW": "Women's 50m Rifle 3 Positions", "APM": "Men's 10m Air Pistol", "APW": "Women's 10m Air Pistol",
        "RFPM": "Men's 25m Rapid Fire Pistol", "SPW": "Women's 25m Pistol", "TRM": "Men's Trap",
        "TRW": "Women's Trap", "SKM": "Men's Skeet", "SKW": "Women's Skeet", "ARMT": "10m Air Rifle Mixed Team",
        "APMT": "10m Air Pistol Mixed Team", "TRMT": "Trap Mixed Team", "SKMT": "Skeet Mixed Team"}
ARCO = {"Recurve Men": "Men's Recurve Individual", "Recurve Women": "Women's Recurve Individual",
        "Recurve Men Team": "Men's Recurve Team", "Recurve Women Team": "Women's Recurve Team",
        "Recurve Mixed Team": "Recurve Mixed team", "Compound Mixed Team": "Compound Mixed Team",
        "Compound Men": "Men's Compound Individual", "Compound Women": "Women's Compound Individual",
        "Compound Men Team": "Men's Compound Team", "Compound Women Team": "Women's Compound Team"}
ARMI = {"Fioretto": "Foil", "Spada": "Epee", "Sciabola": "Sabre"}
DOPPI = {"MS": "Men's Singles", "WS": "Women's Singles", "MD": "Men's Doubles", "WD": "Women's Doubles",
         "XD": "Mixed Doubles"}
BARCHE_A_DUE = ("Men's 49er", "Women's 49er FX", "Mixed 470", "Nacra 17")
STILI = {"Freestyle": "FS", "Greco-Roman": "GR", "Women's Wrestling": "WW"}


# ---------------------------------------------------------------- esiti di una riga (risultati nella pagina, 0.9)
# Ogni agente ha una funzione «esito»: dalla riga ricava un pezzo del risultato dell'atleta in quella gara.
#   ("pos", piazzamento, stato, fase)   sport a classifica; fase = (rango, nome della fase, posizione nella fase)
#   ("inc", turno, lato vincitore)      sport a incontri; lato vincitore = 1, 2 oppure 0 se non si sa
FINALI = {"Final", "Finale", "Final 1-2", "Gold", "Finals", "Title Match", "Final A"}
BRONZI = {"Finale 3° posto", "Final 3-5", "Final 3-4", "Bronze", "Final 3-5 ", "Small Final"}


def rango_turno(t):
    """Ordine approssimato dei turni, per sapere quale è il più avanzato («Semifinale» > «Quarti di finale»)."""
    t = (t or "").lower()
    for chiave, rango in (("qualif", -5), ("1/32", 2), ("1/16", 3), ("1/8", 4), ("1/4", 5), ("1/2", 6),
                          ("3-5", 6.5), ("3-4", 6.5), ("3° posto", 6.5), ("bronze", 6.5), ("small final", 6.5),
                          ("repech", 4.8), ("semi", 6), ("quart", 5), ("ottavi", 4), ("last 16", 4),
                          ("final", 7), ("title match", 7), ("gold", 7)):
        if chiave in t:
            return rango
    m = re.search(r"\b(\d+)\b", t)
    if m and ("tabellone" in t or "round of" in t or "last" in t):
        return 7 - math.log2(int(m.group(1)))          # da 128 = 0 a 16 = 3
    return 0                                           # batterie, gironi, turni unici


def e_pos(col="Posizione"):
    """Classifica: una riga dà il piazzamento finale (o lo stato: DNS, DNF...)."""
    return lambda r: ("pos", r.get(col), r.get("Stato"), None)


def e_fasi(col, fase, ordine):
    """Classifica con fasi (tiro, pentathlon): il piazzamento vale solo nella finale; altrimenti «eliminato in …»."""
    return lambda r: ("pos", r.get(col) if ordine.get(r.get(fase)) == max(ordine.values()) else None, r.get("Stato"),
                      (ordine.get(r.get(fase), 0), r.get(fase), r.get(col)))


def e_turni(col="Piazzamento finale"):
    """Barche e canoa: piazzamento finale della competizione; se manca, il turno più avanzato raggiunto."""
    return lambda r: ("pos", r.get(col), r.get("Stato"), (rango_turno(r.get("Turno")), r.get("Turno"), None))


def esito_equestre(r):
    """Equitazione: nelle classifiche parziali dei campionati (qualificazioni, «competition only») il 1° non è una
    medaglia: molti cavalieri a zero penalità risultano primi (stessa regola di vince_equestre)."""
    parziale = re.search(r"qualif|competition only|classification of the final competition|competition classification",
                         r.get("Prova") or "", re.I)
    return ("pos", r.get("Posizione"), r.get("Stato"), None, "parziale" if parziale else "")


def esito_tennis(r):
    """Tennis: nelle gare a squadre (Davis, BJK, United Cup) il singolare non dà il piazzamento del torneo."""
    return ("inc", r.get("Turno"), 1, "squadre" if (r.get("Livello") or "").startswith(SQUADRE_TENNIS) else "")


def e_inc(lato_vincente=lambda r: 1):
    """Incontri: chi vince sta di solito in Player 1."""
    return lambda r: ("inc", r.get("Turno"), lato_vincente(r))


def lato_judo(r):
    return 1 if r["Winner"] and r["Winner"] == r["Player 1"] else 2 if r["Winner"] and r["Winner"] == r["Player 2"] else 0


def lato_squash(r):
    m = re.match(r"(\d+)-(\d+)", r.get("Score") or "")
    if m and "ritiro" not in (r.get("Score") or "") and m.group(1) != m.group(2):
        return 1 if int(m.group(1)) > int(m.group(2)) else 2
    return vince_squash(r)                              # finali vinte per walkover o ritiro


def esito_surf(r):
    """Surf: heat da 2-4; vale l'ultimo turno raggiunto (Ordine turno), la finale vinta o persa."""
    finale_ = r.get("Turno") in ("Final", "Finals", "Title Match")
    pos = 1 if vince_surf(r) else 2 if finale_ and (r.get("Posizione") == 2 or r.get("Esito") == "Runner-up") else None
    return ("pos", pos, r.get("Stato"), (r.get("Ordine turno") or rango_turno(r.get("Turno")), r.get("Turno"), None))


def finale(*turni, se=lambda r: True):
    """Sport a incontri con il vincitore in Player 1: vince il lato 1 se la riga è la finale."""
    return lambda r: 1 if r["Turno"] in turni and se(r) else 0


def primo(colonna="Posizione", se=lambda r: True):
    """Sport a classifica: vince chi ha 1 nella colonna."""
    return lambda r: 1 if r[colonna] == 1 and se(r) else 0


def vince_judo(r):
    """Nel judo il lato 1 è il bianco: il vincitore sta nella colonna Winner."""
    if r["Turno"] != "Final" or not r["Winner"]:
        return 0
    return 1 if r["Winner"] == r["Player 1"] else 2 if r["Winner"] == r["Player 2"] else 0


def vince_surf(r):
    """Finale vinta; nel Title Match (anche al meglio delle 3 heat) conta la scritta Champion / Runner-up."""
    return 1 if r["Turno"] in ("Final", "Finals", "Title Match") and r["Posizione"] == 1 and r["Esito"] != "Runner-up" else 0


def vince_squash(r):
    """Nello squash Player 1 non è sempre il vincitore: decide lo Score, scritto dalla parte di Player 1."""
    if r["Turno"] != "Final":
        return 0
    m = re.match(r"(\d+)-(\d+)", r["Score"] or "")
    if m and "ritiro" not in r["Score"] and m.group(1) != m.group(2):
        return 1 if int(m.group(1)) > int(m.group(2)) else 2
    # walkover e ritiri: il vincitore si legge dal file della pagina squash, nello stesso repository
    vincitore = finali_squash().get((frozenset((chiave_nome(r["Player 1"]), chiave_nome(r["Player 2"]))), r["Data"]))
    if vincitore:
        return 1 if vincitore == chiave_nome(r["Player 1"]) else 2
    if m and m.group(1) != m.group(2):
        return 1 if int(m.group(1)) > int(m.group(2)) else 2
    return 0


def finali_squash(_memoria={}):
    if not _memoria:
        _memoria["finali"] = {}
        try:
            dati = json.loads((CARTELLA / "squash-risultati.json").read_text(encoding="utf-8"))
            c = dati["campi"]
            for riga in dati["incontri"]:
                v = dict(zip(c, riga))
                if v["turno"] == "Final":
                    a, b = chiave_nome(v["vincitore"]), chiave_nome(v["sconfitto"])
                    _memoria["finali"][frozenset((a, b)), v["data"]] = a
        except (OSError, KeyError, ValueError):
            pass
    return _memoria["finali"]


def prepara_lotta(righe):
    """Lotta: finale «Final 1-2» (o «Gold»); nelle categorie a girone unico vince il primo del girone.

    Girone: più vittorie; a parità tra due lo scontro diretto, altrimenti la differenza punti
    (stessa regola della pagina Performance Lotta, scheda 18)."""
    gare = defaultdict(list)
    for r in righe:
        r["_vince"] = 0
        r["_lato"] = 1 if r["Vincitore"] == r["Player 1"] else 2 if r["Vincitore"] == r["Player 2"] else 0
        gare[r["Torneo"], (r["Data"] or "")[:4], r["Stile"], r["Categoria"]].append(r)
    for incontri in gare.values():
        finali = [r for r in incontri if r["Turno"] in ("Final 1-2", "Gold")]
        if finali:
            ultima = max(finali, key=lambda r: r["Data"] or "")
            ultima["_vince"] = ultima["_lato"]
            continue
        if not all(re.fullmatch(r"Round \d+", r["Turno"] or "") for r in incontri):
            continue                       # due gironi o tabellone senza finale: campione non determinabile
        vittorie, punti = Counter(), Counter()
        for r in incontri:
            m = re.match(r"(\d+)-(\d+)", r["Score"] or "")
            for lato in (1, 2):
                chi = r[f"ID UWW {lato}"] or r[f"Player {lato}"]
                vittorie[chi] += r["_lato"] == lato
                if m:
                    punti[chi] += int(m.group(lato)) - int(m.group(3 - lato))
        massimo = max(vittorie.values())
        primi = [c for c in vittorie if vittorie[c] == massimo]
        chi_lato = lambda r, lato: r[f"ID UWW {lato}"] or r[f"Player {lato}"]
        campione = max(primi, key=lambda c: punti[c])
        if len(primi) == 2:
            for r in incontri:
                if r["_lato"] and {chi_lato(r, 1), chi_lato(r, 2)} == set(primi):
                    campione = chi_lato(r, r["_lato"])
        # la vittoria si segna sull'ultimo incontro del campione
        ultimo = max((r for r in incontri if campione in (chi_lato(r, 1), chi_lato(r, 2))), key=lambda r: r["Data"] or "")
        ultimo["_vince"] = 1 if chi_lato(ultimo, 1) == campione else 2


def prova_equestre(r):
    """Nome breve della prova: «12 · Rolex Grand Prix · Int. jumping competition (1.60 m)» -> «Rolex Grand Prix».

    Nel completo c'è una sola prova per torneo e il nome non serve (tranne nei campionati)."""
    pezzi = [p.strip() for p in (r["Prova"] or "").split(" · ")]
    codice = ""
    if len(pezzi) > 1 and re.fullmatch(r"[A-Z]{0,3}\d+[A-Za-z]?|INDIV", pezzi[0]):
        codice, pezzi = pezzi[0], pezzi[1:]
    if r["Disciplina"] == "Eventing" and "Championship" not in pezzi[0]:
        return ""
    intero = re.sub(r"^(?:(?:US)?\$[\d,]+\s*|CSIO?5\*(?:-W)?\s*(?:-\s*)?)+", "", pezzi[0])
    nome = re.split(r",? (?:- |– )?part of| (?:presented|sponsored|powered|supported) by| Int\. ", intero, flags=re.I)[0]
    if nome.lower() == "grand prix":
        nome = intero                      # senza lo sponsor due tappe diverse avrebbero lo stesso nome
    if r["Disciplina"] == "Dressage" and nome.startswith(("FEI Dressage World Cup", "Grand Hotel")):
        # nella stessa tappa il Grand Prix e il Freestyle possono avere lo stesso nome: il tipo sta nel secondo pezzo
        tipo = re.search(r"Grand Prix(?: Freestyle| Special)?", " ".join(pezzi[1:]), re.I)
        if not re.search(r"Grand Prix|Freestyle", nome, re.I):
            nome += f" - {tipo.group(0) if tipo else codice}"
    return nome[:80].strip(" -–,")


def vince_equestre(r):
    """1° posto, escluse le classifiche parziali dei campionati: qualificazioni e «solo prova», dove molti
    cavalieri a zero penalità risultano tutti primi e nessuno ha ancora vinto il titolo."""
    parziale = re.search(r"qualif|competition only|classification of the final competition|competition classification",
                         r["Prova"] or "", re.I)
    return 1 if r["Posizione"] == 1 and not parziale else 0


# Canottaggio: una riga per equipaggio e per gara; «Equipaggio» = «COGNOME Nome / COGNOME Nome / …»
DS_ROWING = "43df48c9-aad9-8115-a88b-000bfddb635b"
CANOTTAGGIO = dict(
    chi=[("Equipaggio", "NOC", None, "Equipaggio")], altre=["Disciplina", "Specialità", "Turno", "Posizione"],
    disc=lambda r: r["Specialità"],                                      # nomi identici a Disciplina di Athletes
    coppia=lambda r: bool(re.search(r"\((C?M|C?W|C?Mix)2[x-]\)", r["Specialità"] or "")),   # 2-, 2x, CMix2x
    squadra=lambda r: bool(re.search(r"\((M|W)(4|8)", r["Specialità"] or "")),          # 4-, 4x, 8+
    vince=primo(se=lambda r: r["Turno"] == "Final A"))


def disciplina_tuffi(r):
    """«Men» + «10m Platform» -> «Men's 10m Plaftorm» (in Athletes il nome ha questo refuso: si usa così)."""
    d = f"{G.get(r['Gender'], '')} {r['Specialità'] or ''}".strip()
    return "Men's 10m Plaftorm" if d == "Men's 10m Platform" else d


# Ginnastica artistica e ritmica: stesse colonne nei due db (schede 90 e 91); nelle squadre «Ginnasta» = NOC
GINNASTICA = dict(
    id="ID FIG", id_membri="ID FIG componenti",
    chi=[("Ginnasta", "NOC", "ID FIG", "Componenti")], altre=["Specialità", "Posizione", "Fascia"],
    disc=lambda r: r["Specialità"],                                      # nomi identici a Disciplina di Athletes
    gara=lambda r: "Junior" if r["Fascia"] == "Junior" else "",
    vince=primo())


SQUADRE_TENNIS = ("United Cup", "Davis", "BJK")      # la finale è di squadra: un singolare vinto non è un torneo vinto
F_TENNIS = finale("Finale", se=lambda r: r["Fase"] != "Qualificazione" and r["Esito"] != "Interrotto"
                  and not (r["Livello"] or "").startswith(SQUADRE_TENNIS))


def due(nome="Player", noc="NOC", id_=None, membri=None):
    """Colonne di un db «incontro per incontro»: i due avversari."""
    return [(f"{nome} {n}", f"{noc} {n}", f"{id_} {n}" if id_ else None, f"{membri} {n}" if membri else None)
            for n in (1, 2)]


def con_genere(testo):
    return lambda r: f"{G[r['Gender']]} {testo}" if r.get("Gender") in G else None


def unisci_skater(atleti):
    """Skateboard: nessun codice atleta e nomi scritti in modi diversi («LAVALLEE Gabi» / «LAVALLEE Gabriel»).
    Usa le stesse unioni dell'ELO (scheda 92 §10.3): automatiche, più l'elenco STESSA_PERSONA."""
    import elo_skateboarding as E                      # si usano solo le funzioni sui nomi: non legge e non scrive nulla
    voci = [{"gender": x["genere"], "noc": x["noc"], "nome": x["nome"]} for x in atleti.values()]
    persone, _, _ = E.riconosci_persone(voci)
    gruppi = defaultdict(list)
    for chiave, x in atleti.items():
        gruppi[persone[x["genere"], x["noc"], E.parole_nome(x["nome"])]].append(chiave)
    for membri in (m for m in gruppi.values() if len(m) > 1):
        membri.sort(key=lambda c: atleti[c]["ultimo"])
        x = atleti[membri[-1]]                         # vale il nome usato nella gara più recente
        for c in membri[:-1]:
            y = atleti.pop(c)
            for campo in ("disc", "chiavi", "nocs", "ids"):
                x[campo] |= y[campo]                   # «chiavi» tiene tutte le scritture: servono a trovare la pagina
            x["vittorie"].update(y["vittorie"])
            unisci_risultati(x, y)
    return atleti


# Per ogni agente:
#   sport    valore di Sport in Athletes                    ds       data source del db dei risultati
#   chi      (colonna nome, NOC, codice, componenti)        id       colonna di Athletes 2 per il codice (o None)
#   disc     funzione riga -> Disciplina come in Athletes   altre    altre colonne da leggere
#   tieni    righe da usare                                 nomecog  True se la fonte scrive «Nome Cognome»
#   vince    funzione riga -> lato vincitore del torneo (1, 2, oppure 0 se la riga non assegna la vittoria)
#   torneo   colonna con il nome del torneo (di norma Torneo)   gara  nome della gara, se non basta la disciplina
#   dopo     funzione che riunisce gli atleti con regole proprie dello sport (dalla 0.10)
#   varianti True = riunisce le scritture diverse della stessa persona
#   id_membri colonna con i codici dei componenti           coppia   righe che contengono una coppia
#   esito    funzione riga -> pezzo del risultato della gara (dalla 0.9, vedi e_pos, e_inc...)
#   facolt   colonne lette solo se esistono nel db           bronzo_semi  True = chi perde la semifinale è 3° (boxe, taekwondo)
AGENTI = [
    dict(nome="Archery", esito=e_inc(), sport="Archery", ds="42af48c9-aad9-8148-ae97-000b3be5fc93", id="ID WA", vince=finale("Finale"),
         chi=due(id_="ID WA", membri="Componenti"), altre=["Categoria", "Turno"], disc=lambda r: ARCO.get(r["Categoria"]),
         squadra=lambda r: "Team" in (r["Categoria"] or ""), coppia=lambda r: "Mixed" in (r["Categoria"] or "")),
    dict(nome="Badminton", esito=e_inc(), sport="Badminton", ds="9889a589-1e47-4b81-ae82-d8efe957296e", id="ID BWF", vince=finale("Final"),
         chi=due(id_="ID BWF"), altre=["Disciplina", "Turno"], coppia=lambda r: r["Disciplina"] in ("MD", "WD", "XD"),
         disc=lambda r: "🏸" + DOPPI.get(r["Disciplina"], "?")),
    dict(nome="Beach Volley", esito=e_inc(), sport="Beachvolley", ds="436f48c9-aad9-814f-be91-000beaf74974", id=None, vince=finale("Finale", se=lambda r: r["Fase"] != "Qualificazione"),
         altre=["Turno", "Fase"], coppia=lambda r: True,
         chi=due(nome="Coppia", id_="ID VIS"), disc=lambda r: f"Beach Volley {G.get(r['Gender'], '?')}"),
    dict(nome="BMX-Race", esito=e_pos(), facolt=["Stato"], sport="Cycling", ds="430f48c9-aad9-812a-88d1-000b97829325", id=None, vince=primo(),
         chi=[("Corridore", "NOC", None, None)], altre=["Data di nascita", "Posizione"], disc=con_genere("BMX Race")),
    dict(nome="BMX Freestyle", esito=e_pos(), facolt=["Stato"], sport="Cycling", ds="444f48c9-aad9-817d-b2ad-000b03c57b9b", id=None, vince=primo(),
         chi=[("Corridore", "NOC", "ID UCI", None)], altre=["Posizione"], disc=con_genere("Freestyle Park")),
    dict(nome="Boxing", esito=e_inc(), bronzo_semi=True, sport="Boxing", ds="42af48c9-aad9-8108-8b2d-000b69a15b00", id=None, vince=finale("Finale", se=lambda r: r["Decisione"] != "NC"),
         chi=due(), altre=["Categoria", "Turno", "Decisione"], disc=lambda r: r["Categoria"], varianti=True),
    dict(nome="Canoe Sprint", esito=e_turni(), facolt=["Stato", "Piazzamento finale"], sport="Canoe Sprint", ds="444f48c9-aad9-8157-9195-000b218f8e15", id=None,
         vince=primo(se=lambda r: r["Turno"] == "Final A"),
         chi=[("Equipaggio", "NOC", "ID ICF", "Equipaggio")], altre=["Specialità", "Turno", "Posizione"],
         disc=lambda r: r["Specialità"],                                  # nomi identici a Disciplina di Athletes
         coppia=lambda r: bool(re.search(r" (K|C)2 ", r["Specialità"] or "")),    # K2 500, C2 500: una riga di coppia
         squadra=lambda r: " K4 " in (r["Specialità"] or "")),                  # K4 500: disciplina a ogni componente
    dict(nome="Canoe Slalom", esito=e_turni(), facolt=["Stato", "Turno"], sport="Canoe Slalom", ds="431f48c9-aad9-81d4-bc08-000b8e3582a8", id=None, vince=primo("Piazzamento finale"),
         chi=[("Atleta", "NOC", "ID ICF", None)], altre=["Specialità", "Piazzamento finale"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Specialità']}"),
    dict(nome="Cycling Track", esito=e_pos(), facolt=["Stato"], sport="Cycling Track", ds="437f48c9-aad9-81b5-b41b-000bec95a1e0", id=None, vince=primo(),
         chi=[("Corridore", "NOC", "ID UCI", "Componenti")], id_membri="ID UCI componenti", altre=["Specialità", "Posizione"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Specialità']}",
         squadra=lambda r: r["Specialità"] in ("Team Sprint", "Team Pursuit", "Madison"),
         coppia=lambda r: r["Specialità"] == "Madison"),
    dict(nome="Cycling Road", esito=e_pos(), facolt=["Stato"], sport="Cycling", ds="439f48c9-aad9-81be-b15c-000b007ff069", id=None, vince=primo(),
         chi=[("Corridore", "NOC", "ID UCI", None)], altre=["Specialità", "Tappa", "Posizione"],
         gara=lambda r: r["Tappa"] or "",                                 # «Stage 5», «Prologue»; vuota per gare e classifiche
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Specialità']}"),
    dict(nome="Skateboarding", esito=e_pos(), facolt=["Stato"], sport="Skateboarding", ds="443f48c9-aad9-8107-99fa-000b7623fb45", id=None, vince=primo(),
         chi=[("Skater", "NOC", None, None)], altre=["Specialità", "Posizione"], dopo=unisci_skater,
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Specialità']}"),
    dict(nome="Equestrian", esito=esito_equestre, facolt=["Stato"], sport="Equestrian", ds="42ff48c9-aad9-8117-9df7-000be12ea38b", id="ID FEI", vince=vince_equestre, gara=prova_equestre,
         chi=[("Cavaliere", "NOC", "ID FEI", None)], altre=["Disciplina", "Tipo", "Posizione", "Prova"],
         tieni=lambda r: r["Tipo"] != "Squadra", disc=lambda r: f"{r['Disciplina']} Individual",
         senza_genere=True),
    dict(nome="Judo", esito=e_inc(lato_judo), sport="Judo", ds="410f48c9-aad9-807c-a3ec-000b4d5ea2ab", id="ID IJF", vince=vince_judo,
         chi=due(id_="ID IJF"), altre=["Categoria", "Turno", "Winner"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {(r['Categoria'] or '?').replace(' ', '')}"),
    dict(nome="MTB", esito=e_pos(), facolt=["Stato"], sport="Cycling", ds="437f48c9-aad9-819a-98e1-000bfaf4a96e", id=None, vince=primo(),
         altre=["Posizione"],
         chi=[("Corridore", "NOC", "ID UCI", None)], disc=con_genere("MTB Event")),
    dict(nome="Pentathlon", esito=e_fasi("Posizione", "Fase", {"Qualificazione": 1, "Semifinale": 2, "Finale": 3}), sport="Modern Pentathlon", ds="42bf48c9-aad9-813e-bca0-000b84c76db9", id=None, vince=primo(se=lambda r: r["Fase"] == "Finale"),
         altre=["Posizione", "Fase"],
         chi=[("Player", "NOC", "ID UIPM", None)], disc=con_genere("Modern Pentathlon")),
    dict(nome="Scherma", esito=e_inc(), sport="Fencing", ds="09bfeb86-04dd-45cb-bebe-dfd277c75f1f", id="ID FIE", vince=finale("Finale"),
         chi=due(id_="ID FIE"), altre=["Arma", "Gara", "Turno"], tieni=lambda r: r["Gara"] != "Squadre",
         disc=lambda r: f"{G.get(r['Gender'], '?')} Individual {ARMI.get(r['Arma'], '?')}"),
    dict(nome="Rowing", esito=e_turni(), facolt=["Stato", "Piazzamento finale"], sport="Rowing", ds=DS_ROWING, id=None, tieni=lambda r: r["Disciplina"] == "Rowing", **CANOTTAGGIO),
    dict(nome="Rowing Coastal", esito=e_turni(), facolt=["Stato", "Piazzamento finale"], sport="Rowing Coastal", ds=DS_ROWING, id=None,
         tieni=lambda r: r["Disciplina"] == "Rowing Coastal", **CANOTTAGGIO),
    dict(nome="Shooting", esito=e_fasi("Pos", "Fase", {"Qualificazione": 1, "Finale": 2}), sport="Shooting", ds="425f48c9-aad9-813e-a856-000b9c9c8a64", id="ID ISSF", vince=primo("Pos", se=lambda r: r["Fase"] == "Finale"),
         chi=[("Nome", "NOC", "ID ISSF", "Membri")], id_membri="ID ISSF membri", altre=["ID univoco", "Pos", "Fase"],
         disc=lambda r: TIRO.get(((r["ID univoco"] or "").replace("\\", "").split("|") + [""])[1]),
         squadra=lambda r: r["Gender"] == "Mixed", coppia=lambda r: r["Gender"] == "Mixed"),
    dict(nome="Sport Climbing", esito=e_pos("Piazzamento"), sport="Sport Climbing", ds="429f48c9-aad9-81ca-bd2c-000bcc149196", id="ID WC", vince=primo("Piazzamento"),
         chi=[("Player", "NOC", "ID WC", None)], altre=["Disciplina", "Piazzamento"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Disciplina']}"),
    dict(nome="Squash", esito=e_inc(lato_squash), sport="Squash", ds="40ef48c9-aad9-805d-8f9a-000b9a77a7eb", id=None, vince=vince_squash,
         altre=["Turno", "Score"], nomecog=True,
         chi=due(), disc=con_genere("Squash")),
    dict(nome="Surfing", esito=esito_surf, facolt=["Stato", "Ordine turno"], sport="Surfing", ds="436f48c9-aad9-81c5-ac29-000ba168bf3b", id="ID WSL", vince=vince_surf,
         altre=["Turno", "Posizione", "Esito"], nomecog=True,
         chi=[("Surfista", "NOC", "ID WSL", None)], disc=con_genere("Surfing")),
    dict(nome="Taekwondo", esito=e_inc(), bronzo_semi=True, sport="Taekwondo", ds="426f48c9-aad9-8149-9eee-000b90e77ef2", id="ID WT", vince=finale("Finale"),
         un_codice=False, chi=due(id_="ID WT"), altre=["Categoria", "Turno"],
         disc=lambda r: re.sub(r"^(Men|Women) ", r"\1's ", r["Categoria"] or "")),
    dict(nome="Tennis ATP", esito=esito_tennis, sport="Tennis", ds="438f48c9-aad9-8161-9f43-000b9b1462dd", id="ID ATP", vince=F_TENNIS,
         altre=["Turno", "Fase", "Esito", "Livello"], nomecog=True,
         chi=due(id_="ID ATP"), disc=lambda r: "🎾Men's Singles"),
    dict(nome="Tennis WTA", esito=esito_tennis, sport="Tennis", ds="438f48c9-aad9-8115-8dff-000b31ede64b", id="ID TML", vince=F_TENNIS,
         altre=["Turno", "Fase", "Esito", "Livello"], nomecog=True,
         chi=due(id_="ID TML"), disc=lambda r: "🎾Women's Singles"),
    dict(nome="Tennis Tavolo", esito=e_inc(), sport="Table Tennis", ds="41df48c9-aad9-817f-98ea-000bc2c69bc1", id="ID ITTF", vince=finale("Final", se=lambda r: r["Tabellone"] != "Qualificazione"),
         chi=due(id_="ID ITTF"), altre=["Disciplina", "Turno", "Tabellone"], coppia=lambda r: r["Disciplina"] in ("MD", "WD", "XD"),
         disc=lambda r: "🏓" + DOPPI.get(r["Disciplina"], "?")),
    dict(nome="Trampoline", esito=e_pos(), sport="Trampoline", ds="438f48c9-aad9-81d2-aca5-000b1646f0bc", id="ID FIG", vince=primo(),
         altre=["Posizione"],
         chi=[("Ginnasta", "NOC", "ID FIG", None)], disc=lambda r: f"Trampoline {r['Gender']}"),
    dict(nome="Diving", esito=e_pos(), facolt=["Stato"], sport="Diving", ds="43ff48c9-aad9-8126-9d36-000b5e0001db", id=None, vince=primo(),
         altre=["Specialità", "Posizione"], chi=[("Atleta", "NOC", None, None)],
         coppia=lambda r: (r["Specialità"] or "").startswith("Synch"),        # sincro: «COGNOME Nome / COGNOME Nome»
         disc=disciplina_tuffi),
    dict(nome="Gym Artistic", esito=e_pos(), sport="Gym Artistic", ds="43ff48c9-aad9-8194-ab74-000bb6b50034", **GINNASTICA,
         squadra=lambda r: r["Specialità"] in ("MAG Team", "WAG Team")),
    dict(nome="Gym Rhythmic", esito=e_pos(), sport="Gym Rhythmic", ds="441f48c9-aad9-8193-b61a-000b344866a6", **GINNASTICA,
         squadra=lambda r: r["Specialità"] == "Group All-Around"),
    dict(nome="Triathlon", esito=e_pos(), facolt=["Stato"], sport="Triathlon", ds="437f48c9-aad9-8181-9c3c-000b14d5a39b", id=None, vince=primo(),
         chi=[("Atleta", "NOC", "Codice WT", "Componenti")], id_membri="Codici componenti", altre=["Disciplina", "Posizione"],
         disc=lambda r: "3️⃣MixedRelay" if r["Disciplina"] == "Staffetta mista" else f"{G.get(r['Gender'], '?')} Triathlon",
         squadra=lambda r: r["Disciplina"] == "Staffetta mista"),
    dict(nome="Vela", esito=e_pos(), sport="Sailing", ds="41bf48c9-aad9-814c-a19a-000b29ce3118", id="ID WS", vince=primo(), torneo="Evento",
         chi=[("Timoniere", "NOC", "ID WS 1", None)], altre=["Classe", "Prodiere", "ID WS 2", "Posizione"],
         coppia=lambda r: bool(r["Prodiere"]) or r["Classe"] in BARCHE_A_DUE, secondo=("Prodiere", "ID WS 2"), disc=lambda r: r["Classe"], data="Data fine", senza_genere=True,
         varianti=True, id_falso=r"[A-Z]{3}\d+"),      # «AUS81» è un numero velico, non un codice
    dict(nome="Weightlifting", esito=e_pos(), sport="Weightlifting", ds="430f48c9-aad9-81ea-b859-000b7f75116d", id=None, vince=primo(), gara=lambda r: "Junior" if r["Fascia"] == "Junior" else "",
         chi=[("Atleta", "NOC", None, None)], altre=["Categoria", "Posizione", "Fascia"],
         disc=lambda r: re.sub(r"^(Men|Women) ", r"\1's ", r["Categoria"] or "")),
    dict(nome="Wrestling", esito=e_inc(lambda r: r["_lato"]), sport="Wrestling", ds="40ef48c9-aad9-809e-995f-000b5420780c", id="ID UWW", vince=lambda r: r["_vince"], prepara=prepara_lotta,
         chi=due(id_="ID UWW"), altre=["Categoria", "Stile", "Turno", "Vincitore", "Score"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {(r['Categoria'] or '?').replace(' ', '')} {STILI.get(r['Stile'], '?')}"),
]
# Discipline olimpiche di LA28 che in Athletes non ci sono: si creano senza 🔴 (scheda 62). Tutte le altre con 🔴.
OLIMPICHE_NUOVE = {("Taekwondo", "Men's +80kg"), ("Taekwondo", "Women's +67kg")}
BRITANNICHE = {"ENG", "SCO", "WAL", "NIR", "GGY", "JEY", "IMN", "IOM", "GIB"}
COLONNE_ELO = ["ELO", "ELO ATP", "ELO Arc", "ELO Bad", "ELO Boulder", "ELO Box", "ELO Dressage", "ELO Eventing", "ELO FS",
               "ELO Fen", "ELO GR", "ELO Jumping", "ELO Lead", "ELO Sho", "ELO Speed", "ELO Surf", "ELO TKD", "ELO TT",
               "ELO Tramp", "ELO Vela", "ELO WTA",
               # dalla 0.6: ginnastica artistica (scheda 90) e pentathlon (scheda 88)
               "ELO Gym AA", "ELO Gym FX", "ELO Gym PH", "ELO Gym SR", "ELO Gym VT", "ELO Gym PB", "ELO Gym HB",
               "ELO Gym UB", "ELO Gym BB", "ELO Pent",
               "ELO Div",                                                  # dalla 0.7: tuffi (scheda 89)
               "ELO BMX Free",                                             # dalla 0.8: BMX Freestyle (scheda 95)
               "ELO Skate"]                                                # dalla 0.10: skateboarding (scheda 92)
WINS, N_WINS = "Wins 🔥", "Wins 🔢"      # in Athletes 2: testo e numero
RIUNITI_PER_CODICE = []                   # taekwondo: scritture diverse con lo stesso codice, unite (0.7.1)
VITTORIE_IN_MENO = []                     # atleti che in questo lancio avrebbero meno vittorie di quelle già scritte
COLONNE_ID = sorted({a["id"] for a in AGENTI if a["id"]})

_log, _blocco, _prossima = [], threading.Lock(), [0.0]
PAGINE_SCRIVIBILI = set()      # pagine lette da «Athletes 2»: le sole che si possono aggiornare
NUOVE_PAGINE = set()           # pagine create in questo lancio: sono vuote, non serve leggerle (0.9)
BLOCCHI_NOSTRI = set()         # blocchi della sezione «Risultati» trovati nelle pagine di Athletes 2: i soli cancellabili


def log(testo=""):
    """Scrive nel log di GitHub e nel rapporto."""
    print(testo, flush=True)
    _log.append(str(testo))


def minuti():
    return (time.monotonic() - AVVIO) / 60


# ====================================================================== NOTION
def controlla_scrittura(metodo, percorso, corpo):
    """Lascia passare le letture e le scritture in «Athletes 2»; blocca tutto il resto."""
    if metodo == "GET" or (metodo == "POST" and re.fullmatch(r"data_sources/[0-9a-f-]+/query(\?.*)?", percorso)):
        return
    if metodo == "POST" and percorso == "pages" and (corpo or {}).get("parent", {}).get("data_source_id") == DS_ATHLETES2:
        return
    if metodo == "PATCH" and percorso.startswith("pages/") and percorso[6:] in PAGINE_SCRIVIBILI \
            and set(corpo or {}) == {"properties"}:
        return
    # dalla 0.9: tabella dei risultati in fondo a una pagina di Athletes 2, e cancellazione della vecchia tabella
    m = re.fullmatch(r"blocks/([0-9a-f-]+)/children", percorso)
    if metodo == "PATCH" and m and m.group(1) in PAGINE_SCRIVIBILI and set(corpo or {}) == {"children"}:
        return
    if metodo == "DELETE" and percorso.startswith("blocks/") and percorso[7:] in BLOCCHI_NOSTRI and corpo is None:
        return
    raise PermissionError(f"SCRITTURA BLOCCATA: {metodo} {percorso} non riguarda «Athletes 2».")


def chiama(metodo, percorso, corpo=None):
    """Chiamata all'API di Notion, con il ritmo giusto e nuovi tentativi se Notion è occupato."""
    controlla_scrittura(metodo, percorso, corpo)
    # una creazione (pagina o blocchi aggiunti) non si ripete dopo un errore incerto: nascerebbe un doppione
    crea = (metodo == "POST" and percorso == "pages") or (metodo == "PATCH" and percorso.endswith("/children"))
    dati = json.dumps(corpo).encode() if corpo is not None else None
    for tentativo in range(7):
        with _blocco:                                  # una partenza ogni INTERVALLO secondi, anche in parallelo
            attesa = _prossima[0] - time.monotonic()
            _prossima[0] = max(_prossima[0], time.monotonic()) + INTERVALLO
        if attesa > 0:
            time.sleep(attesa)
        richiesta = urllib.request.Request(f"https://api.notion.com/v1/{percorso}", data=dati, method=metodo, headers={
            "Authorization": f"Bearer {os.environ['NOTION_TOKEN'].strip()}", "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                return json.load(risposta)
        except urllib.error.HTTPError as e:
            testo = e.read().decode(errors="replace")[:400]
            # una creazione si ripete solo con 409 e 429 (rifiutata di sicuro): altrimenti potrebbe nascere un doppione
            if tentativo < 6 and (e.code in (409, 429) or (e.code >= 500 and not crea)):
                time.sleep(float(e.headers.get("Retry-After") or 2 ** tentativo))
                continue
            if e.code == 404:
                raise RuntimeError(f"Notion non trova {percorso.split('?')[0]}: apri il database, ••• → Connessioni, "
                                   "aggiungi «Agente Squash».")
            raise RuntimeError(f"Notion ha risposto {e.code}: {testo}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if crea or tentativo == 6:
                raise RuntimeError(f"Notion non raggiungibile: {e}")
            time.sleep(2 ** tentativo)


def valore(p):
    """Valore semplice di una proprietà Notion."""
    if not p:
        return None
    t = p["type"]
    if t in ("title", "rich_text"):
        return "".join(x.get("plain_text", "") for x in p[t]).strip()
    if t == "select":
        return (p[t] or {}).get("name")
    if t == "multi_select":
        return [x["name"] for x in p[t]]
    if t == "date":
        return ((p[t] or {}).get("start") or "")[:10]
    return p.get(t)


def leggi(ds, colonne, nome, verso="ascending", facoltative=()):
    """Tutte le righe di un database, anche oltre le 10.000.

    Legge in ordine di creazione; ogni 9.000 righe apre una nuova ricerca dall'ultima data letta.
    Le colonne «facoltative» si leggono solo se il db le ha (dalla 0.9: servono ai risultati nella pagina)."""
    schema = chiama("GET", f"data_sources/{ds}")["properties"]
    mancanti = [c for c in colonne if c not in schema]
    if mancanti:
        raise RuntimeError(f"nel db «{nome}» non trovo le colonne: {', '.join(mancanti)}")
    colonne = list(colonne) + [c for c in facoltative if c in schema and c not in colonne]
    # si chiedono solo le colonne utili: con 115 proprietà e le formule sarebbe lentissimo
    ids = "&".join("filter_properties[]=" + urllib.parse.quote(urllib.parse.unquote(schema[c]["id"]), safe="") for c in colonne)
    righe, limite = {}, None
    while True:
        cursore, lette, prima = None, 0, len(righe)
        while True:
            corpo = {"page_size": 100, "sorts": [{"timestamp": "created_time", "direction": verso}]}
            if limite:
                condizione = "on_or_after" if verso == "ascending" else "on_or_before"
                corpo["filter"] = {"timestamp": "created_time", "created_time": {condizione: limite}}
            if cursore:
                corpo["start_cursor"] = cursore
            r = chiama("POST", f"data_sources/{ds}/query?{ids}", corpo)
            if ids and any(c not in p["properties"] for p in r["results"] for c in colonne):
                ids, lette = "", -1        # filtro delle colonne non accettato: si rilegge la pagina intera
                continue
            for p in r["results"]:
                ultima = p["created_time"]
                if not (p.get("archived") or p.get("in_trash")):
                    righe[p["id"]] = dict({c: valore(p["properties"].get(c)) for c in colonne}, _page=p["id"])
            lette = max(lette, 0) + len(r["results"])
            if not r.get("has_more"):
                return list(righe.values())
            if lette >= FINESTRA:
                break
            cursore = r["next_cursor"]
        if limite == ultima and len(righe) == prima:
            raise RuntimeError(f"lettura di «{nome}» bloccata: troppe righe create nello stesso minuto")
        limite = ultima


# ====================================================================== NOMI, NOC, DISCIPLINE
LETTERE = str.maketrans({"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH", "İ": "I", "ı": "I"})
PREFISSO = re.compile(r"^(Mc|Mac|De|Di|Du|La|Le|Van|Von|O['’])[A-ZÀ-Þ]{2,}$")


def pulisci(nome):
    """Toglie emoji, medaglie in apice (²ˣʷᶜ), mano della scherma ([R]) e segni."""
    t = re.sub(r"\[.*?\]", " ", nome or "")
    t = "".join(c if unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo", "Mn") or c in " '’-./" else " " for c in t)
    return " ".join(t.split())


def chiave_nome(nome):
    """«SEO Eun-su» e «Eunsu SEO» -> la stessa chiave: senza accenti, segni e ordine delle parole.

    Nelle coppie non conta nemmeno chi è scritto per primo."""
    t = re.sub(r"[-'’.]", "", pulisci(nome)).upper().translate(LETTERE)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    persone = [" ".join(sorted(re.sub(r"[^A-Z ]", " ", p).split())) for p in t.split("/")]
    return "/".join(sorted(p for p in persone if p))


def chiave_id(v):
    """«61444/66513» e «66513/61444» sono la stessa coppia."""
    return "/".join(sorted(x.strip() for x in (v or "").split("/") if x.strip()))


def pulisci_noc(v):
    """«IBN-IND» -> «IND» (squadre neutrali IBA, scheda 66); i codici IBA senza nazione diventano vuoti."""
    v = (v or "").strip()
    m = re.fullmatch(r"IB[ANP]-([A-Z]{3})", v)
    return m.group(1) if m and m.group(1) != "PRO" else "" if v.startswith(("IBA-", "IBN-", "IBP-")) else v


def noc_compatibili(a, b):
    """Nazioni uguali, oppure una sconosciuta o neutrale, oppure Gran Bretagna e una sua nazione."""
    return (a == b or a in SENZA_NAZIONE or b in SENZA_NAZIONE or (a == "GBR" and b in BRITANNICHE)
            or (b == "GBR" and a in BRITANNICHE))


def e_cognome(p):
    return len(p) > 1 and p != p.lower() and (p == p.upper() or bool(PREFISSO.match(p)))


def nome_athletes(nome, nomecog=False):
    """«ROSSI Mario» -> «Mario ROSSI», il formato di Athletes."""
    parole = " ".join((nome or "").split()).split()
    cognome = [p for p in parole if e_cognome(p)]
    altri = [p for p in parole if not e_cognome(p)]
    if cognome and altri:
        return " ".join(altri + cognome)
    if nomecog and not cognome and len(parole) == 2:     # «Jannik Sinner» -> «Jannik SINNER»
        return f"{parole[0]} {parole[1].upper()}"
    return " ".join(parole)                              # 3 o più parole: non si sa dove inizia il cognome


def codice_noc(v):
    m = re.search(r"([A-Z]{2,3})$", v or "")
    return m.group(1) if m else ""


def norma_disc(d):
    """«🔴Women's 48kg BOX» -> «women48kg»: per ritrovare l'opzione giusta nonostante prefissi e refusi."""
    t = (d or "").replace("’", "'").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\b(men|women)'?s?(?![a-z])", r"\1", t)
    return re.sub(r"[^a-z0-9+.-]", "", re.sub(r"\s(tae|box|iwf)\s*$", "", t))


def disciplina_nuova(sport, d):
    """Nome dell'opzione da creare: 🔴 se non è olimpica; nei pesi anche «IWF», come in Athletes."""
    if (sport, d) in OLIMPICHE_NUOVE:
        return d
    return f"🔴{d} IWF" if sport == "Weightlifting" else f"🔴{d}"


def genere_di(discipline):
    for d in discipline or []:
        m = re.search(r"\b(Women|Men)\b", d)
        if m:
            return m.group(1)
    return ""


# ====================================================================== GLI ATLETI DEGLI AGENTI
SEGNAPOSTO = re.compile(r"(ATHLETE|ATLETA)\s+(UNKNOWN|SCONOSCIUTO)", re.I)   # dalla 0.8: nomi finti delle fonti


def persone_della_riga(a, r):
    """(nome, codice NOC, id, genere, lato) di ogni atleta, o coppia, nella riga di un agente."""
    squadra = a.get("squadra", lambda _: False)(r)
    coppia = a.get("coppia", lambda _: False)(r)
    genere = r.get("Gender") if r.get("Gender") in G else ""     # nelle gare miste il genere non si conosce
    for lato, (c_nome, c_noc, c_id, c_membri) in enumerate(a["chi"], 1):
        noc, ident = pulisci_noc(r.get(c_noc)), (r.get(c_id) or "").strip() if c_id else ""
        testo_nomi = r.get(c_nome) or ""
        if squadra:
            testo_nomi = r.get(c_membri) or ""
            ident = (r.get(a["id_membri"]) or "").strip() if a.get("id_membri") else ident
        if coppia and a.get("secondo"):                  # vela: timoniere e prodiere in due colonne
            testo_nomi = f"{testo_nomi}/{r.get(a['secondo'][0]) or ''}"
            ident = f"{ident}/{(r.get(a['secondo'][1]) or '').strip()}"
        # «O'BRIEN Emma 00:22:11» -> senza il tempo
        nomi = [re.sub(r"\s+(\d[\d:.]*|DNF|DNS|DSQ|LAP)$", "", x.strip()) for x in testo_nomi.split("/")]
        nomi = [n for n in nomi if chiave_nome(n) and not SEGNAPOSTO.fullmatch(n)]
        if not nomi:
            continue
        ids = [x.strip() for x in re.split(r"[/,]", ident) if x.strip()]
        tutti_i_posti = [x.strip() for x in re.split(r"[/,]", ident)]
        if not coppia and len(tutti_i_posti) == len(nomi):
            ids = tutti_i_posti                          # «89788,,94047»: il posto vuoto resta vuoto, gli altri codici restano
        if coppia:
            if len(nomi) == 2:                           # una coppia incompleta non si scrive
                nocs = set(noc.split("/"))
                yield "/".join(nomi), noc if len(nocs) == 1 else "", "/".join(ids) if len(ids) == 2 else "", genere, lato
            continue
        if len(ids) != len(nomi):
            ids = [""] * len(nomi)
        nocs = noc.split("/")
        if len(nocs) != len(nomi):
            nocs = [noc if "/" not in noc else ""] * len(nomi)
        for n, i, c in zip(nomi, ids, nocs):
            yield n, c.strip(), i, genere, lato


def nome_torneo(a, r):
    """Nome del torneo con l'anno («Zagreb Open» -> «Zagreb Open 2026»)."""
    t = " ".join((r.get(a.get("torneo", "Torneo")) or "Torneo senza nome").split())
    anno = (r.get(a.get("data", "Data")) or "")[:4]
    return t if not anno or re.search(r"20\d\d", t) else f"{t} {anno}"


def testo_vittorie(x):
    """«Paris Grand Slam 2026 | Zagreb Grand Prix 2026», dalla più recente. La disciplina si aggiunge tra
    parentesi solo a chi ne ha più di una; nell'equitazione c'è sempre il nome della prova."""
    voci = []
    for (torneo, d, gara), data in x["vittorie"].items():
        breve = "Mixed Relay" if "MixedRelay" in d else re.sub(r"^[^A-Za-z0-9+-]*((Men|Women)'?s?\s+)?", "", d)
        dettagli = [breve] if len(x["disc"]) > 1 and x["sport"] != "Equestrian" and breve else []
        dettagli += [gara] if gara and gara.lower() not in torneo.lower() else []
        voci.append((data, torneo + (f" ({', '.join(dettagli)})" if dettagli else "")))
    return " | ".join(t for _, t in sorted(voci, key=lambda v: (v[0], v[1]), reverse=True))


MESI = "gen feb mar apr mag giu lug ago set ott nov dic".split()


def con_mese(titolo, data):
    """«Coppa del Mondo Wuxi 2026» + «2026-11-14» -> «Coppa del Mondo Wuxi 2026 (nov)»."""
    return f"{titolo} ({MESI[int(data[5:7]) - 1]})" if re.fullmatch(r"\d{4}-\d{2}.*", data or "") else titolo


# ====================================================================== RISULTATI NELLA PAGINA (dalla 0.9)
MEDAGLIE = {1: "🥇 ", 2: "🥈 ", 3: "🥉 "}
TITOLO_RIS = "🏅 Risultati dagli agenti"
FINE_RIS = "— fine dei risultati —"
NOME_CACHE = "athletes2_risultati_cache.json"   # conservato da GitHub tra un lancio e l'altro (actions/cache)


def aggiungi_risultato(x, a, gara_ris, vinta):
    """Mette il pezzo di una riga nella gara giusta dell'atleta: x["ris"][(agente, torneo, disciplina, gara)]."""
    titolo, d, gara, data, pezzo = gara_ris
    g = x["ris"].setdefault((a["nome"], titolo, d, gara), {"data": "", "pezzi": [], "vinta": False,
                                                          "bronzo_semi": bool(a.get("bronzo_semi"))})
    g["data"] = max(g["data"], data[:10])
    g["vinta"] |= vinta
    if pezzo:
        g["pezzi"].append(pezzo)


def unisci_risultati(x, y):
    """Due voci della stessa persona: le loro gare si sommano (la stessa gara una volta sola)."""
    for k, g in y["ris"].items():
        h = x["ris"].setdefault(k, {"data": "", "pezzi": [], "vinta": False, "bronzo_semi": g["bronzo_semi"]})
        h["data"], h["vinta"] = max(h["data"], g["data"]), h["vinta"] or g["vinta"]
        h["pezzi"] += [p for p in g["pezzi"] if p not in h["pezzi"]]


def numero(v):
    return f"{v:g}" if isinstance(v, (int, float)) else str(v)


def testo_esito(g):
    """Risultato di un atleta in una gara, in parole: «🥇 1°», «5°», «eliminato in Quarti di finale», «DNF»."""
    if g["vinta"]:
        return "🥇 1°"
    pezzi = g["pezzi"]
    pos = [p for p in pezzi if p[0] == "pos"]
    inc = [p for p in pezzi if p[0] == "inc"]
    if pos:
        posti = [p[1] for p in pos if isinstance(p[1], (int, float)) and p[1] > 0]
        if posti:
            n = min(posti)
            if any(len(p) > 4 and p[4] == "parziale" for p in pos):
                return f"{numero(n)}° (classifica parziale)"      # equitazione: nessuna medaglia
            return MEDAGLIE.get(n, "") + f"{numero(n)}°"
        fasi = [p[3] for p in pos if p[3] and p[3][1]]
        stati = sorted({p[2] for p in pos if p[2]})
        if fasi:
            fase = max(fasi, key=lambda f: f[0])
            stato = f" ({'/'.join(stati)})" if stati else ""
            return f"eliminato in {fase[1]}" + (f" ({numero(fase[2])}°)" if fase[2] else "") + stato
        return "/".join(stati) or "—"
    if inc:
        if any(len(p) > 3 and p[3] == "squadre" for p in inc):    # Davis, BJK, United Cup: niente medaglie
            if any(t in FINALI and w is False for _, t, w, *_ in inc):
                return "finale persa (gara a squadre)"
            if any(t in FINALI and w for _, t, w, *_ in inc):
                return "finale vinta (gara a squadre)"
            persi = [t for _, t, w, *_ in inc if w is False]
            vinti = [t for _, t, w, *_ in inc if w]
            v, p = len(vinti), len(persi)
            return f"{v} {'vinto' if v == 1 else 'vinti'}, {p} {'perso' if p == 1 else 'persi'} (gara a squadre)"
        inc = [p[:3] for p in inc]
        if any(t in FINALI and w is False for _, t, w in inc):
            return "🥈 2° (finale persa)"
        if any(t in BRONZI and w for _, t, w in inc):
            return "🥉 3°"
        if any(t in BRONZI and w is False for _, t, w in inc):
            return "finale 3° posto persa"
        if any(t in FINALI and w for _, t, w in inc):
            return "finale vinta"                       # es. un singolare della finale di United Cup
        persi = [t for _, t, w in inc if w is False]
        if persi:
            t = max(persi, key=rango_turno)
            if not t:
                return "eliminato"                      # la fonte non dice il turno
            if g["bronzo_semi"] and rango_turno(t) == 6:
                return f"🥉 3° ({t})"
            return f"eliminato in {t}"
        t = max((t for _, t, _ in inc), key=rango_turno)
        if not t:
            return "—"
        return f"{t} vinto" if any(w for *_, w in inc) else str(t)
    return "—"


def righe_risultati(x):
    """Le righe della tabella, dalla gara più recente: (agente, data, gara, disciplina, risultato)."""
    righe = []
    for (agente, titolo, d, gara), g in x["ris"].items():
        breve = "Mixed Relay" if "MixedRelay" in d else re.sub(r"^[^A-Za-z0-9+-]*", "", d or "")
        nome_gara = titolo + (f" · {gara}" if gara and gara.lower() not in titolo.lower() else "")
        data = f"{g['data'][8:10]}/{g['data'][5:7]}/{g['data'][:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", g["data"]) else ""
        righe.append((agente, g["data"], data, nome_gara, breve, testo_esito(g)))
    righe.sort(key=lambda r: (r[1], r[3]), reverse=True)
    return [(r[0], r[2], r[3], r[4], r[5]) for r in righe]


def impronta(righe):
    return hashlib.sha1(json.dumps(righe, ensure_ascii=False).encode()).hexdigest()[:10]


def rt(testo_, grigio=False, corsivo=False):
    pezzo = {"type": "text", "text": {"content": testo_[:1900]}}
    if grigio or corsivo:
        pezzo["annotations"] = {"color": "gray" if grigio else "default", "italic": corsivo}
    return [pezzo]


def blocchi_risultati(x):
    """I blocchi da scrivere nella pagina: titolo, riga con l'impronta, una tabella per agente, riga finale.

    Una tabella ha al massimo 99 righe di dati (+ l'intestazione): oltre si continua in una seconda tabella."""
    righe = righe_risultati(x)
    imp = impronta(righe)
    oggi = dt.date.today().strftime("%d/%m/%Y")
    blocchi = [{"type": "heading_2", "heading_2": {"rich_text": rt(TITOLO_RIS)}},
               {"type": "paragraph", "paragraph": {"rich_text": rt(
                   f"{len(righe)} gare · aggiornato il {oggi} da athletes2.py: questa parte si riscrive da sola, "
                   f"non modificarla · #{imp}", grigio=True, corsivo=True)}}]
    agenti = list(dict.fromkeys(r[0] for r in righe))
    for agente in agenti:
        sue = [r[1:] for r in righe if r[0] == agente]
        if len(agenti) > 1:
            blocchi.append({"type": "heading_3", "heading_3": {"rich_text": rt(agente)}})
        for i in range(0, len(sue), 99):
            celle = [("Data", "Gara", "Disciplina", "Risultato")] + sue[i:i + 99]
            blocchi.append({"type": "table", "table": {"table_width": 4, "has_column_header": True, "has_row_header": False,
                            "children": [{"type": "table_row", "table_row": {"cells": [rt(c or " ") for c in riga]}}
                                         for riga in celle]}})
    blocchi.append({"type": "paragraph", "paragraph": {"rich_text": rt(FINE_RIS, grigio=True)}})
    return blocchi, imp


def raccogli(a, righe):
    """Atleti di un agente: {chiave: dati}. Con il codice federale la chiave è il codice, altrimenti nome + NOC."""
    voci, vincitori, gare = [], defaultdict(set), set()
    if a.get("prepara"):
        a["prepara"](righe)
    for r in sorted(righe, key=lambda r: r.get(a.get("data", "Data")) or ""):      # dalla gara più vecchia
        if not a.get("tieni", lambda _: True)(r):
            continue
        d = a["disc"](r)
        vince = a["vince"](r)                              # lato che con questa riga vince il torneo (0 = nessuno)
        titolo, gara = nome_torneo(a, r), a["gara"](r) if a.get("gara") else ""
        gare.add((titolo, d or "", gara))
        esito = a["esito"](r) if a.get("esito") else None   # dalla 0.9: pezzo del risultato della gara
        for nome, noc, ident, genere, lato in persone_della_riga(a, r):
            if a.get("id_falso") and any(re.fullmatch(a["id_falso"], i) for i in ident.split("/")):
                ident = ""
            pezzo = None
            if esito:              # negli incontri si salva se QUESTO atleta ha vinto l'incontro (None = non si sa)
                pezzo = (("inc", esito[1], (esito[2] == lato) if esito[2] else None) + tuple(esito[3:])
                         if esito[0] == "inc" else esito)
            voci.append((nome, noc, ident, genere, d, r.get("Data di nascita") or "",
                         (titolo, d or "", gara, r.get(a.get("data", "Data")) or "") if vince == lato else None,
                         (titolo, d or "", gara, r.get(a.get("data", "Data")) or "", pezzo)))
            if vince == lato:
                vincitori[titolo, d or "", gara].add((r.get(a["chi"][lato - 1][0]), r.get(a.get("data", "Data")) or ""))
    # Due edizioni con lo stesso nome nello stesso anno (es. «Coppa del Mondo Wuxi 2026» a febbraio e a novembre,
    # stagioni diverse): se le finali vinte distano più di 60 giorni, al nome si aggiunge il mese.
    doppie = set()
    for chiave_gara, chi in vincitori.items():
        date = sorted(x for _, x in chi if re.fullmatch(r"\d{4}-\d{2}-\d{2}", x[:10]))
        if date and (dt.date.fromisoformat(date[-1][:10]) - dt.date.fromisoformat(date[0][:10])).days > 60:
            doppie.add(chiave_gara)
    if doppie:
        voci = [v[:6] + ((con_mese(v[6][0], v[6][3]),) + v[6][1:],) + v[7:] if v[6] and v[6][:3] in doppie else v for v in voci]
        # anche le righe dei risultati: la stessa gara in due edizioni diventa due gare (col mese)
        voci = [v[:7] + ((con_mese(v[7][0], v[7][3]),) + v[7][1:],) if v[7][:3] in doppie else v for v in voci]
    vinte = defaultdict(set)
    for (t, d, g), chi in vincitori.items():
        for nome, data in chi:
            vinte[con_mese(t, data) if (t, d, g) in doppie else t, d, g].add(nome)
    a["gare_vinte"] = len(vinte)
    a["senza_vincitore"] = [f"{t} {d} {g}".strip() for t, d, g in sorted(gare - set(vincitori), key=str)]
    a["piu_vincitori"] = [f"{t} {d} {g}".strip() for (t, d, g), chi in vinte.items() if len(chi) > 1]
    a["stesso_nome"] = [f"{t} {d} {g}".strip() for t, d, g in sorted(doppie, key=str)]
    usa_codice = bool(a["id"]) and a.get("un_codice", True)
    codici = defaultdict(set)              # nome + NOC -> codici visti: serve per le righe senza codice
    nazioni = defaultdict(set)             # nome -> NOC visti: serve per riconoscere i neutrali (AIN)
    for nome, noc, ident, *_ in voci:
        k = chiave_nome(nome)
        nazioni[k].add(noc)
        if ident:
            codici[k, noc].add(chiave_id(ident))
    atleti = {}
    for ordine, (nome, noc, ident, genere, d, nato, vittoria, gara_ris) in enumerate(voci):
        k = chiave_nome(nome)
        if not usa_codice or not ident:
            if noc in NEUTRI:              # neutrale o senza nazione: stessa persona se il nome ha un solo altro NOC
                altri = nazioni[k] - NEUTRI
                if len(altri) == 1 and (noc == "" or altri <= {"RUS", "BLR"}):
                    noc = next(iter(altri))
        if usa_codice and not ident and len(codici[k, noc]) == 1:
            ident = next(iter(codici[k, noc]))
        chiave = ("id", chiave_id(ident)) if usa_codice and ident else ("nome", k, noc, "" if a.get("senza_genere") else genere)
        x = atleti.setdefault(chiave, {"sport": a["sport"], "col_id": a["id"], "id": "", "noc": "", "genere": "",
                                       "disc": set(), "nato": "", "agente": a["nome"],
                                       "chiavi": set(), "nocs": set(), "ids": set(), "vittorie": {}, "ris": {}})
        if vittoria:
            x["vittorie"][vittoria[:3]] = vittoria[3]         # una gara conta una volta anche se ha più righe
        aggiungi_risultato(x, a, gara_ris, bool(vittoria))
        x["nome"] = "/".join(nome_athletes(n, a.get("nomecog")) for n in nome.split("/"))   # vale il più recente
        x["k"], x["coppia"], x["ultimo"] = k, "/" in nome, ordine
        x["chiavi"].add(k)
        x["nocs"].add(noc)
        if ident and a["id"]:
            x["ids"].add(chiave_id(ident))
        x["noc"] = noc if noc not in SENZA_NAZIONE else x["noc"] or noc
        x["id"] = ident if a["id"] and ident else x["id"]
        x["genere"], x["nato"] = genere or x["genere"], nato or x["nato"]
        if d and "?" not in d and "None" not in d:
            x["disc"].add(d)
    # una persona vista solo in gare miste (genere vuoto) si unisce alla sua riga con il genere
    for chiave in [c for c in atleti if c[0] == "nome" and c[3] == ""]:
        con_gen = [c for c in ((*chiave[:3], g) for g in G) if c in atleti]
        if len(con_gen) == 1:
            solo_miste = atleti.pop(chiave)
            atleti[con_gen[0]]["disc"] |= solo_miste["disc"]
            atleti[con_gen[0]]["vittorie"].update(solo_miste["vittorie"])
            unisci_risultati(atleti[con_gen[0]], solo_miste)
    if a["id"] and not usa_codice:
        atleti = unisci_per_codice(atleti)
    if a.get("dopo"):
        atleti = a["dopo"](atleti)
    return unisci_varianti(atleti) if a.get("varianti") else atleti


def unisci_per_codice(atleti):
    """Sport riconosciuti per nome (taekwondo): due voci con lo stesso codice e lo stesso genere sono la stessa
    persona scritta in due modi. Si uniscono; il nome resta quello visto per ultimo."""
    capo = {}                                          # «union-find»: ogni voce punta alla voce che la rappresenta
    def radice(c):
        while capo[c] != c:
            capo[c] = capo[capo[c]]
            c = capo[c]
        return c
    per_codice = {}
    for chiave, x in atleti.items():
        capo[chiave] = chiave
        for i in x["ids"]:
            gia = per_codice.setdefault((x["genere"], i), chiave)
            capo[radice(chiave)] = radice(gia)
    gruppi = defaultdict(list)
    for chiave in atleti:
        gruppi[radice(chiave)].append(chiave)
    for membri in (m for m in gruppi.values() if len(m) > 1):
        membri.sort(key=lambda c: atleti[c]["ultimo"])
        x = atleti[membri[-1]]                         # il più recente tiene nome, nazione e codice
        for c in membri[:-1]:
            y = atleti.pop(c)
            for campo in ("disc", "chiavi", "nocs", "ids"):
                x[campo] |= y[campo]
            x["vittorie"].update(y["vittorie"])
            unisci_risultati(x, y)
            x["nato"] = x["nato"] or y["nato"]
            RIUNITI_PER_CODICE.append(f"{y['nome']} = {x['nome']}")
    return atleti


def contenuto(corte, lunghe):
    """Le parole del nome corto (almeno 2) stanno tutte nel lungo, anche troncate o ridotte all'iniziale
    (regola dell'ELO pugilato, scheda 66): «OKAZAWA Sewonrets Q.» dentro «OKAZAWA Sewonrets Quincy»."""
    if len(corte) < 2 or len(corte) > len(lunghe) or corte == lunghe:
        return False
    usate = set()
    for p in sorted(corte, key=len, reverse=True):
        trovata = next((j for j, q in enumerate(lunghe) if j not in usate and
                        (p == q or (len(p) in (1, *range(4, 40)) and q.startswith(p)))), None)
        if trovata is None:
            return False
        usate.add(trovata)
    return any(len(p) > 1 for p in corte)


def dentro(corta, lunga):
    """Come contenuto(), ma vale anche per le coppie: ogni atleta deve essere uguale o contenuto."""
    c, l = [p.split() for p in corta.split("/")], [p.split() for p in lunga.split("/")]
    if len(c) != len(l) or corta == lunga:
        return False
    return any(all(x == y or contenuto(x, y) for x, y in zip(c, giro)) for giro in (l, l[::-1]))


def unisci_varianti(atleti):
    """Riunisce le righe della stessa persona scritta in modi diversi, nella stessa nazione e genere.

    1) stesso nome (anche con due codici, o con una nazione britannica e un solo altro NOC: NIR e IRL);
    2) stesse lettere con spazi diversi; 3) nome corto contenuto in UNA sola persona dal nome più lungo.
    Le regole 2 e 3 non valgono se le due righe hanno codici diversi."""
    voci = list(atleti.values())
    padre = list(range(len(voci)))

    def trova(i):
        while padre[i] != i:
            i = padre[i]
        return i

    def base(x):
        return "GBR" if x["noc"] in BRITANNICHE else x["noc"]

    def gruppo_ids(i):
        return set().union(*(voci[j]["ids"] for j in range(len(voci)) if trova(j) == i)) if voci[i]["col_id"] else set()

    def unisci(i, j, controlla=True):
        i, j = trova(i), trova(j)
        if i == j:
            return False
        if controlla:
            a, b = gruppo_ids(i), gruppo_ids(j)
            if a and b and not a & b:
                return False
        padre[j] = i
        return True

    stesso_nome, nazioni = defaultdict(list), defaultdict(list)
    for i, x in enumerate(voci):
        stesso_nome[x["genere"], x["k"]].append(i)
        nazioni[x["genere"], base(x)].append(i)
    for indici in stesso_nome.values():
        altri = {voci[i]["noc"] for i in indici} - BRITANNICHE - SENZA_NAZIONE - {"GBR"}
        for n, i in enumerate(indici):
            for j in indici[:n]:
                britannico = len(altri) == 1 and (voci[i]["noc"] in BRITANNICHE or voci[j]["noc"] in BRITANNICHE)
                if base(voci[i]) == base(voci[j]) or britannico:
                    unisci(j, i, controlla=False)
    for (_, noc), indici in nazioni.items():
        if noc in SENZA_NAZIONE:
            continue
        lettere = defaultdict(list)
        for i in indici:
            if len(voci[i]["k"].replace(" ", "")) >= 8:
                lettere["/".join("".join(sorted(p.replace(" ", ""))) for p in voci[i]["k"].split("/"))].append(i)
        for stesse in lettere.values():
            for i in stesse[1:]:
                unisci(stesse[0], i)
        indici = sorted(indici, key=lambda i: (-len(voci[i]["k"].split()), voci[i]["k"]))
        contiene = {i: [j for j in indici if dentro(voci[i]["k"], voci[j]["k"])] for i in indici}
        cambiato = True
        while cambiato:
            cambiato = False
            for i in indici:
                lunghi = {trova(j) for j in contiene[i]} - {trova(i)}
                if len(lunghi) == 1:
                    cambiato |= unisci(next(iter(lunghi)), i)
    gruppi = defaultdict(list)
    for i in range(len(voci)):
        gruppi[trova(i)].append(i)
    risultato, chiavi = {}, list(atleti)
    for radice, indici in gruppi.items():
        # vale il nome più recente, di preferenza con il cognome riconoscibile (non «SUBHAN MAMEDOV»)
        pezzi = sorted((voci[i] for i in indici), key=lambda x: (x["nome"] != x["nome"].upper(), x["ultimo"]))
        x = pezzi[-1]
        for y in pezzi[:-1]:
            for c in ("disc", "chiavi", "nocs", "ids"):
                x[c] |= y[c]
            x["vittorie"].update(y["vittorie"])
            unisci_risultati(x, y)
            x["id"], x["nato"], x["genere"] = x["id"] or y["id"], x["nato"] or y["nato"], x["genere"] or y["genere"]
        non_britannici = sorted(x["nocs"] - BRITANNICHE - SENZA_NAZIONE)
        if x["noc"] in BRITANNICHE | SENZA_NAZIONE and len(non_britannici) == 1 and non_britannici[0] != "GBR":
            x["noc"] = non_britannici[0]
        risultato[chiavi[radice]] = x
    return risultato


def unisci_agenti(elenco):
    """Stesso sport, agenti diversi (BMX e MTB): stesso nome, NOC e genere = stessa persona."""
    tutti, fusi = {}, 0
    for atleti in elenco:
        for c, x in atleti.items():
            chiave = (x["sport"], x["col_id"] or "", *c)
            if chiave in tutti:
                y = tutti[chiave]
                for c in ("disc", "chiavi", "nocs", "ids"):
                    y[c] |= x[c]
                y["vittorie"].update(x["vittorie"])
                unisci_risultati(y, x)
                y["nato"] = y["nato"] or x["nato"]
                fusi += 1
            else:
                tutti[chiave] = x
    return list(tutti.values()), fusi


# ====================================================================== DATA DI NASCITA ED ELO DA ATHLETES
def stesso_sport(sport):
    if sport.startswith("Cycling"):
        return ("Cycling", "Cycling Track")
    return ("Rowing", "Rowing Coastal") if sport.startswith("Rowing") else (sport,)


def compatibile(x, r):
    """La riga r di Athletes può essere l'atleta x? Confronta nazione, genere e codice, non il nome."""
    if not any(noc_compatibili(r["_noc"], n) for n in x["nocs"]) or (r["_gen"] and x["genere"] and r["_gen"] != x["genere"]):
        return False
    codice = chiave_id(r.get(x["col_id"])) if x["col_id"] else ""
    return not (codice and x["ids"] and codice not in x["ids"])      # ha già il codice di un altro


def somiglia(a, b):
    """«Won Ho KIM» = «Wonho KIM»; «Ayoub GHADFA DRISSI» sta dentro «Ayoub GHADFA DRISSI EL AISSAOUI»."""
    if a.count("/") != b.count("/"):
        return False
    if sorted(a.replace(" ", "")) == sorted(b.replace(" ", "")):
        return True
    return dentro(a, b) or dentro(b, a)


def abbina(atleti, righe):
    """Cerca per ogni atleta le sue righe di Athletes: x["righe_a"] e x["come"]. Restituisce quante per tipo.

    1) codice federale; 2) stesso nome, nazione e genere; 3) nome quasi uguale, un solo candidato."""
    per_id, per_nome = defaultdict(list), defaultdict(list)
    for r in righe:
        r["_noc"], r["_gen"], r["_k"] = codice_noc(r["NOC"]), genere_di(r["Disciplina"]), chiave_nome(r["Cognome e Nome"])
        for c in COLONNE_ID:
            if r.get(c):
                per_id[c, chiave_id(r[c])].append(r)
        per_nome[r["Sport"], r["_k"]].append(r)
    prese = set()
    for x in atleti:
        x["righe_a"] = [r for i in sorted(x["ids"]) for r in per_id.get((x["col_id"], i), [])]
        x["come"] = "codice"
        prese |= {r["_page"] for r in x["righe_a"]}
    da_nome = defaultdict(list)
    for x in atleti:
        if not x["righe_a"]:
            x["come"] = "nome"
            x["righe_a"] = [r for s in stesso_sport(x["sport"]) for k in sorted(x["chiavi"]) for r in per_nome.get((s, k), [])
                            if r["_page"] not in prese and compatibile(x, r)]
            precise = [r for r in x["righe_a"] if r["_noc"] in x["nocs"]]
            x["righe_a"] = precise or x["righe_a"]
            for r in x["righe_a"]:
                da_nome[r["_page"]].append(x)
    # una riga di Athletes trovata per nome da due atleti diversi: non si sa di chi è
    for pagina, xx in da_nome.items():
        if len(xx) > 1:
            for x in xx:
                x["righe_a"], x["come"] = [], "dubbio"
        prese.add(pagina)
    # nomi quasi uguali: solo per le righe rimaste libere, con nazione uguale e un solo candidato per parte
    liberi = defaultdict(list)
    for x in atleti:
        if not x["righe_a"] and x["come"] == "nome":
            for s in stesso_sport(x["sport"]):
                for n in x["nocs"] - {""}:
                    liberi[s, n].append(x)
    coppie = [(x, r) for r in righe if r["_page"] not in prese and r["_noc"] and r["_k"]
              for x in liberi.get((r["Sport"], r["_noc"]), []) if any(somiglia(k, r["_k"]) for k in x["chiavi"]) and compatibile(x, r)]
    volte_x, volte_r = Counter(id(x) for x, _ in coppie), Counter(r["_page"] for _, r in coppie)
    for x, r in coppie:
        if volte_x[id(x)] == 1 and volte_r[r["_page"]] == 1:
            x["righe_a"], x["come"] = [r], "simile"
    for x in atleti:
        if not x["righe_a"] and x["come"] != "dubbio":
            x["come"] = "assente"


def copia_da_athletes(x):
    """Data di nascita (solo singoli) ed ELO dalle righe di Athletes trovate."""
    x["dob"], x["dob_da"], x["elo"] = "", x["come"], {}
    date = {r["DOB"] for r in x["righe_a"] if r["DOB"]}
    if len(date) > 1:                      # due persone diverse con lo stesso nome: non si copia nulla
        x["dob_da"] = "dubbio"
        x["righe_a"] = []
        return
    if x["coppia"]:
        x["dob_da"] = "coppia"
    elif date:
        x["dob"] = next(iter(date))
    elif x["nato"]:
        x["dob"], x["dob_da"] = x["nato"], "agente"
    elif x["righe_a"]:
        x["dob_da"] = "vuota"
    for c in COLONNE_ELO:
        valori = {r[c] for r in x["righe_a"] if r.get(c) is not None}
        if len(valori) == 1:
            x["elo"][c] = next(iter(valori))


# ====================================================================== SCRITTURA IN ATHLETES 2
def testo(s):
    """Un testo di Notion ha al massimo 2.000 caratteri per pezzo: quelli lunghi si dividono."""
    return [{"text": {"content": s[i:i + 1900]}} for i in range(0, len(s), 1900)][:90]


def proprieta_nuove(x):
    p = {"Cognome e Nome": {"title": testo(x["nome"])}, "Sport": {"select": {"name": x["sport"]}}}
    if x["noc_val"]:
        p["NOC"] = {"select": {"name": x["noc_val"]}}
    if x["disc_val"]:
        p["Disciplina"] = {"multi_select": [{"name": d} for d in x["disc_val"]]}
    if x["dob"]:
        p["DOB"] = {"date": {"start": x["dob"]}}
    if x["id"]:
        p[x["col_id"]] = {"rich_text": testo(x["id"])}
    for c, v in x["elo"].items():
        p[c] = {"number": v}
    if x["vittorie"]:
        p[WINS] = {"rich_text": testo(testo_vittorie(x))}
        p[N_WINS] = {"number": len(x["vittorie"])}
    return p


def proprieta_mancanti(x, riga):
    """Per un atleta già presente: solo celle vuote, discipline nuove, ELO e vittorie cambiati."""
    p = proprieta_nuove(x)
    p.pop("Cognome e Nome")
    p.pop("Sport")
    for c in ("NOC", "DOB", x["col_id"]):
        if c and riga.get(c):
            p.pop(c, None)
    for c in x["elo"]:
        if riga.get(c) == x["elo"][c]:
            p.pop(c)
    gia_vinte = riga.get(N_WINS) or 0
    if len(x["vittorie"]) < gia_vinte:
        # una lettura può saltare qualche riga (README, regola 12): le vittorie già scritte non si tolgono
        VITTORIE_IN_MENO.append(f"{x['nome']} ({gia_vinte} -> {len(x['vittorie'])})")
    if len(x["vittorie"]) < gia_vinte or riga.get(WINS) == testo_vittorie(x):
        p.pop(WINS, None)
    if len(x["vittorie"]) <= gia_vinte:
        p.pop(N_WINS, None)
    gia = riga["Disciplina"] or []
    nuove = [d for d in x["disc_val"] if d not in gia]
    p.pop("Disciplina", None)
    if nuove:
        p["Disciplina"] = {"multi_select": [{"name": d} for d in gia + nuove]}
    return p


def confronta(atleti, esistenti):
    """Divide gli atleti in da creare e da completare, confrontandoli con le righe di Athletes 2."""
    per_id, per_nome = {}, defaultdict(list)
    for r in esistenti:
        for c in COLONNE_ID:
            if r.get(c):
                per_id[r["Sport"], c, chiave_id(r[c])] = r
        per_nome[r["Sport"], chiave_nome(r["Cognome e Nome"])].append(r)
    trovate, usate = {}, set()
    for n, x in enumerate(atleti):
        riga = next((per_id[x["sport"], x["col_id"], i] for i in [chiave_id(x["id"]), *sorted(x["ids"])]
                     if (x["sport"], x["col_id"], i) in per_id), None) if x["id"] else None
        if riga and riga["_page"] not in usate:
            trovate[n] = riga
            usate.add(riga["_page"])
    # poi per nome: prima con la nazione identica, poi se una delle due è vuota (es. NOC compilato più tardi)
    for preciso in (True, False):
        for n, x in enumerate(atleti):
            if n in trovate:
                continue
            candidate = []
            for r in (r for k in sorted(x["chiavi"]) for r in per_nome.get((x["sport"], k), [])):
                gen, a, b = genere_di(r["Disciplina"]), codice_noc(r["NOC"]), codice_noc(x["noc_val"])
                if r["_page"] in usate or (a != b and a not in x["nocs"] - {""} if preciso else bool(a and b)):
                    continue
                if gen and x["genere"] and gen != x["genere"]:
                    continue
                if x["id"] and r.get(x["col_id"]) and chiave_id(r[x["col_id"]]) not in x["ids"] \
                        and x["sport"] != "Taekwondo":
                    continue               # stesso nome ma codice diverso: è un'altra persona
                candidate.append(r)
            if candidate and (preciso or len(candidate) == 1):
                trovate[n] = candidate[0]
                usate.add(candidate[0]["_page"])
    for n, r in trovate.items():
        atleti[n]["_pagina"] = r["_page"]          # dalla 0.9: pagina in cui scrivere i risultati
    crea = [x for n, x in enumerate(atleti) if n not in trovate]
    completa = [(r["_page"], p) for n, r in sorted(trovate.items()) if (p := proprieta_mancanti(atleti[n], r))]
    return crea, completa


def scrivi_tutto(crea, completa):
    esiti, errori, conta = Counter(), [], threading.Lock()

    def lavora(voce):
        if minuti() > TEMPO_MAX_MINUTI:
            esiti["rimandate"] += 1
            return
        tipo, *resto = voce
        try:
            if tipo == "crea":
                nuova = chiama("POST", "pages", {"parent": {"type": "data_source_id", "data_source_id": DS_ATHLETES2},
                                                 "properties": proprieta_nuove(resto[0])})
                if nuova.get("id"):                            # dalla 0.9: qui andranno i risultati
                    resto[0]["_pagina"] = nuova["id"]
                    PAGINE_SCRIVIBILI.add(nuova["id"])
                    NUOVE_PAGINE.add(nuova["id"])
            else:
                chiama("PATCH", f"pages/{resto[0]}", {"properties": resto[1]})
            with conta:
                esiti[tipo] += 1
                fatte = esiti["crea"] + esiti["completa"]
            if fatte % 500 == 0:
                log(f"  {fatte} righe scritte · {minuti():.0f} minuti")
        except RuntimeError as e:
            errori.append(str(e))

    # le prime righe che portano un'opzione nuova (sport, NOC, disciplina) si scrivono una alla volta:
    # in parallelo Notion potrebbe creare due volte la stessa opzione
    viste, prime, altre = set(), [], []
    for x in crea:
        opzioni = {("noc", x["noc_val"]), *(("disc", d) for d in x["disc_val"])}
        (altre if opzioni <= viste else prime).append(x)
        viste |= opzioni
    for x in prime:
        lavora(("crea", x))
    with ThreadPoolExecutor(OPERAI) as gruppo:
        for f in [gruppo.submit(lavora, v) for v in [("crea", x) for x in altre] + [("completa", *c) for c in completa]]:
            f.result()
    log(f"Create: {esiti['crea']} · completate: {esiti['completa']} · rimandate al prossimo lancio: {esiti['rimandate']}"
        f" · errori: {len(errori)}")
    for e, n in Counter(errori).most_common(10):
        log(f"  {n} × {e}")
    if esiti["rimandate"] or errori:
        log("RILANCIA lo script tra qualche minuto: riprende dagli atleti che mancano.")
    return not errori


# ====================================================================== SCRITTURA DEI RISULTATI (dalla 0.9)
def testo_blocco(b):
    return "".join(x.get("plain_text", "") for x in (b.get(b["type"]) or {}).get("rich_text", []))


def sezioni_esistenti(pagina):
    """Legge il corpo della pagina e trova la sezione dei risultati (anche più di una, dopo un lancio interrotto).

    Restituisce gli id dei blocchi della sezione e le impronte trovate. Sono «nostri» solo il titolo
    «🏅 Risultati dagli agenti» e i paragrafi, sottotitoli e tabelle che lo seguono fino alla riga finale."""
    blocchi, cursore = [], None
    while True:
        r = chiama("GET", f"blocks/{pagina}/children?page_size=100" + (f"&start_cursor={cursore}" if cursore else ""))
        blocchi += r["results"]
        if not r.get("has_more"):
            break
        cursore = r["next_cursor"]
    nostri, impronte, dentro_ = [], [], False
    for b in blocchi:
        t, testo_ = b["type"], testo_blocco(b)
        if t == "heading_2" and testo_.strip() == TITOLO_RIS:
            dentro_ = True
            nostri.append(b["id"])
            continue
        if not dentro_:
            continue
        if t == "paragraph" and testo_.strip() == FINE_RIS:
            nostri.append(b["id"])
            dentro_ = False
        elif t in ("paragraph", "heading_3", "table"):
            nostri.append(b["id"])
            if t == "paragraph" and "#" in testo_:
                impronte.append(testo_.rsplit("#", 1)[1].strip())
        else:
            dentro_ = False                    # un blocco scritto da Gualtiero: la sezione finisce qui
    return nostri, impronte


def a_pezzi(blocchi):
    """Divide i blocchi in gruppi da spedire: al massimo 100 blocchi principali e 600 in tutto per chiamata."""
    gruppi, gruppo, quanti = [], [], 0
    for b in blocchi:
        n = 1 + len(b.get("table", {}).get("children", []))
        if gruppo and (len(gruppo) == 100 or quanti + n > 600):
            gruppi.append(gruppo)
            gruppo, quanti = [], 0
        gruppo.append(b)
        quanti += n
    return gruppi + ([gruppo] if gruppo else [])


def carica_cache():
    """Impronte delle tabelle già scritte: {pagina: impronta}. Con RICONTROLLA=true si ignora e si rilegge tutto."""
    if os.getenv("RICONTROLLA", "").strip().lower() == "true":
        return {}
    try:
        return json.loads((CARTELLA / NOME_CACHE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def salva_cache(cache):
    (CARTELLA / NOME_CACHE).write_text(json.dumps(cache, ensure_ascii=False, sort_keys=True), encoding="utf-8")


def scrivi_risultati(atleti, cache):
    """Scrive (o riscrive) la tabella dei risultati nelle pagine che sono cambiate."""
    da_fare = [x for x in atleti if x.get("_pagina") and x["ris"]]
    esiti, errori, conta = Counter(), [], threading.Lock()

    def lavora(x):
        if minuti() > TEMPO_MAX_MINUTI:
            esiti["rimandate"] += 1
            return
        pagina = x["_pagina"]
        try:
            blocchi, imp = blocchi_risultati(x)
            if cache.get(pagina) == imp:
                esiti["uguali"] += 1
                return
            vecchi = []
            if pagina not in NUOVE_PAGINE:
                vecchi, impronte = sezioni_esistenti(pagina)
                if impronte == [imp] and len(vecchi) >= 3:      # già giusta (la cache era stata persa)
                    with conta:
                        cache[pagina] = imp
                    esiti["uguali"] += 1
                    return
            with conta:
                BLOCCHI_NOSTRI.update(vecchi)
            for b in vecchi:
                try:
                    chiama("DELETE", f"blocks/{b}")
                except RuntimeError as e:
                    if "non trova" not in str(e):     # già cancellato a mano: va bene
                        raise
            for gruppo in a_pezzi(blocchi):
                chiama("PATCH", f"blocks/{pagina}/children", {"children": gruppo})
            with conta:
                cache[pagina] = imp
                esiti["riscritte" if vecchi else "scritte"] += 1
                fatte = esiti["riscritte"] + esiti["scritte"]
                if fatte % 1000 == 0:
                    salva_cache(cache)
                    log(f"  {fatte} pagine con i risultati · {minuti():.0f} minuti")
        except RuntimeError as e:
            errori.append(str(e)[:200])

    log(f"\nRISULTATI NELLE PAGINE: {len(da_fare)} atleti con almeno una gara")
    with ThreadPoolExecutor(OPERAI) as gruppo:
        for f in [gruppo.submit(lavora, x) for x in da_fare]:
            f.result()
    salva_cache(cache)
    log(f"Pagine scritte: {esiti['scritte']} · riscritte (risultati cambiati): {esiti['riscritte']} · già giuste: "
        f"{esiti['uguali']} · rimandate al prossimo lancio: {esiti['rimandate']} · errori: {len(errori)}")
    for e, n in Counter(errori).most_common(10):
        log(f"  {n} × {e}")
    if esiti["rimandate"]:
        log("RILANCIA lo script: riprende dalle pagine che mancano (quelle già scritte non si riscrivono).")
    return not errori


def esempio_risultati(atleti, quanti=40):
    """File di controllo per la «Solo prova»: le tabelle che verrebbero scritte per alcuni atleti."""
    scelti = sorted((x for x in atleti if x["ris"]), key=lambda x: (x["noc"] != "ITA", -len(x["ris"])))[:quanti // 2]
    per_sport = {}
    for x in sorted(atleti, key=lambda x: -len(x["ris"])):
        if x["ris"] and x["sport"] not in per_sport:
            per_sport[x["sport"]] = x
    righe = []
    for x in scelti + [x for x in per_sport.values() if x not in scelti]:
        righe.append(f"\n=== {x['nome']} · {x['sport']} · {x['noc']} · {len(x['ris'])} gare")
        for agente, data, gara, disc, esito in righe_risultati(x):
            righe.append(f"  {data:<10}  {gara[:60]:<60}  {disc[:28]:<28}  {esito}   [{agente}]")
    (CARTELLA / "athletes2_risultati_esempio.txt").write_text("\n".join(righe), encoding="utf-8")


# ====================================================================== PROGRAMMA
def main():
    if not os.environ.get("NOTION_TOKEN", "").strip():
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    prova = os.getenv("DRY_RUN", "true").strip().lower() != "false"
    scelto = (os.getenv("SPORT") or "tutti").strip()
    sport_scelti = {a["sport"] for a in AGENTI} if scelto.lower() == "tutti" else {scelto}
    agenti = [a for a in AGENTI if a["sport"] in sport_scelti]
    if not agenti:
        sys.exit(f"ERRORE: sport sconosciuto: {scelto}")
    log(f"ATHLETES 2 · versione 0.10 · sport: {scelto} · " + ("SOLO PROVA (non scrivo)" if prova else "LANCIO VERO"))

    tipi = {c: p["type"] for c, p in chiama("GET", f"data_sources/{DS_ATHLETES2}")["properties"].items()}
    if (tipi.get(WINS), tipi.get(N_WINS)) != ("rich_text", "number"):
        sys.exit(f"ERRORE: in Athletes 2 servono le colonne «{WINS}» (testo) e «{N_WINS}» (numero).")

    # 1. Athletes 2, letto nei due versi: una riga nascosta in una lettura compare nell'altra (README, regola 12)
    colonne2 = ["Cognome e Nome", "Sport", "NOC", "Disciplina", "DOB"] + COLONNE_ID + COLONNE_ELO
    esistenti = {r["_page"]: r for verso in ("ascending", "descending")
                 for r in leggi(DS_ATHLETES2, colonne2 + [WINS, N_WINS], "Athletes 2", verso)}
    PAGINE_SCRIVIBILI.update(esistenti)
    log(f"Righe già presenti in Athletes 2: {len(esistenti)}")

    # 2. Athletes, sola lettura
    schema = chiama("GET", f"data_sources/{DS_ATHLETES}")["properties"]
    noc_opz = {codice_noc(o["name"]): o["name"] for o in schema["NOC"]["select"]["options"]}
    disc_opz = {o["name"] for o in schema["Disciplina"]["multi_select"]["options"]}
    try:
        nations = chiama("GET", f"data_sources/{DS_NATIONS}")["properties"]["NOC"]["select"]["options"]
        for o in nations:
            noc_opz.setdefault(codice_noc(o["name"]), o["name"])
    except RuntimeError:
        log("AVVISO: non leggo il db Nations; uso solo i NOC di Athletes.")
    righe_a = leggi(DS_ATHLETES, colonne2, "Athletes")
    log(f"Righe lette in Athletes (sola lettura): {len(righe_a)}")
    usate = defaultdict(Counter)           # opzioni di Disciplina usate davvero in ogni sport
    for r in righe_a:
        for d in r["Disciplina"] or []:
            usate[r["Sport"], norma_disc(d)][d] += 1

    # 3. Gli agenti
    log("\nATLETI TROVATI NEI RISULTATI")
    elenco, saltati, gia_letti = [], [], {}
    for a in agenti:
        colonne = {c for voce in a["chi"] for c in voce if c} | set(a.get("altre", [])) | {a.get("data", "Data"), a.get("torneo", "Torneo")}
        colonne |= ({a["id_membri"]} if a.get("id_membri") else set()) | (set() if a.get("senza_genere") else {"Gender"})
        try:
            facolt = tuple(sorted(set(a.get("facolt", [])) - colonne))
            chiave_lettura = (a["ds"], tuple(sorted(colonne)), facolt)  # canottaggio: un db per due sport, letto una volta
            if chiave_lettura not in gia_letti:
                gia_letti[chiave_lettura] = leggi(a["ds"], sorted(colonne), f"Agente {a['nome']}", facoltative=facolt)
            righe = [dict(x) for x in gia_letti[chiave_lettura]]
        except RuntimeError as e:
            saltati.append(a["nome"])
            log(f"  {a['nome']:<16} SALTATO: {e}")
            continue
        atleti = raccogli(a, righe)
        elenco.append(atleti)
        tenute = sum(1 for x in righe if a.get("tieni", lambda _: True)(x))
        log(f"  {a['nome']:<16} {tenute:>6} righe -> {len(atleti):>5} atleti")
    atleti, fusi = unisci_agenti(elenco)
    log("\nVITTORIE (gare con un vincitore · righe di atleti con almeno una vittoria)")
    for a, gruppo in zip([a for a in agenti if a["nome"] not in saltati], elenco):
        con = sum(1 for x in gruppo.values() if x["vittorie"])
        log(f"  {a['nome']:<16} {a['gare_vinte']:>5} · {con:>5}")
        for scritta, casi in (("con più vincitori", a["piu_vincitori"]), ("senza vincitore nei dati", a["senza_vincitore"]),
                              ("due edizioni con lo stesso nome (aggiunto il mese)", a["stesso_nome"])):
            if casi:
                log(f"      {scritta}: {len(casi)} (es. {'; '.join(casi[:3])})")
    log(f"Atleti in tutto: {len(atleti)} (riuniti tra agenti diversi: {fusi})")

    # 4. NOC con la bandiera, Disciplina esatta, data di nascita ed ELO
    abbina(atleti, righe_a)
    senza_noc, disc_create, dob = Counter(), Counter(), defaultdict(Counter)
    for x in atleti:
        x["noc_val"] = noc_opz.get(x["noc"], "")
        if not x["noc_val"]:
            senza_noc[x["noc"] or "(vuoto)"] += 1
        valori = set()
        for d in x["disc"]:
            nello_sport = usate.get((x["sport"], norma_disc(d)))
            v = d if d in disc_opz and not nello_sport else nello_sport.most_common(1)[0][0] if nello_sport else None
            if not v:
                v = disciplina_nuova(x["sport"], d)
                disc_create[f"{x['sport']}: {v}"] += 1
            valori.add(v)
        x["disc_val"] = sorted(valori)
        copia_da_athletes(x)
        dob[x["sport"]]["Athletes" if x["dob"] and x["dob_da"] != "agente" else x["dob_da"]] += 1
    log("\nDATA DI NASCITA (da Athletes · dall'agente · non trovata · casi dubbi · coppie, senza data)")
    for s, c in sorted(dob.items()):
        log(f"  {s:<18} {c['Athletes']:>5} · {c['agente']:>4} · {c['assente'] + c['vuota']:>5} · {c['dubbio']:>3} · {c['coppia']:>4}")

    log("\nELO (copiati in Athletes 2 · presenti in Athletes)")
    copiate = {(r["_page"], c) for x in atleti for c in x["elo"] for r in x["righe_a"]}
    mancanti = []
    for c in COLONNE_ELO:
        con_elo = [r for r in righe_a if r.get(c) is not None and r["Sport"] in sport_scelti]
        fuori = [r for r in con_elo if (r["_page"], c) not in copiate]
        mancanti += [[r["Cognome e Nome"], r["Sport"], r["NOC"] or "", c, r[c], f"https://app.notion.com/p/{r['_page'].replace('-', '')}"]
                     for r in fuori]
        if con_elo:
            log(f"  {c:<14} {len(con_elo) - len(fuori):>5} · {len(con_elo):>5}")
    log(f"  ELO rimasti fuori: {len(mancanti)} (elenco in athletes2_elo_mancanti.csv)")
    with open(CARTELLA / "athletes2_elo_mancanti.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerows([["Nome in Athletes", "Sport", "NOC", "Colonna", "ELO", "Pagina"]] + mancanti)
    if senza_noc:
        log("\nNOC senza opzione (cella vuota): " + ", ".join(f"{k} {n}" for k, n in senza_noc.most_common()))
    if disc_create:
        log("\nDISCIPLINE NUOVE, create solo in Athletes 2: " + " · ".join(f"{k} ({n})" for k, n in disc_create.most_common()))

    with open(CARTELLA / "athletes2_elenco.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Nome", "Sport", "NOC", "Disciplina", "DOB", "Trovato in Athletes per", "Colonna del codice", "Codice", "ELO", "N. vittorie", "Vittorie"])
        for x in sorted(atleti, key=lambda x: (x["sport"], x["nome"])):
            w.writerow([x["nome"], x["sport"], x["noc_val"] or x["noc"], " / ".join(x["disc_val"]), x["dob"], x["dob_da"],
                        x["col_id"] or "", x["id"], " · ".join(f"{c} {v:g}" for c, v in x["elo"].items()),
                        len(x["vittorie"]), testo_vittorie(x)])

    # 5. Confronto e scrittura
    crea, completa = confronta(atleti, [r for r in esistenti.values() if r["Sport"] in sport_scelti])
    log(f"\nDa creare in Athletes 2: {len(crea)} · da completare: {len(completa)} · "
        f"tempo stimato: {(len(crea) + len(completa)) * INTERVALLO / 60:.0f} minuti")
    if RIUNITI_PER_CODICE:
        log(f"Taekwondo, stessa persona scritta in modi diversi (stesso ID WT), unita: {len(RIUNITI_PER_CODICE)} (es. "
            + "; ".join(RIUNITI_PER_CODICE[:5]) + ")")
    if VITTORIE_IN_MENO:
        log(f"Vittorie già scritte e non ritrovate in questo lancio (restano come sono): {len(VITTORIE_IN_MENO)} (es. "
            + "; ".join(VITTORIE_IN_MENO[:5]) + ")")
    # dalla 0.9: risultati nella pagina
    con_risultati = os.getenv("RISULTATI", "true").strip().lower() != "false"
    cache = carica_cache()
    if con_risultati:
        esempio_risultati(atleti)
        gare = sum(len(x["ris"]) for x in atleti)
        da_scrivere = [x for x in atleti if x["ris"] and cache.get(x.get("_pagina")) != impronta(righe_risultati(x))]
        log(f"Risultati nelle pagine: {gare} righe per {sum(1 for x in atleti if x['ris'])} atleti · pagine da scrivere o "
            f"controllare: {len(da_scrivere)} (cache: {len(cache)} pagine già scritte) · tempo stimato: "
            f"{len(da_scrivere) * 2 * INTERVALLO / 60:.0f} minuti · esempio in athletes2_risultati_esempio.txt")
    if prova:
        log("Prova terminata: in Notion non è stato scritto nulla.")
        return 0
    if os.getenv("AUTOMATICO", "").lower() == "true" and len(crea) > MAX_NUOVI_AUTOMATICO:
        log(f"LANCIO AUTOMATICO FERMATO: più di {MAX_NUOVI_AUTOMATICO} righe nuove. Il primo carico si fa a mano "
            "(Run workflow senza «Solo prova»). In Notion non è stato scritto nulla.")
        return 0
    riuscito = scrivi_tutto(crea, completa)
    if con_risultati and not saltati:     # con un agente saltato le tabelle sarebbero incomplete: si aspetta
        riuscito = scrivi_risultati(atleti, cache) and riuscito
    elif saltati:
        log("Risultati nelle pagine NON scritti: un agente non è stato letto.")
    return 0 if riuscito and not saltati else 1


if __name__ == "__main__":
    codice = 1
    try:
        codice = main()
    except SystemExit as e:
        codice = e.code if isinstance(e.code, int) else 1
        if not isinstance(e.code, int):
            log(str(e.code))
    except Exception:
        import traceback
        log(traceback.format_exc())
    finally:
        log(f"\nDurata: {minuti():.1f} minuti")
        (CARTELLA / "rapporto_athletes2.txt").write_text("\n".join(_log) + "\n", encoding="utf-8")
    sys.exit(codice)
