#!/usr/bin/env python3
"""ELO Sport Climbing (scheda 64, sessioni 3 e 4) – repo map-q-la28 · versione 0.3 del 2/12/2026

Novità della 0.3 (sessione 4, pagina sportclimbing-performance.html): scrive anche
sportclimbing-performance.json, il file COMPATTO letto dalla pagina (atleti con l'ELO di ogni disciplina,
piazzamenti in tutte le gare, batterie Speed, miglior tempo Speed, WON, Q LA28 ed età dal db Athletes,
bandiere dalle opzioni di NOC). Da Athletes legge in più, SOLO IN LETTURA, «WON 🔺», «🎟️Pass LA28» e «DOB».
Il calcolo dell'ELO non cambia.

Novità della 0.2.1: K di Boulder e Lead 128 invece di 96 (decisione di Gualtiero del 2/12/2026, dopo la
Solo prova: favorito davanti 81,2% contro 81,0%, Brier 0,149 contro 0,158). Varianti di confronto K 96 e K 160.

Novità della 0.2 (dopo la prima Solo prova con i dati veri del 2/12/2026)
  - Speed, NUOVO FORMATO 2026 (Cracovia, Guiyang, Chongqing): le batterie si corrono anche in QUATTRO
    atleti (i primi due passano; semifinale e finale a quattro). La 0.1 accettava solo sfide a due e ne
    scartava 90. Ora in una batteria ogni atleta che passa (V) "batte" ogni atleta eliminato (P), con un
    peso diviso per il numero di avversari dall'altra parte: una batteria vale sempre come UNA sfida.
    Con due atleti il calcolo è identico a prima.
  - Speed: un atleta che compare due volte nella stessa batteria conta una volta sola; DNS e "-"
    tolgono solo quell'atleta dalla batteria (non ha corso); WILDCARD esclude la batteria intera.
  - Boulder e Lead: una categoria senza Finale ma con la gara finita da più di 7 giorni si calcola
    con il Piazzamento (es. Praga 2025 donne, finale non disputata); è segnalata nel rapporto.
  - Nel rapporto: esempi delle batterie scartate, per controllarle a mano.

Che cosa fa
-----------
1. Legge da Notion le righe del db "🧗 Agente Sport Climbing" (una riga per atleta e per turno,
   scritte dall'agente sport climbing dal sito ifsc.results.info).
2. Calcola SEI ELO separati: Boulder, Lead e Speed, uomini e donne (un atleta che fa due
   discipline ha due ELO diversi). Partenza 1500 per tutti.
3. BOULDER e LEAD (decisione di Gualtiero del 2/12/2026): l'ELO si calcola dal PIAZZAMENTO FINALE
   in ogni gara, come il tiro e la vela:
     - ogni classifica = confronti a coppie: chi è davanti "batte" chi è dietro (pari merito = mezzo punto);
     - variazione = K / (N − 1) × somma di (risultato − atteso) contro gli altri N − 1;
     - K = 128 × coefficiente della gara (Mondiali 1,25 · World Climbing Series 1,0 ·
       Europei 0,9 · Europe Series 0,75) × 1,5 nelle prime 3 gare dell'atleta;
     - tutti i rating di una classifica si aggiornano INSIEME, partendo dai valori di prima della gara;
     - una categoria si calcola solo quando la Finale c'è (gara conclusa).
4. SPEED (decisione A del 2/12/2026): l'ELO si calcola SFIDA PER SFIDA nelle eliminatorie, come la scherma:
     - le sfide si ricostruiscono dal campo Dettaglio delle righe "Eliminatorie"
       ("1/8 4.78 V #71029 · 1/4 4.81 V #71037 · ..."): gli atleti con lo stesso codice # hanno corso
       nella stessa batteria (due atleti, o quattro nel formato 2026);
     - esiti speciali (decisioni del 2/12/2026): WILDCARD esclusa (nessuna sfida vera); FALL (caduta) e
       FALSE START (falsa partenza) contano come sconfitta; DNS (non partito) e "-" (non corsa) esclusi;
     - K = 32 × coefficiente della gara × 1,5 nelle prime 8 sfide dell'atleta.
5. Inattività come judo, vela e tiro: 6 mesi interi senza effetto, poi −2% al mese della distanza da 1500.
6. Misura quanto bene l'ELO prevede i risultati e confronta qualche variante (K, coefficienti).
7. Abbina ogni atleta a una pagina di Athletes (Sport = "Sport Climbing"): ABBINATI / DA CREARE / INCERTI,
   come tiro e taekwondo. Lo script NON crea pagine.
8. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV, sportclimbing_raw.json,
   sportclimbing-elo.json.
9. Nel lancio vero scrive in Athletes, SOLO per gli abbinati e SOLO se le proprietà esistono:
     - "ELO Boulder", "ELO Lead", "ELO Speed" (riscritti a ogni calcolo) [NOMI DA APPROVARE];
     - "ID WC" solo dove è vuoto [NOME DA APPROVARE].
   Se in Athletes le proprietà non ci sono ancora, lo script lo dice e non scrive niente.

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da quelle ammesse.

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_sportclimbing.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_sportclimbing.py      lancio vero
  python elo_sportclimbing.py --da-raw sportclimbing_raw.json      collaudo con dati salvati (non tocca Notion)

Non servono librerie da installare (solo Python 3.10 o più recente).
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

VERSIONE = "0.3"
AVVIO = time.monotonic()
CARTELLA = Path(__file__).resolve().parent

# ====================================================================== IMPOSTAZIONI
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script ELO del repo map-q-la28
DS_CLIMBING = "429f48c9-aad9-81ca-bd2c-000bcc149196"   # data source del db "🧗 Agente Sport Climbing"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"   # data source del db Athletes
NOMI_DB = {DS_CLIMBING: "🧗 Agente Sport Climbing", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Sport Climbing (scheda 64 §6)
COL_C = {"uid": "ID univoco", "player": "Player", "noc": "NOC", "id": "ID WC", "disciplina": "Disciplina",
         "genere": "Gender", "turno": "Turno", "pos_turno": "Posizione turno", "score": "Score",
         "dettaglio": "Dettaglio", "piazzamento": "Piazzamento", "torneo": "Torneo", "livello": "Livello",
         "data": "Data"}
# Nomi ESATTI delle proprietà di Athletes già esistenti (verificati in Notion il 2/12/2026)
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina"}
SPORT_ATHLETES = "Sport Climbing"
# Proprietà NUOVE proposte per Athletes [NOMI DA APPROVARE da Gualtiero; non esistono ancora]
COL_ID = "ID WC"                                                       # text, solo se vuota
COL_ELO = {"Boulder": "ELO Boulder", "Lead": "ELO Lead", "Speed": "ELO Speed"}   # number, sempre
SCRIVIBILI_SEMPRE = set(COL_ELO.values())
SCRIVIBILI_SE_VUOTI = {COL_ID}

DISCIPLINE = ("Boulder", "Lead", "Speed")
GENERI = ("Men", "Women")
# Disciplina di Athletes -> (disciplina, genere)
DISC_ATHLETES = {f"{'Men' if g == 'Men' else 'Women'}'s {d}": (d, g) for d in DISCIPLINE for g in GENERI}

# --- regole di calcolo (scheda 64 §10, decise da Gualtiero il 2/12/2026) ---
ELO_PARTENZA = 1500
COEFF_GARA = {"Campionati del Mondo": 1.25, "World Climbing Series": 1.0,
              "Campionati Europei": 0.9, "Europe Series": 0.75}
# Boulder e Lead (classifiche, come il tiro)
K_CLASSIFICA = 128             # 96 nella 0.1-0.2; 128 deciso il 2/12/2026 dopo la Solo prova
MOLT_NUOVO_CL = 1.5
PRIME_GARE = 3
SOGLIE_CL = (3, 6)            # gare per "provvisorio" e per "stabile"
# Speed (sfide dirette, come la scherma)
K_SFIDA = 32
MOLT_NUOVO_SF = 1.5
PRIME_SFIDE = 8
SOGLIE_SF = (6, 12)           # sfide per "provvisorio" e per "stabile" (e almeno 3 gare)
GARE_MINIME_SF = 3
# Esiti speciali della Speed (decisioni del 2/12/2026)
ESITI_ESCLUSI = {"WILDCARD", "DNS", "-", ""}       # la sfida non conta
ESITI_SCONFITTA = {"FALL", "FALSE START"}           # la sfida conta: chi li ha, perde
# Inattività
MESI_SENZA_EFFETTO = 6
CALO = 0.02
GIORNI_GARA_FINITA = 7     # categoria senza Finale: si calcola se la gara è finita da più di 7 giorni
DATA_VERIFICA = "2026-03-01"  # da qui si misura la bontà delle previsioni (il 2025 serve a "scaldare" l'ELO)

FASI = ["1/16", "1/8", "1/4", "1/2", "Finale 3° posto", "Finale"]          # ordine delle fasi Speed
RE_FASE = re.compile(r"^(?P<fase>" + "|".join(re.escape(f) for f in sorted(FASI, key=len, reverse=True))
                     + r") (?P<score>.*?) (?P<esito>[VP])(?: #(?P<heat>\d+))?$")
TRASCRIZIONI = {"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH"}

PAUSA_NOTION = 0.35
LIMITE_NOTION = 10000
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 165)

FILE_JSON = CARTELLA / "sportclimbing-elo.json"
FILE_PAGINA = CARTELLA / "sportclimbing-performance.json"   # 0.3: per sportclimbing-performance.html
FILE_RAW = CARTELLA / "sportclimbing_raw.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_sportclimbing.txt"
CSV_ABBINATI = CARTELLA / "sportclimbing_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "sportclimbing_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "sportclimbing_elo_incerti.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_sportclimbing.txt."""
    print(testo, flush=True)
    _righe_log.append(str(testo))


