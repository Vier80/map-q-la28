#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELO Tennis · singolare ATP e WTA (schede 82 e 83) – repo map-q-la28            versione 0.3 (17/12/2026)

CHE COSA FA
  1. Legge da Notion gli incontri del circuito scelto (CIRCUITO=ATP oppure WTA).
  2. Calcola per ogni giocatore un ELO GENERALE e tre ELO per SUPERFICIE (cemento, terra, erba).
  3. Misura quanto bene l'ELO prevede i vincitori e lo confronta con la sola classifica ATP/WTA.
  4. Cerca ogni giocatore nel db Athletes e prepara tre elenchi: abbinati, da creare, incerti.
  5. SOLO nel lancio vero (DRY_RUN=false) scrive in Athletes l'ELO generale e il codice del giocatore.
     Gli ELO per superficie non vanno in Athletes: serviranno alla pagina HTML.

LE REGOLE (decise con Gualtiero il 17/12/2026)
  - Probabilità attesa: E = 1 / (1 + 10^((ELO avversario - ELO mio) / 400)).
  - Partenza dalla classifica: n. 100 = 1500, n. 1 = circa 1924, n. 1000 = circa 1288.
  - Dopo ogni incontro: ELO nuovo = ELO vecchio + K × peso del torneo × (risultato - probabilità attesa),
    con K = 24; risultato = 1 se vince, 0 se perde.
  - NESSUN margine di vittoria: 6-0 6-0 vale quanto 7-6 7-6.
  - Walkover esclusi; ritiri e squalifiche contano solo se è finito almeno un set.
  - Inattività: 6 mesi senza effetto, poi il rating si avvicina a 1500 del 2% al mese.

SICUREZZA (README, regola 10): nessuna operazione elimina dati in Athletes. Si scrivono solo le due colonne
del circuito; il codice del giocatore solo se la cella è vuota.

NOVITÀ DELLA 0.3
  - Notion risponde a caso da una di due copie del database, e a ognuna mancano 2 righe (visto il 17/12/2026).
    Il database si legge quindi da 4 a 12 volte, con una pausa, finché si vedono tutti gli incontri attesi.
    Se alla fine ne mancano, il lancio vero si ferma PRIMA di scrivere in Athletes.

USO
  NOTION_TOKEN=... CIRCUITO=ATP DRY_RUN=true  python elo_tennis.py     solo prova (predefinito)
  python elo_tennis.py --da-raw dati.json                              collaudo con dati salvati, senza Notion
Non servono librerie da installare.
"""
import argparse
import csv
import datetime as dt
import difflib
import json
import math
import os
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
AVVIO = time.monotonic()
NOTION_VERSION = "2025-09-03"
PAUSA_NOTION = 0.35
LETTURE_MIN, LETTURE_MAX = 4, 12   # quante volte si legge il database
PAUSA_LETTURE = 15             # secondi tra una lettura e l'altra
LIMITE_NOTION = 10000          # una ricerca dell'API Notion dà al massimo 10.000 righe (README, regola 11)
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"

# ====================================================================== I DUE CIRCUITI
CIRCUITI = {
    "ATP": {
        "ds": "438f48c9-aad9-8161-9f43-000b9b1462dd", "db": "Agente Tennis ATP",
        "col_id": "ID ATP", "a_id": "ID ATP", "a_elo": "ELO ATP",       # colonne del db e di Athletes
        "disciplina": "🎾Men's Singles", "pendenza": 92,
        "minimo": 8028,        # incontri presenti nel db il 16/12/2026: leggerne meno vuol dire che Notion ne nasconde
        "senza": 1500,         # chi non ha mai una classifica parte come il n. 1500 (circa 1250)
        "pesi": {"Grande Slam": 1.30, "ATP Finals": 1.20, "Masters 1000": 1.15, "ATP 500": 1.00, "ATP 250": 0.90,
                 "Davis Cup Finals": 1.00, "Davis Cup Qualifiers 1st Round": 0.90,
                 "Davis Cup Qualifiers 2nd Round": 0.90, "United Cup": 0.90},
    },
    "WTA": {
        "ds": "438f48c9-aad9-8115-8dff-000b31ede64b", "db": "Agente Tennis WTA",
        # ID TML è il codice di TennisMyLife, non quello ufficiale della WTA
        "col_id": "ID TML", "a_id": "ID TML", "a_elo": "ELO WTA",
        "disciplina": "🎾Women's Singles", "pendenza": 92,
        "minimo": 7959,
        # nel db WTA la classifica manca in TUTTE le qualificazioni: chi gioca solo quelle parte come il n. 350
        # (circa 1385), la posizione tipica di chi nell'ATP gioca solo le qualificazioni (mediana 2025: 364)
        "senza": 350,
        "pesi": {"Grande Slam": 1.30, "WTA Finals": 1.20, "WTA 1000": 1.15, "WTA 500": 1.00, "WTA 250": 0.90,
                 "BJK Cup Finals": 1.00, "BJK Cup Qualifiers": 0.90, "BJK Cup Play-offs": 0.90, "United Cup": 0.90},
    },
}

# ====================================================================== REGOLE DI CALCOLO
ELO_CENTRO = 1500              # ELO del n. 100 del mondo
POSIZIONE_CENTRO = 100
ULTIMA_POSIZIONE = 1500        # oltre il n. 1500 l'ELO di partenza non scende più
K_BASE = 24
PESO_QUALIFICAZIONI = 0.80     # nelle qualificazioni il peso del torneo si moltiplica per 0,8
MESI_SENZA_EFFETTO = 6
CALO_MENSILE = 0.02
SUPERFICI = ["Cemento", "Terra battuta", "Erba"]
# soglie per mostrare l'ELO: (incontri minimi, tornei minimi, incontri per essere "stabile")
SOGLIE = (10, 3, 20)
SOGLIE_SUPERFICIE = (8, 2, 15)
DATA_VERIFICA = "2026-04-01"   # da qui si misurano le previsioni: è il periodo NON usato per scegliere K

ORDINE_TURNI = {"Qualificazione turno 1": 0, "Qualificazione turno 2": 1, "Qualificazione turno 3": 2, "Girone": 3,
                "Turno unico": 3, "Tabellone da 128": 3, "Tabellone da 64": 4, "Tabellone da 32": 5,
                "Tabellone da 16": 6, "Quarti di finale": 7, "Semifinale": 8, "Finale": 9}

_log = []


def log(testo=""):
    """Scrive nel log di GitHub e nel rapporto."""
    print(testo, flush=True)
    _log.append(str(testo))


def titolo(testo):
    log("\n" + "=" * 78 + "\n" + testo + "\n" + "=" * 78)


# ====================================================================== NOTION
def chiama(metodo, percorso, corpo=None):
    """Chiamata all'API di Notion; riprova se è occupata (429) o in errore (5xx)."""
    token = os.environ.get("NOTION_TOKEN", "").strip()
    if not token:
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    dati = json.dumps(corpo).encode() if corpo is not None else None
    for tentativo in range(6):
        richiesta = urllib.request.Request(f"https://api.notion.com/v1/{percorso}", data=dati, method=metodo, headers={
            "Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                return json.load(risposta)
        except urllib.error.HTTPError as e:
            testo = e.read().decode(errors="replace")
            if e.code in (429, 500, 502, 503, 504) and tentativo < 5:
                time.sleep(float(e.headers.get("Retry-After") or 2 ** tentativo))
                continue
            if e.code == 404:
                raise RuntimeError(f"Notion non trova {percorso}: apri il database, ••• → Connessioni, "
                                   "aggiungi «Agente Squash».")
            raise RuntimeError(f"Notion ha risposto {e.code}: {testo[:400]}")
        except (urllib.error.URLError, TimeoutError) as e:
            if tentativo == 5:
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
    if t == "number":
        return p[t]
    if t == "date":
        return ((p[t] or {}).get("start") or "")[:10]
    return None


def interroga(ds, filtro, ordina=None):
    """Tutte le righe vive che rispettano il filtro, ognuna una volta sola (lezione della scheda 61 §12).

    ordina = una voce di «sorts» dell'API di Notion, oppure None."""
    pagine, cursore = {}, None
    while True:
        corpo = {"page_size": 100, "filter": filtro}
        if ordina:
            corpo["sorts"] = [ordina]
        if cursore:
            corpo["start_cursor"] = cursore
        r = chiama("POST", f"data_sources/{ds}/query", corpo)
        for p in r["results"]:
            if not (p.get("archived") or p.get("in_trash")):
                pagine[p["id"]] = p
        if len(pagine) >= LIMITE_NOTION:
            sys.exit("ERRORE: una ricerca è arrivata a 10.000 righe: va divisa in blocchi più piccoli.")
        if not r.get("has_more"):
            return list(pagine.values())
        cursore = r["next_cursor"]


def leggi_incontri(C):
    """Incontri del circuito, letti un Livello alla volta per il limite delle 10.000 righe.

    Si legge più volte e si uniscono le letture in base alla pagina di Notion (vedi NOVITÀ DELLA 0.3)."""
    colonne = {"uid": "ID univoco", "data": "Data", "torneo": "Torneo", "livello": "Livello", "fase": "Fase",
               "turno": "Turno", "sup": "Superficie", "esito": "Esito", "score": "Score",
               "p1": "Player 1", "id1": C["col_id"] + " 1", "noc1": "NOC 1", "rank1": "Rank 1",
               "p2": "Player 2", "id2": C["col_id"] + " 2", "noc2": "NOC 2", "rank2": "Rank 2"}
    prop = chiama("GET", f"data_sources/{C['ds']}")["properties"]
    mancanti = [c for c in colonne.values() if c not in prop]
    if mancanti:
        sys.exit(f"ERRORE: nel db «{C['db']}» non trovo le colonne: {', '.join(mancanti)}")
    livelli = [o["name"] for o in prop["Livello"]["select"]["options"]]
    filtri = [{"property": "Livello", "select": {"equals": l}} for l in livelli]
    filtri.append({"property": "Livello", "select": {"is_empty": True}})
    ordine = {"property": "ID univoco", "direction": "ascending"}
    viste, volte = {}, Counter()
    for giro in range(1, LETTURE_MAX + 1):
        if giro > 1:
            time.sleep(PAUSA_LETTURE)
        lettura = {pg["id"]: pg for f in filtri for pg in interroga(C["ds"], f, ordine)}
        viste.update(lettura)
        volte.update(lettura.keys())
        log(f"Lettura {giro}: {len(lettura)} righe · in tutto {len(viste)} (attese almeno {C['minimo']})")
        if giro >= LETTURE_MIN and len(viste) >= C["minimo"]:
            break
    per_uid = {}
    for pid, pg in viste.items():
        m = {k: valore(pg["properties"].get(c)) for k, c in colonne.items()}
        if volte[pid] < giro:
            log(f"  vista in {volte[pid]} letture su {giro}: {m['torneo']}, {m['p1']} - {m['p2']}")
        if m["uid"] in per_uid:                  # lo stesso incontro scritto due volte: conta una volta sola
            log(f"  DA CONTROLLARE · riga doppia in Notion: {m['uid']}")
            continue
        per_uid[m["uid"]] = m
    return list(per_uid.values())


def leggi_athletes(C):
    """Righe di Athletes con Sport = Tennis e la disciplina del singolare del circuito."""
    prop = chiama("GET", f"data_sources/{DS_ATHLETES}")["properties"]
    mancanti = [c for c in (C["a_id"], C["a_elo"]) if c not in prop]
    righe = []
    for pg in interroga(DS_ATHLETES, {"and": [{"property": "Sport", "select": {"equals": "Tennis"}},
                                              {"property": "Disciplina", "multi_select": {"contains": C["disciplina"]}}]}):
        p = pg["properties"]
        righe.append({"page": pg["id"], "nome": valore(p.get("Cognome e Nome")) or "", "noc": valore(p.get("NOC")) or "",
                      "id": valore(p.get(C["a_id"])) or "", "elo": valore(p.get(C["a_elo"]))})
    return righe, mancanti


def aggiorna_riga(C, riga, elo, codice):
    """Scrive SOLO le due colonne del circuito. Il codice solo se la cella è vuota."""
    prop = {}
    if riga["elo"] is None or round(riga["elo"]) != elo:
        prop[C["a_elo"]] = {"number": elo}
    if codice and not riga["id"]:
        prop[C["a_id"]] = {"rich_text": [{"text": {"content": codice}}]}
    if prop:
        chiama("PATCH", f"pages/{riga['page']}", {"properties": prop})
    return bool(prop)


# ====================================================================== NOMI
def chiave_nome(nome):
    """«Nuñez-Vera ᵒᶜ» -> «NUNEZ VERA»: senza accenti, segni, emoji e medaglie in apice."""
    parole = [p for p in (nome or "").split()
              if all(unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo") or c in "'-’." for c in p)]
    t = unicodedata.normalize("NFKD", " ".join(parole))
    t = "".join(c for c in t if not unicodedata.combining(c)).upper().replace("'", "").replace("’", "")
    return " ".join(re.sub(r"[^A-Z ]+", " ", t).split())


def codice_noc(v):
    """«🇮🇹ITA» -> «ITA»."""
    m = re.search(r"([A-Z]{3})\s*$", v or "")
    return m.group(1) if m else ""


def riconosci(incontri):
    """Dà a ogni giocatore un identificativo: il suo codice, oppure il nome se il codice manca.

    Se un nome senza codice corrisponde a UN SOLO codice già visto (stessa nazione o nazione vuota), è la stessa
    persona: serve per le giocatrici lette da Wikipedia, che ricevono il codice solo più tardi (scheda 83, Q3)."""
    codici = defaultdict(set)
    for m in incontri:
        for n in "12":
            if m["id" + n]:
                codici[chiave_nome(m["p" + n])].add((m["id" + n], m["noc" + n] or ""))
    uniti = set()
    for m in incontri:
        for n in "12":
            chiave = chiave_nome(m["p" + n])
            noc = m["noc" + n] or ""
            if m["id" + n]:
                m["g" + n] = m["id" + n]
                continue
            possibili = {i for i, c in codici.get(chiave, ()) if not noc or not c or c == noc}
            if len(possibili) == 1:
                m["g" + n] = possibili.pop()
                uniti.add(m["p" + n])
            else:
                m["g" + n] = f"N:{chiave}|{noc}"
    return uniti


# ====================================================================== CALCOLO
def elo_da_classifica(posizione, pendenza):
    """ELO di partenza: ogni volta che la posizione si dimezza l'ELO sale di circa 64 punti."""
    posizione = min(posizione, ULTIMA_POSIZIONE)
    return ELO_CENTRO + pendenza * math.log(POSIZIONE_CENTRO / posizione)


def attesa(mio, avversario):
    return 1 / (1 + 10 ** ((avversario - mio) / 400))


def con_inattivita(rating, ultima, giorno):
    """Dopo 6 mesi senza incontri il rating si avvicina a 1500 del 2% al mese."""
    if not ultima:
        return rating
    a, b = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi = (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day) - MESI_SENZA_EFFETTO
    return rating if mesi <= 0 else ELO_CENTRO + (rating - ELO_CENTRO) * (1 - CALO_MENSILE) ** mesi


def set_finiti(score):
    return sum(int(n) for n in re.findall(r"\d+", score or ""))


def filtra(incontri, C):
    """Tiene gli incontri che contano e li mette in ordine di tempo."""
    scarti, validi = Counter(), []
    for m in incontri:
        if m["esito"] == "Walkover":
            scarti["walkover"] += 1
        elif m["esito"] != "Normale" and set_finiti(m["score"]) < 1:
            scarti["ritiro o squalifica senza nemmeno un set finito"] += 1
        elif m["livello"] not in C["pesi"]:
            scarti[f"DA CONTROLLARE · livello sconosciuto: {m['livello']}"] += 1
        elif m["turno"] not in ORDINE_TURNI:
            scarti[f"DA CONTROLLARE · turno sconosciuto: {m['turno']}"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["data"] or ""):
            scarti["DA CONTROLLARE · data mancante"] += 1
        else:
            m["codice"] = m["uid"].split("|")[1]
            validi.append(m)
    # La data è l'ultimo giorno del torneo, uguale per tutti gli incontri: dentro il torneo conta il turno
    validi.sort(key=lambda m: (m["data"], m["codice"], ORDINE_TURNI[m["turno"]], m["uid"]))
    return validi, scarti


def calcola(validi, C, oggi, k=K_BASE, pesi=None, da_classifica=True, qualificazioni=PESO_QUALIFICAZIONI):
    """Calcola tutti gli ELO. Restituisce (giocatori, bontà delle previsioni)."""
    pesi = pesi or C["pesi"]
    prima_classifica = {}                  # la prima posizione nota di ogni giocatore
    for m in validi:
        for n in "12":
            if m["rank" + n]:
                prima_classifica.setdefault(m["g" + n], m["rank" + n])
    G = {}
    # tutti = ELO su tutti gli incontri; elo, sup e classifica = sugli stessi incontri, quelli con le due posizioni note
    prev = {v: {"n": 0, "giuste": 0.0, "brier": 0.0, "log": 0.0} for v in ("tutti", "elo", "sup", "classifica")}

    def giocatore(g):
        if g not in G:
            r = elo_da_classifica(prima_classifica.get(g, C["senza"]), C["pendenza"]) if da_classifica else float(ELO_CENTRO)
            G[g] = {"g": g, "r": r, "partenza": r, "max": r, "n": 0, "v": 0, "ultima": None, "tornei": set(),
                    "rank": None, "sup": {}}
        return G[g]

    def segna(s, p):
        """p = probabilità data al vincitore vero."""
        s["n"] += 1
        s["giuste"] += 1 if p > 0.5 else 0.5 if p == 0.5 else 0
        s["brier"] += (1 - p) ** 2
        s["log"] -= math.log(p)

    for m in validi:
        w, l = giocatore(m["g1"]), giocatore(m["g2"])              # w = vincitore, l = sconfitto
        s = m["sup"]
        for x, n in ((w, "1"), (l, "2")):
            x["nome"], x["noc"] = m["p" + n], m["noc" + n] or x.get("noc", "")
            x["rank"] = m["rank" + n] or x["rank"]
            x["r"] = con_inattivita(x["r"], x["ultima"], m["data"])
            if s in SUPERFICI:
                # la prima volta su una superficie si parte dall'ELO generale di quel momento
                q = x["sup"].setdefault(s, {"r": x["r"], "n": 0, "v": 0, "ultima": None, "tornei": set()})
                q["r"] = con_inattivita(q["r"], q["ultima"], m["data"])
        p = attesa(w["r"], l["r"])
        if m["data"] >= DATA_VERIFICA and min(w["n"], l["n"]) >= SOGLIE[0]:
            segna(prev["tutti"], p)
            if m["rank1"] and m["rank2"]:
                segna(prev["elo"], p)
                rs = [(x["r"] + x["sup"][s]["r"]) / 2 if s in SUPERFICI else x["r"] for x in (w, l)]
                segna(prev["sup"], attesa(rs[0], rs[1]))
                segna(prev["classifica"], attesa(elo_da_classifica(m["rank1"], C["pendenza"]), elo_da_classifica(m["rank2"], C["pendenza"])))
        passo = k * pesi[m["livello"]] * (qualificazioni if m["fase"] == "Qualificazione" else 1)
        # nessun margine di vittoria: conta solo chi ha vinto
        w["r"] += passo * (1 - p)
        l["r"] -= passo * (1 - p)
        if s in SUPERFICI:
            qw, ql = w["sup"][s], l["sup"][s]
            variazione = passo * (1 - attesa(qw["r"], ql["r"]))
            qw["r"] += variazione
            ql["r"] -= variazione
        for x, vinto in ((w, 1), (l, 0)):
            for y in [x] + ([x["sup"][s]] if s in SUPERFICI else []):
                y["n"] += 1
                y["v"] += vinto
                y["ultima"] = m["data"]
                y["tornei"].add(m["codice"])
            x["max"] = max(x["max"], x["r"])

    for x in G.values():
        for y, soglie in [(x, SOGLIE)] + [(q, SOGLIE_SUPERFICIE) for q in x["sup"].values()]:
            y["elo"] = con_inattivita(y["r"], y["ultima"], oggi)
            y["stato"] = ("nascosto" if y["n"] < soglie[0] or len(y["tornei"]) < soglie[1]
                          else "provvisorio" if y["n"] < soglie[2] else "stabile")
    return G, prev


def testo_bonta(s):
    if not s["n"]:
        return "nessun incontro da valutare"
    return (f"{s['n']} incontri · favorito vincente {100 * s['giuste'] / s['n']:.1f}% · "
            f"Brier {s['brier'] / s['n']:.4f} · log-loss {s['log'] / s['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def abbina(G, righe):
    """giocatore -> (esito, riga, motivo). Esiti: abbinato, da creare, incerto."""
    per_id = {r["id"]: r for r in righe if r["id"]}
    liberi = [dict(r, chiave=chiave_nome(r["nome"]), parole=sorted(chiave_nome(r["nome"]).split()),
                   cod=codice_noc(r["noc"])) for r in righe if not r["id"]]
    esiti = {}
    for g, x in G.items():
        if g in per_id:
            esiti[g] = ("abbinato", per_id[g], "codice")
            continue
        chiave = chiave_nome(x["nome"])
        uguali = [r for r in liberi if r["parole"] == sorted(chiave.split())]
        giusti = [r for r in uguali if r["cod"] == x["noc"]]
        if len(giusti) == 1:
            esiti[g] = ("abbinato", giusti[0], "nome e NOC")
        elif uguali:
            esiti[g] = ("incerto", uguali[0], "stesso nome ma NOC diverso, oppure più righe uguali")
        else:
            # stesso NOC, stessa ultima parola del cognome e nome quasi uguale (es. «Brendon» / «Brandon»)
            simili = [r for r in liberi if r["cod"] == x["noc"] and r["chiave"].split()[-1:] == chiave.split()[-1:]
                      and difflib.SequenceMatcher(None, r["chiave"], chiave).ratio() >= 0.85]
            esiti[g] = ("incerto", simili[0], "nome scritto in modo diverso") if simili else ("da creare", None, "")
    # una riga di Athletes può appartenere a un solo giocatore
    usi = Counter(e[1]["page"] for e in esiti.values() if e[0] == "abbinato")
    for g, (esito, riga, motivo) in list(esiti.items()):
        if esito == "abbinato" and usi[riga["page"]] > 1:
            esiti[g] = ("incerto", riga, "due giocatori per la stessa riga")
        elif esito == "incerto" and usi[riga["page"]] == 1:
            esiti[g] = ("da creare", None, "")        # la riga somigliante è già di un altro giocatore
    return esiti


# ====================================================================== USCITE
def scrivi_csv(nome, intestazione, righe):
    with open(CARTELLA / nome, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def classifica(G, sup=None):
    """Giocatori con l'ELO mostrato, dal più alto. sup = None per l'ELO generale."""
    voci = [(x, x if sup is None else x["sup"].get(sup)) for x in G.values()]
    return sorted([(x, y) for x, y in voci if y and y["stato"] != "nascosto"], key=lambda t: -t[1]["elo"])


def stampa_classifica(titolo_, elenco, quanti):
    log(f"\n{titolo_} · {len(elenco)} con ELO mostrato")
    for i, (x, y) in enumerate(elenco, 1):
        if i <= quanti or x["noc"] == "ITA":
            log(f"  {i:>3}. {x['nome'][:28]:<28} {x['noc'] or '---':<4}{y['elo']:6.0f}  {y['v']:>3}-{y['n'] - y['v']:<3}"
                f" class. {x['rank'] or '-':<5}{'(provvisorio)' if y['stato'] == 'provvisorio' else ''}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON {incontri, athletes}: collaudo senza Notion")
    ap.add_argument("--oggi", default=dt.date.today().isoformat())
    args = ap.parse_args()
    nome_circuito = (os.getenv("CIRCUITO") or "ATP").strip().upper()
    if nome_circuito not in CIRCUITI:
        sys.exit("ERRORE: CIRCUITO deve essere ATP oppure WTA.")
    C = CIRCUITI[nome_circuito]
    prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    log(f"ELO TENNIS {nome_circuito} 0.3 · {args.oggi} · " + ("SOLO PROVA (non scrivo)" if prova else "LANCIO VERO"))

    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        incontri, righe, mancanti = raw["incontri"], raw.get("athletes", []), []
    else:
        incontri = leggi_incontri(C)
        righe, mancanti = leggi_athletes(C)
    log(f"Incontri letti dal db «{C['db']}»: {len(incontri)}")
    if not incontri:
        sys.exit("ERRORE: nessun incontro letto.")
    if not args.da_raw and len(incontri) < C["minimo"]:
        log(f"AVVISO: mancano {C['minimo'] - len(incontri)} incontri: Notion ne nasconde qualcuno.")
        if not prova:
            sys.exit("Mi fermo senza scrivere in Athletes. Rilancia più tardi.")
    if mancanti:
        log(f"AVVISO: in Athletes mancano le colonne {', '.join(mancanti)}.")
        if not prova:
            sys.exit("ERRORE: il lancio vero si ferma finché quelle colonne non esistono.")

    uniti = riconosci(incontri)
    validi, scarti = filtra(incontri, C)
    titolo("CALCOLO")
    log(f"Incontri usati: {len(validi)}")
    for motivo, n in scarti.most_common():
        log(f"  esclusi {n}: {motivo}")
    if uniti:
        log(f"Giocatori senza codice riuniti grazie al nome: {len(uniti)}")
    G, prev = calcola(validi, C, args.oggi)
    stati = Counter(x["stato"] for x in G.values())
    log(f"Giocatori: {len(G)} · stabili {stati['stabile']} · provvisori {stati['provvisorio']} · non mostrati {stati['nascosto']}")

    titolo(f"BONTÀ DELLE PREVISIONI (dal {DATA_VERIFICA}, entrambi con almeno {SOGLIE[0]} incontri)")
    log("Confronto con la classifica, sugli stessi incontri (solo quelli con le due posizioni note):")
    log(f"  {'Solo classifica ' + nome_circuito:<33} {testo_bonta(prev['classifica'])}")
    log(f"  {'ELO generale':<33} {testo_bonta(prev['elo'])}")
    log(f"  {'Metà generale e metà superficie':<33} {testo_bonta(prev['sup'])}")
    log("Varianti dell'ELO generale, su tutti gli incontri:")
    log(f"  {'Regole scelte (K ' + str(K_BASE) + ')':<33} {testo_bonta(prev['tutti'])}")
    for nome, opz in [("K 16", {"k": 16}), ("K 32", {"k": 32}), ("partenza 1500 per tutti", {"da_classifica": False}),
                      ("tornei tutti uguali", {"pesi": {l: 1 for l in C["pesi"]}, "qualificazioni": 1})]:
        log(f"  Variante {nome:<24} {testo_bonta(calcola(validi, C, args.oggi, **opz)[1]['tutti'])}")
    log("  (favorito vincente: più alto è meglio; Brier e log-loss: più bassi è meglio)")

    titolo("CLASSIFICHE ELO (primi 20 e tutti gli italiani)")
    stampa_classifica("GENERALE", classifica(G), 20)
    for s in SUPERFICI:
        stampa_classifica(s.upper(), classifica(G, s), 10)

    esiti = abbina(G, righe)
    gruppi = defaultdict(list)
    for g, e in esiti.items():
        gruppi[e[0]].append(g)
    titolo("ABBINAMENTO CON ATHLETES")
    log(f"Righe di Athletes con {C['disciplina']}: {len(righe)}")
    for e in ("abbinato", "incerto", "da creare"):
        log(f"  {e}: {len(gruppi[e])}" + (" (lo script non crea righe)" if e == "da creare" else ""))
    for g in gruppi["incerto"]:
        log(f"  INCERTO · {G[g]['nome']} ({G[g]['noc']}) -> {esiti[g][1]['nome']} ({esiti[g][1]['noc']}): {esiti[g][2]}")
    prese = {esiti[g][1]["page"] for g in gruppi["abbinato"]}
    log("  Righe di Athletes senza giocatore: " + ("; ".join(r["nome"] for r in righe if r["page"] not in prese) or "nessuna"))
    log("  Primi 15 da creare: " + "; ".join([x["nome"] for x, _ in classifica(G) if esiti[x["g"]][0] == "da creare"][:15]))

    sigla = nome_circuito.lower()
    ordinati = sorted(G.values(), key=lambda x: (x["stato"] == "nascosto", -x["elo"]))
    scrivi_csv(f"tennis_{sigla}_elo.csv",
               ["Codice", "Nome", "NOC", "ELO", "Stato", "Incontri", "Vinti", "Tornei", "Ultima classifica", "Partenza", "Massimo"]
               + [f"{t} {s}" for s in SUPERFICI for t in ("ELO", "Incontri")] + ["Athletes", "Riga di Athletes"],
               [["" if x["g"].startswith("N:") else x["g"], x["nome"], x["noc"], round(x["elo"]), x["stato"], x["n"], x["v"],
                 len(x["tornei"]), x["rank"] or "", round(x["partenza"]), round(x["max"])]
                + [v for s in SUPERFICI for v in ((round(x["sup"][s]["elo"]), x["sup"][s]["n"]) if s in x["sup"] else ("", 0))]
                + [esiti[x["g"]][0], (esiti[x["g"]][1] or {}).get("nome", "")] for x in ordinati])

    if prova:
        log("\nProva terminata: in Notion non è stato scritto nulla.")
        return 0

    titolo("SCRITTURA IN ATHLETES")
    scritte = invariate = errori = nascosti = 0
    for g in gruppi["abbinato"]:
        if G[g]["stato"] == "nascosto":          # troppo pochi incontri: l'ELO non è affidabile
            nascosti += 1
            continue
        try:
            if aggiorna_riga(C, esiti[g][1], round(G[g]["elo"]), "" if g.startswith("N:") else g):
                scritte += 1
                time.sleep(PAUSA_NOTION)
            else:
                invariate += 1
        except RuntimeError as e:
            errori += 1
            log(f"  Errore su {esiti[g][1]['nome']}: {e}")
    log(f"Righe aggiornate: {scritte} · invariate: {invariate} · con pochi incontri, non scritte: {nascosti} · errori: {errori}")
    return 1 if errori else 0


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
        log(f"\nDurata: {(time.monotonic() - AVVIO) / 60:.1f} minuti")
        (CARTELLA / "rapporto_elo_tennis.txt").write_text("\n".join(_log) + "\n", encoding="utf-8")
    sys.exit(codice)