def minuti():
    return (time.monotonic() - AVVIO) / 60


# ====================================================================== NOTION
def chiama(metodo, percorso, corpo=None):
    """Chiamata all'API di Notion; riprova se Notion è occupato (429), in errore (5xx) o la rete cade."""
    token = os.environ.get("NOTION_TOKEN", "").strip()
    if not token:
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    dati = json.dumps(corpo).encode() if corpo is not None else None
    for tentativo in range(6):
        richiesta = urllib.request.Request(
            f"https://api.notion.com/v1/{percorso}", data=dati, method=metodo,
            headers={"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION,
                     "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                return json.load(risposta)
        except urllib.error.HTTPError as errore:
            testo = errore.read().decode(errors="replace")
            if errore.code in (429, 500, 502, 503, 504) and tentativo < 5:
                time.sleep(float(errore.headers.get("Retry-After") or 2 ** tentativo))
                continue
            if errore.code == 404:
                db = next((n for i, n in NOMI_DB.items() if i in percorso), "?")
                raise RuntimeError(f'Notion non trova "{db}": aprilo, ••• > Connessioni, '
                                   f'aggiungi la connessione usata da questo repository.')
            raise RuntimeError(f"Notion ha risposto {errore.code}: {testo[:400]}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as errore:
            if tentativo < 5:
                time.sleep(2 ** tentativo)
                continue
            raise RuntimeError(f"Notion non raggiungibile: {errore}")


def valore(p):
    """Valore semplice di una proprietà Notion (testo, select, numero, data, multi-select)."""
    if not p:
        return None
    t = p.get("type")
    if t in ("title", "rich_text"):
        return "".join(x.get("plain_text", "") for x in p[t]).strip()
    if t == "select":
        return (p["select"] or {}).get("name")
    if t == "number":
        return p["number"]
    if t == "multi_select":
        return [x["name"] for x in p["multi_select"]]
    if t == "date":
        return ((p["date"] or {}).get("start") or "")[:10]
    if t == "formula":                       # 0.3: es. «WON 🔺» di Athletes
        f = p.get("formula") or {}
        return f.get(f.get("type"))
    return None


def interroga(ds, filtro=None, etichetta=""):
    """Tutte le righe di un data source (100 alla volta). Si ferma al limite delle 10.000 righe."""
    pagine, cursore = [], None
    while True:
        corpo = {"page_size": 100}
        if filtro:
            corpo["filter"] = filtro
        if cursore:
            corpo["start_cursor"] = cursore
        r = chiama("POST", f"data_sources/{ds}/query", corpo)
        pagine += r["results"]
        if not r.get("has_more"):
            break
        cursore = r["next_cursor"]
    if len(pagine) >= LIMITE_NOTION:
        sys.exit(f'ERRORE: la ricerca "{etichetta}" ha restituito {len(pagine)} righe, il limite '
                 f"dell'API Notion: alcune righe non sono state lette.")
    return pagine


def schema(ds):
    return chiama("GET", f"data_sources/{ds}")["properties"]


def leggi_righe():
    """Righe del db Agente Sport Climbing, lette una Disciplina e un Gender alla volta (limite 10.000)."""
    props = schema(DS_CLIMBING)
    mancanti = [c for c in COL_C.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "🧗 Agente Sport Climbing" non trovo le colonne: {", ".join(mancanti)}')
    righe, conteggi = [], []
    for disc in DISCIPLINE:
        for gen in GENERI:
            filtro = {"and": [{"property": COL_C["disciplina"], "select": {"equals": disc}},
                              {"property": COL_C["genere"], "select": {"equals": gen}}]}
            pagine = interroga(DS_CLIMBING, filtro, f"{disc} {gen}")
            conteggi.append(len(pagine))
            for pg in pagine:
                p = pg["properties"]
                righe.append({k: valore(p.get(c)) for k, c in COL_C.items()})
    log(f"Lettura del db Agente Sport Climbing: {sum(conteggi)} righe in {len(conteggi)} ricerche "
        f"(la più grande: {max(conteggi or [0])})")
    return righe


def leggi_athletes():
    """Pagine di arrampicata del db Athletes (Sport = Sport Climbing) e proprietà nuove presenti."""
    props = schema(DS_ATHLETES)
    mancanti = [c for c in COL_A.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db Athletes non trovo le colonne: {", ".join(mancanti)}')
    presenti = [c for c in [COL_ID] + list(COL_ELO.values()) if c in props]
    # 0.3: bandiere dalle opzioni del select NOC ("🇮🇹ITA" -> {"ITA": "🇮🇹"})
    bandiere = {}
    for o in (props[COL_A["noc"]].get("select") or {}).get("options", []):
        m = re.match(r"^(\W+?)([A-Z]{3})$", o.get("name", "").strip())
        if m:
            bandiere.setdefault(m.group(2), m.group(1))
    atleti = []
    for pg in interroga(DS_ATHLETES, {"property": COL_A["sport"], "select": {"equals": SPORT_ATHLETES}},
                        f"Athletes, Sport = {SPORT_ATHLETES}"):
        p = pg["properties"]
        atleti.append({"page": pg["id"].replace("-", ""), "nome": valore(p.get(COL_A["nome"])) or "",
                       "noc": valore(p.get(COL_A["noc"])) or "", "disc": valore(p.get(COL_A["disc"])) or [],
                       "id": (valore(p.get(COL_ID)) or "").strip() if COL_ID in props else "",
                       "elo": {d: valore(p.get(c)) for d, c in COL_ELO.items() if c in props},
                       "pass": valore(p.get("🎟️Pass LA28")) or "",
                       # 0.3: solo lettura, per la pagina
                       "won": valore(p.get("WON 🔺")), "dob": valore(p.get("DOB")) or ""})
    return atleti, presenti, bandiere


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID WC" quando la cella contiene già qualcosa."""
    props = {}
    for col, val in nuovi.items():
        if col in SCRIVIBILI_SEMPRE:
            props[col] = {"number": val}
        elif col in SCRIVIBILI_SE_VUOTI:
            if atleta["id"]:
                continue                     # la cella è già compilata: non la tocco
            props[col] = {"rich_text": [{"text": {"content": str(val)}}]}
        else:
            raise RuntimeError(f"tentativo di scrivere la colonna non ammessa '{col}': bloccato")
    if props:
        chiama("PATCH", f"pages/{atleta['page']}", {"properties": props})
    return bool(props)


# ====================================================================== NOMI (come tiro e vela)
def lettere(testo):
    """Tiene solo lettere vere e spazi; toglie apici, emoji e punteggiatura."""
    out = []
    for ch in testo or "":
        cat = unicodedata.category(ch)
        out.append(ch if cat in ("Lu", "Ll", "Lt", "Lo") else " ")   # NON "Lm": ˣ ᵒ ᶜ sono decorazioni
    return " ".join("".join(out).split())


def senza_accenti(testo):
    """Maiuscolo, senza accenti e con le lettere speciali trascritte."""
    t = unicodedata.normalize("NFKD", (testo or "").upper())
    t = "".join(TRASCRIZIONI.get(c, c) for c in t if not unicodedata.combining(c))
    t = t.replace("SS", "S")
    for doppia, semplice in (("AE", "A"), ("OE", "O"), ("UE", "U")):
        t = t.replace(doppia, semplice)
    return t


def parole_nome(nome):
    """'ROGORA Laura' e 'Laura ROGORA' -> ('LAURA', 'ROGORA'): parole normalizzate in ordine alfabetico."""
    return tuple(sorted(senza_accenti(p) for p in lettere(nome).split()))


def parola_simile(a, b):
    if a == b:
        return True
    corta, lunga = sorted((a, b), key=len)
    if len(corta) >= 3 and lunga.startswith(corta):
        return True
    return len(corta) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def nomi_simili(n1, n2):
    """Due nomi (tuple di parole) probabilmente della stessa persona (stessa regola di tiro e vela)."""
    if n1 == n2:
        return True
    corto, lungo = sorted((list(n1), list(n2)), key=len)
    if len(corto) < 2:
        return False
    rimaste, diverse = list(lungo), 0
    for p in corto:
        if p in rimaste:
            rimaste.remove(p)
            continue
        uguale = next((q for q in rimaste if parola_simile(p, q)), None)
        if uguale is None:
            return False
        rimaste.remove(uguale)
        diverse += 1
    if len(corto) == len(lungo):
        return diverse <= 1
    return diverse == 0


def codice_noc(valore_noc):
    """'🇮🇹ITA' -> 'ITA'."""
    m = re.search(r"([A-Z]{2,3})$", valore_noc or "")
    return m.group(1) if m else ""


def noc_compatibili(noc_wc, noc_athletes):
    """Stesso NOC, NOC vuoto in Athletes, oppure atleta neutrale (AIN) che in Athletes è RUS o BLR."""
    return (not noc_athletes or noc_athletes == noc_wc
            or (noc_wc == "AIN" and noc_athletes in ("RUS", "BLR")))


# ====================================================================== DATI
def persona(r):
    """Chiave di una persona: 'ID:<ID WC>' se c'è, altrimenti 'N:<NOC>:<parole del nome>'."""
    return f"ID:{r['id']}" if r.get("id") else f"N:{r['noc']}:{' '.join(parole_nome(r['player']))}"


def prepara_righe(grezze):
    """Controlla le righe lette. Restituisce (righe utili, scarti per motivo)."""
    righe, scarti = [], Counter()
    for r in grezze:
        parti = (r.get("uid") or "").split("|")
        if len(parti) != 4:
            scarti["ID univoco illeggibile"] += 1
        elif r.get("disciplina") not in DISCIPLINE or r.get("genere") not in GENERI:
            scarti["Disciplina o Gender sconosciuti"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        else:
            righe.append({**r, "gara": parti[0], "cat": f"{parti[0]}|{parti[1]}",
                          "noc": (r.get("noc") or "").strip().upper(), "id": (r.get("id") or "").strip(),
                          "player": (r.get("player") or "").strip()})
    return righe, scarti


def costruisci_classifiche(righe, oggi):
    """Boulder e Lead: una classifica per gara e categoria, ordinata per Piazzamento finale.
    Una categoria senza nessuna riga 'Finale' si calcola solo se la gara è finita da più di
    GIORNI_GARA_FINITA giorni (finale non disputata); altrimenti è ancora in corso e si aspetta."""
    gruppi = defaultdict(list)
    for r in righe:
        if r["disciplina"] in ("Boulder", "Lead"):
            gruppi[r["cat"]].append(r)
    classifiche, senza_finale, senza_piazz = [], [], 0
    limite = (oggi - dt.timedelta(days=GIORNI_GARA_FINITA)).isoformat()
    for cat, rr in gruppi.items():
        if not any(r.get("turno") == "Finale" for r in rr):
            etichetta = f"{rr[0].get('torneo')} · {rr[0]['disciplina']} {rr[0]['genere']}"
            if max(r["data"] for r in rr) > limite:
                senza_finale.append(f"{etichetta}: gara in corso, non calcolata")
                continue
            senza_finale.append(f"{etichetta}: finale non disputata, calcolata con il Piazzamento")
        atleti = {}
        for r in rr:
            p = persona(r)
            if not isinstance(r.get("piazzamento"), (int, float)):
                senza_piazz += 1
                continue
            vecchio = atleti.get(p)
            if vecchio is None or r["piazzamento"] < vecchio["pos"]:
                atleti[p] = {"chiave": p, "pos": int(r["piazzamento"]), "nome": r["player"], "noc": r["noc"],
                             "id": r["id"]}
        if len(atleti) < 2:
            continue
        r0 = rr[0]
        classifiche.append({"id": cat, "gara": r0["gara"], "torneo": r0.get("torneo") or r0["gara"],
                            "livello": r0["livello"], "disciplina": r0["disciplina"], "genere": r0["genere"],
                            "data": max(r["data"] for r in rr),
                            "finalisti": sum(1 for r in rr if r.get("turno") == "Finale"),
                            "atleti": sorted(atleti.values(), key=lambda a: a["pos"])})
    classifiche.sort(key=lambda c: (c["data"], c["gara"], c["id"]))
    return classifiche, senza_finale, senza_piazz


def costruisci_sfide(righe):
    """Speed: ricostruisce le batterie dal campo Dettaglio delle righe 'Eliminatorie'.
    Una batteria = tutti gli atleti con lo stesso codice # nella stessa gara e categoria
    (due atleti, oppure quattro nel formato 2026). Restituisce (batterie valide, esclusi, esempi)."""
    pezzi = defaultdict(dict)            # (categoria, codice) -> {persona: dati} (un atleta una volta sola)
    esclusi, esempi = Counter(), defaultdict(list)
    for r in righe:
        if r["disciplina"] != "Speed" or r.get("turno") != "Eliminatorie":
            continue
        for testo in (r.get("dettaglio") or "").split(" · "):
            m = RE_FASE.match(testo.strip())
            if not m:
                esclusi["pezzo del Dettaglio illeggibile"] += 1
                esempi["pezzo del Dettaglio illeggibile"].append(f"{r['player']}: {testo}")
                continue
            if not m.group("heat"):
                esclusi["sfida senza codice # (righe scritte prima dell'agente 0.3)"] += 1
                continue
            punteggio = re.sub(r"\s*\(.*\)$", "", m.group("score")).strip().upper()   # toglie "(WR, PaR)"
            chiave = persona(r)
            if chiave in pezzi[(r["cat"], m.group("heat"))]:
                esclusi["atleta ripetuto nella stessa batteria (contato una volta)"] += 1
                continue
            pezzi[(r["cat"], m.group("heat"))][chiave] = {
                "chiave": chiave, "nome": r["player"], "noc": r["noc"], "id": r["id"],
                "esito": m.group("esito"), "score": punteggio, "fase": m.group("fase"),
                "gara": r["gara"], "torneo": r.get("torneo"), "livello": r["livello"], "genere": r["genere"],
                "data": r["data"]}
    batterie = []
    for (cat, heat), dd in pezzi.items():
        p = list(dd.values())
        descr = f"{p[0]['torneo']} {p[0]['genere']} {p[0]['fase']} #{heat}: " + ", ".join(
            f"{x['nome']} {x['score']} {x['esito']}" for x in p)
        if any(x["score"] == "WILDCARD" for x in p):
            esclusi["esclusa: WILDCARD"] += 1
            continue
        corsi = [x for x in p if x["score"] not in ("DNS", "-", "")]
        tolti = len(p) - len(corsi)
        if tolti:
            esclusi["atleta tolto dalla batteria: DNS o '-' (non ha corso)"] += tolti
        vinc = [x for x in corsi if x["esito"] == "V"]
        pers = [x for x in corsi if x["esito"] == "P"]
        if not vinc or not pers:
            motivo = ("esclusa: l'avversario non è partito (DNS o '-')" if tolti else
                      "batteria con un solo atleta in Notion (manca l'avversario)" if len(p) == 1 else
                      "batteria senza vincitori o senza sconfitti")
            esclusi[motivo] += 1
            esempi[motivo].append(descr)
            continue
        tipo = next((e for e in ("FALL", "FALSE START") if any(x["score"] == e for x in pers)), "tempo")
        x0 = vinc[0]
        batterie.append({"heat": heat, "cat": cat, "gara": x0["gara"], "torneo": x0["torneo"],
                         "livello": x0["livello"], "genere": x0["genere"], "data": x0["data"], "fase": x0["fase"],
                         "tipo": tipo, "atleti": len(corsi), "vincitori": vinc, "sconfitti": pers})
    ordine_fase = {f: i for i, f in enumerate(FASI)}
    batterie.sort(key=lambda x: (x["data"], x["gara"], ordine_fase[x["fase"]], int(x["heat"])))
    return batterie, esclusi, esempi


# ====================================================================== CALCOLO ELO
def mesi_interi(da, a):
    d1, d2 = dt.date.fromisoformat(da), dt.date.fromisoformat(a)
    m = (d2.year - d1.year) * 12 + d2.month - d1.month
    return m - 1 if d2.day < d1.day else m


def con_inattivita(rating, ultima, giorno):
    """6 mesi interi senza effetto, poi la distanza da 1500 si riduce del 2% al mese."""
    if not ultima or giorno <= ultima:
        return rating
    periodi = mesi_interi(ultima, giorno) - MESI_SENZA_EFFETTO
    if periodi <= 0:
        return rating
    return ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO) ** periodi


def nuova_scheda(chiave, disciplina, genere):
    return {"chiave": chiave, "disciplina": disciplina, "genere": genere, "rating": float(ELO_PARTENZA),
            "n": 0, "gare": set(), "ultima": None, "storico": [], "max": float(ELO_PARTENZA),
            "miglior_pos": None, "vittorie": 0, "podi": 0, "finali": 0, "sconfitte": 0,
            "nome": "", "noc": "", "id": ""}


def atteso(ra, rb):
    return 1 / (1 + 10 ** ((rb - ra) / 400))


def calcola_classifiche(classifiche, oggi, k_base=K_CLASSIFICA, usa_coeff=True, molt_nuovo=MOLT_NUOVO_CL,
                        verifica_da=None):
    """ELO di Boulder e Lead, classifica dopo classifica (come il tiro e la vela)."""
    E = {}
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}
    for cl in classifiche:
        coeff = COEFF_GARA[cl["livello"]] if usa_coeff else 1.0
        schede = []
        for a in cl["atleti"]:
            k = (cl["disciplina"], cl["genere"], a["chiave"])
            e = E.setdefault(k, nuova_scheda(k, cl["disciplina"], cl["genere"]))
            e["rating"] = con_inattivita(e["rating"], e["ultima"], cl["data"])
            schede.append((e, a))
        N = len(schede)
        R = [e["rating"] for e, _ in schede]                   # rating PRIMA della gara
        P = [a["pos"] for _, a in schede]
        if verifica_da and cl["data"] >= verifica_da:
            for i in range(N):
                if schede[i][0]["n"] < SOGLIE_CL[0]:
                    continue
                for j in range(i + 1, N):
                    if schede[j][0]["n"] < SOGLIE_CL[0] or P[i] == P[j]:
                        continue
                    a_, c_ = (i, j) if P[i] < P[j] else (j, i)          # a_ = arrivato davanti
                    p = atteso(R[a_], R[c_])
                    prev["n"] += 1
                    prev["giuste"] += 1 if p > 0.5 else (0.5 if p == 0.5 else 0)
                    prev["brier"] += (1 - p) ** 2
                    prev["logloss"] += -math.log(max(p, 1e-9))
        nuovi = []
        for i in range(N):
            somma = 0.0
            for j in range(N):
                if i != j:
                    s = 1.0 if P[i] < P[j] else (0.5 if P[i] == P[j] else 0.0)
                    somma += s - atteso(R[i], R[j])
            k = k_base * coeff * (molt_nuovo if schede[i][0]["n"] < PRIME_GARE else 1.0)
            nuovi.append(R[i] + k / (N - 1) * somma)
        for (e, a), nuovo in zip(schede, nuovi):
            e["rating"] = nuovo
            e["max"] = max(e["max"], nuovo)
            e["n"] += 1
            e["gare"].add(cl["gara"])
            e["ultima"] = cl["data"]
            e["miglior_pos"] = a["pos"] if e["miglior_pos"] is None else min(e["miglior_pos"], a["pos"])
            e["vittorie"] += 1 if a["pos"] == 1 else 0
            e["podi"] += 1 if a["pos"] <= 3 else 0
            e["finali"] += 1 if a["pos"] <= cl["finalisti"] else 0
            e["nome"], e["noc"], e["id"] = a["nome"], a["noc"] or e["noc"], a["id"] or e["id"]
            e["storico"].append([cl["data"], round(nuovo), cl["id"], a["pos"], N])
    for e in E.values():
        e["elo"] = con_inattivita(e["rating"], e["ultima"], oggi.isoformat())
        e["livello"] = ("nascosto" if e["n"] < SOGLIE_CL[0] else
                        "provvisorio" if e["n"] < SOGLIE_CL[1] else "stabile")
    return E, prev


def calcola_sfide(batterie, oggi, k_base=K_SFIDA, usa_coeff=True, molt_nuovo=MOLT_NUOVO_SF,
                  conta_cadute=True, verifica_da=None):
    """ELO della Speed, batteria dopo batteria (come la scherma).

    Ogni atleta che passa (V) "batte" ogni atleta eliminato (P) della stessa batteria.
    Peso di ogni confronto per un atleta = 1 / numero di avversari dall'altra parte: così una batteria
    vale sempre come UNA sfida (con due atleti è l'ELO classico). Tutti i rating si aggiornano insieme,
    partendo dai valori di prima della batteria."""
    E = {}
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}

    def scheda(x, genere, data):
        k = ("Speed", genere, x["chiave"])
        e = E.setdefault(k, nuova_scheda(k, "Speed", genere))
        e["rating"] = con_inattivita(e["rating"], e["ultima"], data)
        e["nome"], e["noc"], e["id"] = x["nome"], x["noc"] or e["noc"], x["id"] or e["id"]
        return e

    for b in batterie:
        if not conta_cadute and b["tipo"] != "tempo":
            continue
        coeff = COEFF_GARA[b["livello"]] if usa_coeff else 1.0
        V = [scheda(x, b["genere"], b["data"]) for x in b["vincitori"]]
        P = [scheda(x, b["genere"], b["data"]) for x in b["sconfitti"]]
        prima = {id(e): e["rating"] for e in V + P}             # rating PRIMA della batteria
        if verifica_da and b["data"] >= verifica_da:
            for v in V:
                for s_ in P:
                    if v["n"] >= SOGLIE_SF[0] and s_["n"] >= SOGLIE_SF[0]:
                        p = atteso(prima[id(v)], prima[id(s_)])
                        prev["n"] += 1
                        prev["giuste"] += 1 if p > 0.5 else (0.5 if p == 0.5 else 0)
                        prev["brier"] += (1 - p) ** 2
                        prev["logloss"] += -math.log(max(p, 1e-9))
        delta = {}
        for gruppo, avversari, risultato in ((V, P, 1.0), (P, V, 0.0)):
            for e in gruppo:
                k = k_base * coeff * (molt_nuovo if e["n"] < PRIME_SFIDE else 1.0)
                somma = sum(risultato - atteso(prima[id(e)], prima[id(a)]) for a in avversari)
                delta[id(e)] = k * somma / len(avversari)
        for e, vinta in [(e, True) for e in V] + [(e, False) for e in P]:
            e["rating"] = prima[id(e)] + delta[id(e)]
            e["n"] += 1
            e["gare"].add(b["gara"])
            e["ultima"] = b["data"]
            e["max"] = max(e["max"], e["rating"])
            e["vittorie" if vinta else "sconfitte"] += 1
            e["storico"].append([b["data"], round(e["rating"]), b["cat"], b["fase"], "V" if vinta else "P"])
    for e in E.values():
        e["elo"] = con_inattivita(e["rating"], e["ultima"], oggi.isoformat())
        e["livello"] = ("nascosto" if e["n"] < SOGLIE_SF[0] or len(e["gare"]) < GARE_MINIME_SF else
                        "provvisorio" if e["n"] < SOGLIE_SF[1] else "stabile")
    return E, prev


def testo_previsioni(prev):
    if not prev["n"]:
        return "nessun confronto da valutare"
    return (f"{prev['n']} confronti · vince il favorito {100 * prev['giuste'] / prev['n']:.1f}% · "
            f"Brier {prev['brier'] / prev['n']:.4f} · log-loss {prev['logloss'] / prev['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def persone_da_elo(E):
    """Una voce per persona, con le sue discipline (Boulder/Lead/Speed) e il suo genere."""
    P = {}
    for (disc, gen, chiave), e in E.items():
        s = P.setdefault(chiave, {"chiave": chiave, "disc": {}, "genere": gen, "nomi": Counter(),
                                  "noc": e["noc"], "id": ""})
        s["disc"][disc] = e
        s["nomi"][e["nome"]] += e["n"]
        s["id"] = s["id"] or e["id"]
        if (e["ultima"] or "") >= max((x["ultima"] or "") for x in s["disc"].values()):
            s["noc"] = e["noc"]
    for s in P.values():
        s["nome"] = s["nomi"].most_common(1)[0][0]
    return P


def abbina(P, athletes):
    """Divide gli atleti in abbinati / da creare / incerti (regole di tiro e taekwondo):
      1. pagina con lo stesso ID WC -> abbinato;
      2. una sola pagina con lo stesso nome, NOC compatibile e una disciplina dell'atleta (stesso genere)
         in Disciplina -> abbinato; se è l'unica pagina somigliante basta il nome quasi uguale con la
         disciplina, oppure il nome identico con la Disciplina vuota;
      3. nomi simili o più candidati -> incerto;  4. nessuna pagina somigliante -> da creare."""
    for r in athletes:
        r["_nome"] = parole_nome(r["nome"])
        r["_codice"] = codice_noc(r["noc"])
        r["_disc"] = {DISC_ATHLETES[d] for d in r["disc"] if d in DISC_ATHLETES}
    liberi = [r for r in athletes if not r["id"] and "/" not in r["nome"]]
    per_id = defaultdict(list)
    for r in athletes:
        if r["id"]:
            per_id[r["id"]].append(r)
    esiti, certi_per_pagina = {}, defaultdict(list)
    for chiave, s in P.items():
        if s["id"] and s["id"] in per_id:
            righe = per_id[s["id"]]
            esiti[chiave] = ({"esito": "abbinato", "page": righe[0]["page"], "motivo": "ID WC", "candidati": righe}
                             if len(righe) == 1 else
                             {"esito": "incerto", "page": None, "candidati": righe,
                              "motivo": f"ID WC presente in {len(righe)} pagine di Athletes"})
            continue
        nomi = [parole_nome(n) for n in s["nomi"]]
        disc = {(d, s["genere"]) for d in s["disc"]}
        esatti = [r for r in liberi if r["_nome"] in nomi]
        simili = [r for r in liberi if r not in esatti and any(nomi_simili(n, r["_nome"]) for n in nomi)]
        buoni = [r for r in esatti if noc_compatibili(s["noc"], r["_codice"]) and r["_disc"] & disc]
        unica = (esatti + simili)[0] if len(esatti) + len(simili) == 1 else None
        accetta, come = False, ""
        if len(buoni) == 1 and len(esatti) == 1 and not simili:
            accetta, unica = True, buoni[0]
            come = "nome + NOC + disciplina" if unica["_codice"] else "nome + disciplina (NOC vuoto in Athletes)"
        elif unica is not None and noc_compatibili(s["noc"], unica["_codice"]):
            if unica["_disc"] & disc:
                accetta, come = True, "nome quasi uguale + NOC + disciplina"
            elif not unica["_disc"] and unica in esatti:
                accetta, come = True, "nome + NOC (Disciplina vuota in Athletes)"
        if accetta:
            if unica["_codice"] and unica["_codice"] != s["noc"]:
                come += f" (AIN = {unica['_codice']})"
            esiti[chiave] = {"esito": "abbinato", "page": unica["page"], "motivo": come, "candidati": [unica]}
            certi_per_pagina[unica["page"]].append(chiave)
        elif esatti or simili:
            motivi = []
            if len(esatti) > 1:
                motivi.append(f"{len(esatti)} pagine con lo stesso nome")
            for r in esatti[:3]:
                diff = []
                if not noc_compatibili(s["noc"], r["_codice"]):
                    diff.append(f"NOC {r['_codice']}")
                if not r["_disc"] & disc:
                    diff.append("disciplina o genere diversi" if r["_disc"] else "Disciplina vuota")
                motivi.append("stesso nome" + (", ma " + " e ".join(diff) if diff else ""))
            if simili:
                motivi.append("nome simile: " + ", ".join(r["nome"] for r in simili[:3]))
            esiti[chiave] = {"esito": "incerto", "page": None, "motivo": "; ".join(motivi),
                             "candidati": esatti + simili}
        else:
            esiti[chiave] = {"esito": "da creare", "page": None, "motivo": "nessuna pagina somigliante",
                             "candidati": []}
    # due atleti abbinati alla STESSA pagina: nessuno dei due è certo
    for page, chiavi in certi_per_pagina.items():
        if len(chiavi) > 1:
            for c in chiavi:
                esiti[c].update(esito="incerto", page=None,
                                motivo=f"{len(chiavi)} atleti World Climbing abbinati alla stessa pagina")
    prese = {e["page"] for e in esiti.values() if e["esito"] == "abbinato"}
    for e in esiti.values():
        if e["esito"] == "incerto" and not e["motivo"].startswith("ID WC"):
            rimasti = [r for r in e["candidati"] if r["page"] not in prese]
            if not rimasti:
                e.update(esito="da creare", motivo="l'unica pagina somigliante è già abbinata a un altro atleta",
                         candidati=[])
            else:
                e["candidati"] = rimasti
    return esiti


# ====================================================================== USCITE
def tag(e):
    return {"stabile": "", "provvisorio": " (provvisorio)", "nascosto": " [non mostrato]"}[e["livello"]]


def scrivi_csv(percorso, intestazione, righe):
    """CSV con il punto e virgola: si apre bene con Excel in italiano."""
    with open(percorso, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def link(page_id):
    return f"https://app.notion.com/p/{(page_id or '').replace('-', '')}" if page_id else ""


def nome_athletes(nome_wc):
    """'ROGORA Laura' (World Climbing) -> 'Laura ROGORA' (formato di Athletes)."""
    parole = nome_wc.split()
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    return " ".join(altri + cognome) if cognome and altri else nome_wc


def stampa_classifiche(E, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO DI PROVA (primi {quanti} per disciplina e genere, solo ELO mostrati; più gli italiani)")
    log("=" * 78)
    for disc in DISCIPLINE:
        for gen in GENERI:
            tutte = [e for e in E.values() if e["disciplina"] == disc and e["genere"] == gen]
            if not tutte:
                continue
            lista = sorted((e for e in tutte if e["livello"] != "nascosto"), key=lambda e: -e["elo"])
            log(f"\n{disc} {gen}  ({len(lista)} con ELO mostrato su {len(tutte)})")
            for i, e in enumerate(lista, 1):
                ita = e["noc"] == "ITA"
                if i <= quanti or ita:
                    segno = "  ← Italia" if ita and i > quanti else ""
                    extra = (f"{e['vittorie']}-{e['sconfitte']} V-P" if disc == "Speed"
                             else f"migliore {e['miglior_pos']}°, podi {e['podi']}")
                    quante = (f"{e['n']:>3} sfide in {len(e['gare'])} gare" if disc == "Speed"
                              else f"{e['n']:>3} gare")
                    log(f"  {i:>3}. {e['nome'][:40]:<40} {e['noc']:<4} {e['elo']:7.0f}  "
                        f"{quante}, {extra}{tag(e)}{segno}")


def salva_elenchi(P, esiti, per_page):
    def base(c):
        s = P[c]
        elo = " · ".join(f"{d} {round(e['elo'])} ({e['n']}, {e['livello']})" for d, e in sorted(s["disc"].items()))
        return [s["nome"], s["noc"], s["id"], s["genere"], elo]
    intest = ["Nome World Climbing", "NOC", "ID WC", "Gender", "ELO (prove, livello)"]
    peso = lambda c: (-sum(e["n"] for e in P[c]["disc"].values()), P[c]["nome"])
    ab = sorted((c for c, e in esiti.items() if e["esito"] == "abbinato"), key=peso)
    dc = sorted((c for c, e in esiti.items() if e["esito"] == "da creare"), key=peso)
    inc = sorted((c for c, e in esiti.items() if e["esito"] == "incerto"), key=peso)
    scrivi_csv(CSV_ABBINATI, intest + ["Pagina Athletes", "NOC Athletes", "Come", "Link"],
               [base(c) + [per_page[esiti[c]["page"]]["nome"], per_page[esiti[c]["page"]]["noc"],
                           esiti[c]["motivo"], link(esiti[c]["page"])] for c in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes", "Disciplina da scegliere"],
               [base(c) + [nome_athletes(P[c]["nome"]),
                           ", ".join(f"{'Men' if P[c]['genere'] == 'Men' else 'Women'}'s {d}" for d in P[c]["disc"])]
                for c in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | disciplina | link)"],
               [base(c) + [esiti[c]["motivo"],
                           " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {'/'.join(r['disc']) or '-'} | "
                                       f"{link(r['page'])}" for r in esiti[c]["candidati"][:4])] for c in inc])
    return ab, dc, inc


def salva_json(E, P, esiti, classifiche, sfide, oggi):
    """sportclimbing-elo.json: dati per la futura pagina sportclimbing-performance.html (sessione 4)."""
    atleti = []
    for k, e in sorted(E.items(), key=lambda x: -x[1]["elo"]):
        atleti.append({"nome": e["nome"], "noc": e["noc"], "id_wc": e["id"] or None,
                       "disciplina": e["disciplina"], "genere": e["genere"],
                       "notion": esiti.get(k[2], {}).get("page"),
                       "elo": round(e["elo"]), "elo_max": round(e["max"]), "livello": e["livello"],
                       "prove": e["n"], "gare": len(e["gare"]), "miglior_pos": e["miglior_pos"],
                       "vittorie": e["vittorie"], "sconfitte": e["sconfitte"], "podi": e["podi"],
                       "finali": e["finali"], "ultimo": e["ultima"], "storico": e["storico"]})
    dati = {"aggiornato": oggi.isoformat(), "versione": VERSIONE,
            "regole": {"partenza": ELO_PARTENZA, "coeff_gara": COEFF_GARA,
                       "classifiche": {"k": K_CLASSIFICA, "nuovi": [MOLT_NUOVO_CL, PRIME_GARE], "soglie": SOGLIE_CL},
                       "speed": {"k": K_SFIDA, "nuovi": [MOLT_NUOVO_SF, PRIME_SFIDE], "soglie": SOGLIE_SF,
                                 "gare_minime": GARE_MINIME_SF, "esclusi": sorted(ESITI_ESCLUSI - {""}),
                                 "sconfitta": sorted(ESITI_SCONFITTA)},
                       "inattivita": {"mesi_senza_effetto": MESI_SENZA_EFFETTO, "calo_mensile": CALO}},
            "gare": [{"id": c["id"], "torneo": c["torneo"], "livello": c["livello"], "disciplina": c["disciplina"],
                      "genere": c["genere"], "data": c["data"], "atleti": len(c["atleti"])} for c in classifiche],
            "sfide": len(sfide),
            "atleti": atleti}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def salva_pagina(righe, E, P, esiti, batterie, athletes, bandiere, oggi):
    """sportclimbing-performance.json (0.3): il file COMPATTO di sportclimbing-performance.html.

    Chiavi corte per tenerlo leggero sul telefono:
      gare[i]  = [nome, livello, data]                       (una per gara, in ordine di data)
      atleti[k]: n nome «COGNOME Nome», c NOC, g "U"/"D", won (WON 🔺), q 1 = Q LA28, e età,
                 bt miglior tempo Speed (secondi), d = {"B"/"L"/"S": ELO della disciplina}
                 ELO della disciplina: v ELO, x massimo, l "s"/"p"/"h" (stabile, provvisorio, non mostrato),
                 n prove (gare per B e L, batterie per S), ng gare, w vittorie e s sconfitte (solo S),
                 u ultima gara, st [[gara, ELO dopo la gara], ...]
      pz[j]    = [atleta, gara, disciplina "B"/"L"/"S", piazzamento, turno raggiunto]
                 turno: "Q" qualifica, "S" semifinale, "F" finale (B e L);
                        Speed: "Q" o la fase raggiunta nelle eliminatorie ("1/16" … "1/2", "F3", "F")
      bat[j]   = [gara, fase, [[atleta, 1 = passa / 0 = eliminato, tempo o esito], ...]]   (batterie Speed)
    """
    codice = {"Boulder": "B", "Lead": "L", "Speed": "S"}
    fase_breve = {"Finale 3° posto": "F3", "Finale": "F"}
    # --- gare (una per evento), in ordine di data
    info_gara = {}
    for r in righe:
        g = info_gara.setdefault(r["gara"], [r.get("torneo") or r["gara"], r["livello"], r["data"]])
        g[2] = max(g[2], r["data"])
    ordine_gare = sorted(info_gara, key=lambda g: (info_gara[g][2], g))
    idx_gara = {g: i for i, g in enumerate(ordine_gare)}
    # --- persone: tutte quelle presenti nelle righe (anche senza ELO)
    persone = {}
    for r in righe:
        k = persona(r)
        p = persone.setdefault(k, {"nomi": Counter(), "noc": r["noc"], "ultima": "", "g": r["genere"]})
        p["nomi"][r["player"]] += 1
        if r["data"] >= p["ultima"]:
            p["ultima"], p["noc"] = r["data"], r["noc"] or p["noc"]
    chiavi = sorted(persone)
    idx = {k: i for i, k in enumerate(chiavi)}
    # --- dati di Athletes (solo per gli abbinati)
    per_page = {a["page"]: a for a in athletes}
    def eta(dob):
        try:
            d = dt.date.fromisoformat(dob[:10])
        except (TypeError, ValueError):
            return None
        return oggi.year - d.year - ((oggi.month, oggi.day) < (d.month, d.day))
    # --- piazzamenti: uno per atleta, gara e disciplina (turno più avanzato, piazzamento migliore)
    rango = {"Qualifica": 0, "Semifinale": 1, "Finale": 2, "Eliminatorie": 1}
    ordine_fase = {f: i for i, f in enumerate(FASI)}
    pz, miglior_tempo = {}, {}
    for r in righe:
        k, d = persona(r), codice[r["disciplina"]]
        chiave = (k, r["gara"], d)
        x = pz.setdefault(chiave, {"pos": None, "rango": -1, "turno": "Q"})
        if isinstance(r.get("piazzamento"), (int, float)):
            x["pos"] = int(r["piazzamento"]) if x["pos"] is None else min(x["pos"], int(r["piazzamento"]))
        t = r.get("turno") or ""
        if rango.get(t, -1) > x["rango"]:
            x["rango"] = rango[t]
            x["turno"] = {"Semifinale": "S", "Finale": "F"}.get(t, "Q")
        if d == "S":
            # miglior tempo Speed: punteggio della qualifica e tempi delle batterie
            tempi = [r.get("score") or ""]
            if t == "Eliminatorie":
                fasi = []
                for testo in (r.get("dettaglio") or "").split(" · "):
                    m = RE_FASE.match(testo.strip())
                    if m:
                        fasi.append(m.group("fase"))
                        tempi.append(m.group("score"))
                if fasi:
                    ultima = max(fasi, key=lambda f: ordine_fase[f])
                    x["turno"] = fase_breve.get(ultima, ultima)
            for tm in tempi:
                m = re.match(r"^\s*(\d+(?:[.,]\d+)?)", str(tm))
                if m:
                    v = float(m.group(1).replace(",", "."))
                    if 3 < v < 30 and (k not in miglior_tempo or v < miglior_tempo[k]):
                        miglior_tempo[k] = v
    righe_pz = sorted(([idx[k], idx_gara[g], d, x["pos"], x["turno"]] for (k, g, d), x in pz.items()),
                      key=lambda z: (z[1], z[2], z[3] or 999))
    # --- batterie Speed
    bat = [[idx_gara[b["gara"]], fase_breve.get(b["fase"], b["fase"]),
            [[idx[x["chiave"]], 1, x["score"]] for x in b["vincitori"]] +
            [[idx[x["chiave"]], 0, x["score"]] for x in b["sconfitti"]]] for b in batterie]
    # --- atleti
    livelli = {"stabile": "s", "provvisorio": "p", "nascosto": "h"}
    voci = []
    for k in chiavi:
        p = persone[k]
        v = {"n": p["nomi"].most_common(1)[0][0], "c": p["noc"], "g": "U" if p["g"] == "Men" else "D", "d": {}}
        for disc in DISCIPLINE:
            e = E.get((disc, p["g"], k))
            if not e:
                continue
            st = {}
            for passo in e["storico"]:                    # un punto per gara: il valore dopo l'ultima prova
                gara = passo[2].split("|")[0]
                st[idx_gara[gara]] = passo[1]
            dd = {"v": round(e["elo"]), "x": round(e["max"]), "l": livelli[e["livello"]], "n": e["n"],
                  "ng": len(e["gare"]), "u": e["ultima"], "st": sorted([g, val] for g, val in st.items())}
            if disc == "Speed":
                dd["w"], dd["s"] = e["vittorie"], e["sconfitte"]
            v["d"][codice[disc]] = dd
        if k in miglior_tempo:
            v["bt"] = miglior_tempo[k]
        pagina = per_page.get(esiti.get(k, {}).get("page") or "")
        if pagina:
            if isinstance(pagina.get("won"), (int, float)):
                v["won"] = round(pagina["won"], 2)
            if pagina.get("pass") == "Q":
                v["q"] = 1
            if eta(pagina.get("dob")) is not None:
                v["e"] = eta(pagina.get("dob"))
        voci.append(v)
    dati = {"aggiornato": oggi.isoformat(), "versione": VERSIONE,
            "regole": {"partenza": ELO_PARTENZA, "coeff_gara": COEFF_GARA,
                       "k_classifiche": K_CLASSIFICA, "k_speed": K_SFIDA,
                       "nuovi_classifiche": [MOLT_NUOVO_CL, PRIME_GARE], "nuovi_speed": [MOLT_NUOVO_SF, PRIME_SFIDE],
                       "soglie_classifiche": list(SOGLIE_CL), "soglie_speed": list(SOGLIE_SF),
                       "gare_minime_speed": GARE_MINIME_SF,
                       "inattivita": [MESI_SENZA_EFFETTO, CALO]},
            "bandiere": bandiere,
            "gare": [info_gara[g] for g in ordine_gare],
            "atleti": voci, "pz": righe_pz, "bat": bat}
    testo = json.dumps(dati, ensure_ascii=False, separators=(",", ":"))
    FILE_PAGINA.write_text(testo, encoding="utf-8")
    return len(voci), round(len(testo.encode("utf-8")) / 1024)


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes, presenti} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Sport Climbing {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'}"
        f" · data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        grezze, athletes, presenti = raw["righe"], raw["athletes"], raw.get("presenti", [])
        bandiere = raw.get("bandiere", {})
    else:
        grezze = leggi_righe()
        athletes, presenti, bandiere = leggi_athletes()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes, "presenti": presenti,
                                        "bandiere": bandiere}, ensure_ascii=False), encoding="utf-8")
    log(f"Righe lette dal db Agente Sport Climbing: {len(grezze)}")
    log(f"Pagine di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}")
    nuove = [COL_ID] + list(COL_ELO.values())
    mancano = [c for c in nuove if c not in presenti]
    log("Proprietà nuove in Athletes: " + ("tutte presenti" if not mancano else
        f"mancano {', '.join(mancano)} → nel lancio vero non scrivo in Athletes finché non vengono create"))

    # 2. classifiche e sfide
    righe, scarti = prepara_righe(grezze)
    log(f"Righe usate: {len(righe)}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    classifiche, senza_finale, senza_piazz = costruisci_classifiche(righe, oggi)
    log(f"\nBoulder e Lead: {len(classifiche)} classifiche (gara × disciplina × genere), "
        f"{sum(len(c['atleti']) for c in classifiche)} piazzamenti; righe senza Piazzamento: {senza_piazz}")
    for s in senza_finale[:20]:
        log(f"  · senza Finale: {s}")
    sfide, esclusi, esempi = costruisci_sfide(righe)
    log(f"Speed: {len(sfide)} batterie valide · per numero di atleti: "
        + ", ".join(f"{k} atleti {v}" for k, v in sorted(Counter(s['atleti'] for s in sfide).items()))
        + " · per esito: " + ", ".join(f"{k} {v}" for k, v in Counter(s['tipo'] for s in sfide).most_common()))
    for motivo, n in esclusi.most_common():
        log(f"  non usate {n}: {motivo}")
        for es in esempi.get(motivo, [])[:5]:
            log(f"      es. {es}")

    # 3. calcolo
    E_cl, prev_cl = calcola_classifiche(classifiche, oggi, verifica_da=DATA_VERIFICA)
    E_sf, prev_sf = calcola_sfide(sfide, oggi, verifica_da=DATA_VERIFICA)
    E = {**E_cl, **E_sf}
    livelli = Counter((e["disciplina"], e["livello"]) for e in E.values())
    for d in DISCIPLINE:
        log(f"{d}: atleti con ELO {sum(v for (x, _), v in livelli.items() if x == d)} · "
            f"stabili {livelli[(d, 'stabile')]} · provvisori {livelli[(d, 'provvisorio')]} · "
            f"non mostrati {livelli[(d, 'nascosto')]}")

    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (gare dal {DATA_VERIFICA}, atleti già con un ELO mostrabile)")
    log("=" * 78)
    log(f"  Boulder e Lead, regole decise (K {K_CLASSIFICA}): {testo_previsioni(prev_cl)}")
    for nome, opz in [("K 96", dict(k_base=96)), ("K 160", dict(k_base=160)),
                      ("senza coefficienti gara", dict(usa_coeff=False)),
                      ("senza moltiplicatore nuovi", dict(molt_nuovo=1.0))]:
        _, p = calcola_classifiche(classifiche, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"    variante {nome:<28} {testo_previsioni(p)}")
    log(f"  Speed, regole decise (K {K_SFIDA}): {testo_previsioni(prev_sf)}")
    for nome, opz in [("K 24", dict(k_base=24)), ("K 40", dict(k_base=40)),
                      ("senza coefficienti gara", dict(usa_coeff=False)),
                      ("cadute e false partenze escluse", dict(conta_cadute=False))]:
        _, p = calcola_sfide(sfide, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"    variante {nome:<28} {testo_previsioni(p)}")
    log("  (vince il favorito: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " a caso: 50%, Brier 0,25, log-loss 0,693)")

    # 4. abbinamento con Athletes
    P = persone_da_elo(E)
    esiti = abbina(P, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(P, esiti, per_page)
    mostrato = lambda c: any(e["livello"] != "nascosto" for e in P[c]["disc"].values())
    log("\n" + "=" * 78)
    log(f"ABBINAMENTO CON IL DB ATHLETES (Sport = {SPORT_ATHLETES})")
    log("=" * 78)
    log(f"Atleti: {len(P)} · in più discipline: {sum(1 for s in P.values() if len(s['disc']) > 1)}")
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[c]['motivo'] for c in ab))}); con ELO mostrato: "
        f"{sum(1 for c in ab if mostrato(c))}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for c in dc if mostrato(c))}")
    log(f"Incerti: {len(inc)}; con ELO mostrato: {sum(1 for c in inc if mostrato(c))}")
    for c in inc[:60]:
        log(f"  · {P[c]['nome']} ({P[c]['noc']}) → {esiti[c]['motivo']}")
    log("Da creare con ELO mostrato e NOC ITA: " + (", ".join(
        P[c]["nome"] for c in dc if mostrato(c) and P[c]["noc"] == "ITA") or "nessuno"))

    stampa_classifiche(E)
    salva_json(E, P, esiti, classifiche, sfide, oggi)
    n_pag, kb = salva_pagina(righe, E, P, esiti, sfide, athletes, bandiere, oggi)
    log(f"{FILE_PAGINA.name}: {n_pag} atleti per la pagina, {kb} KB")
    log(f"\n{FILE_JSON.name}: {len(E)} voci, {len(classifiche)} classifiche, {len(sfide)} batterie Speed")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0
    if mancano:
        log(f"\nLancio vero: in Athletes mancano {', '.join(mancano)}. Nessuna scrittura (crearle prima).")
        return 1

    # 5. scrittura (solo Athletes; solo ELO e ID WC vuoti; solo abbinati)
    log("\n" + "=" * 78)
    log("SCRITTURA IN ATHLETES")
    log("=" * 78)
    aggiornate = invariate = errori = 0
    for c in ab:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia.")
            return 1
        riga = per_page[esiti[c]["page"]]
        nuovi = {}
        for d, e in P[c]["disc"].items():
            elo = round(e["elo"])
            vecchio = riga["elo"].get(d)
            if vecchio is None or round(vecchio) != elo:
                nuovi[COL_ELO[d]] = elo
        if not riga["id"] and P[c]["id"]:
            nuovi[COL_ID] = P[c]["id"]
        if not nuovi:
            invariate += 1
            continue
        try:
            aggiorna_riga(riga, nuovi)
            aggiornate += 1
            time.sleep(PAUSA_NOTION)
        except RuntimeError as err:
            log(f"  Errore su {riga['nome']}: {err}")
            errori += 1
    log(f"Pagine aggiornate: {aggiornate} · invariate: {invariate} · errori: {errori} · "
        f"incerti non scritti: {len(inc)} · da creare non scritti: {len(dc)} · minuti: {minuti():.0f}")
    return 1 if errori else 0


if __name__ == "__main__":
    codice = 1
    try:
        codice = main()
    except SystemExit as e:
        codice = e.code if isinstance(e.code, int) else 1
        if not isinstance(e.code, int):
            log(str(e.code))
    except Exception:                    # qualsiasi errore: lo scrivo nel rapporto
        import traceback
        log(traceback.format_exc())
    finally:
        FILE_RAPPORTO.write_text("\n".join(_righe_log) + "\n", encoding="utf-8")
    sys.exit(codice)
