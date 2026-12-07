#!/usr/bin/env python3
"""ELO Archery (scheda 69) – repo map-q-la28

Versione 0.1 (07/12/2026)

Che cosa fa
-----------
1. Legge da Notion gli incontri del db "🏹 Agente Archery" (scritti dall'agente, scheda 68).
2. Calcola un rating ELO per ogni arciere (o squadra nazionale) IN OGNI CATEGORIA: ricurvo e
   compound, uomini e donne, individuale, squadre e mixed team (10 categorie). Regole decise con
   Gualtiero il 07/12/2026:
     - tutti partono da 1500; probabilità attesa E = 1 / (1 + 10^((Rb - Ra)/400));
     - gli incontri sono elaborati in ordine di data, gara e turno (dal primo turno alla finale);
     - dopo ogni incontro il vincitore guadagna e lo sconfitto perde K × peso gara × (1 - E),
       con K = 16 e K × 1,5 nei primi 8 incontri dell'arciere (il rating si assesta prima);
     - pesi gara: Giochi Olimpici 1,4 · Mondiali 1,3 · Finale Coppa del Mondo 1,2 ·
       continentali 1,05 · Coppa del Mondo 1 · Giochi multisport 1;
     - NOVITÀ proposta da Claude e approvata da Gualtiero: anche la QUALIFICA conta. Prima degli
       scontri di una gara, ogni arciere "batte" tutti quelli che si sono qualificati dietro di lui
       (colonne Seed 1/Seed 2 = posizione in qualifica), con K_Q = 160 × peso gara diviso per
       (partecipanti - 1): ogni arciere muove al massimo circa 160 punti in tutta la qualifica.
       Nel collaudo sui 5.592 incontri veri il favorito vince il 65% degli incontri invece del 58%;
     - esclusi gli incontri a tavolino (DNS, DNF, DSQ, DQB...): restano solo Set, Totale, Shoot-off;
     - inattività come gli altri sport: 6 mesi senza effetto, poi -2% al mese verso 1500.
3. Misura quanto bene l'ELO prevede i vincitori e lo confronta con alcune varianti.
4. Abbina gli arcieri a una riga del db Athletes (Sport = Archery):
     ABBINATI (per ID WA, oppure nome + NOC + genere) · DA CREARE (lo script NON crea righe) · INCERTI.
5. In "Solo prova" (DRY_RUN=true) NON scrive nulla su Notion: stampa elenchi, classifiche e
   statistiche, salva i CSV e i due json delle pagine negli Artifacts.
6. Nel lancio vero scrive in Athletes, SOLO per gli abbinati:
     - "ELO Arc" (l'unico campo che viene riscritto): ELO individuale nella divisione dell'atleta
       (ricurvo se in Athletes ha una disciplina del ricurvo, altrimenti compound);
     - "ID WA" solo dove è vuoto;
   e salva archery-performance.json e archery-risultati.json (il workflow li mette nel repository).
7. Per la pagina legge da Athletes anche "WON 🔺" (formula), "🎟️Pass LA28" e "DOB" (solo lettura).

REGOLA FONDAMENTALE (README regola 10): nessuna operazione su Athletes elimina dati.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO Arc" e "ID WA".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_archery.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_archery.py      lancio vero
  python elo_archery.py --da-raw dati.json                   collaudo con dati salvati (non tocca Notion)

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

AVVIO = time.monotonic()
CARTELLA = Path(__file__).resolve().parent
VERSIONE = "0.1"

# ====================================================================== IMPOSTAZIONI
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script del repo map-q-la28
DS_ARC = "42af48c9-aad9-8148-ae97-000b3be5fc93"        # data source del db "🏹 Agente Archery"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"   # data source del db Athletes
NOMI_DB = {DS_ARC: "🏹 Agente Archery", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Archery (scheda 68 §7). 1 = vincitore, 2 = sconfitto.
COL_R = {"uid": "ID univoco", "p1": "Player 1", "p2": "Player 2", "noc1": "NOC 1", "noc2": "NOC 2",
         "id1": "ID WA 1", "id2": "ID WA 2", "comp1": "Componenti 1", "comp2": "Componenti 2",
         "gender": "Gender", "cat": "Categoria", "score": "Score", "set": "Set", "so": "Shoot-off",
         "dec": "Decisione", "turno": "Turno", "data": "Data", "livello": "Livello", "torneo": "Torneo",
         "seed1": "Seed 1", "seed2": "Seed 2"}
# Proprietà di Athletes (nomi ESATTI). "ELO Arc" e "ID WA" create da Claude il 07/12/2026 (scheda 69).
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "id_wa": "ID WA", "elo": "ELO Arc",
         "won": "WON 🔺", "pass": "🎟️Pass LA28", "dob": "DOB"}       # ultime tre: solo lettura
COLONNE_NUOVE_A = {"ID WA", "ELO Arc"}
SPORT_ATHLETES = "Archery"                   # valore di Sport in Athletes (verificato il 07/12/2026)
SCRIVIBILI_SEMPRE = {"ELO Arc"}
SCRIVIBILI_SE_VUOTI = {"ID WA"}

# --- regole di calcolo (decise con Gualtiero il 07/12/2026) ---
ELO_PARTENZA = 1500
K_BASE = 16                                  # incontri (scelto nel collaudo: con la qualifica, 16 è il migliore)
K_QUALIFICA = 160                            # qualifica: massimo spostamento circa ±160 × peso gara
USA_QUALIFICA = True
COEFF_LIVELLO = {"Giochi Olimpici": 1.4, "Campionati del Mondo": 1.3, "Finale Coppa del Mondo": 1.2,
                 "Campionati continentali": 1.05, "Coppa del Mondo": 1.0, "Giochi multisport": 1.0}
SOGLIA_NUOVO = 8                             # nei primi 8 incontri dell'arciere il K si moltiplica per...
MOLT_NUOVO = 1.5                             # ... 1,5 (regola di Gualtiero)
DECISIONI_GIOCATE = {"Set", "Totale", "Shoot-off"}   # tutto il resto è a tavolino ed è escluso
USA_INATTIVITA = True
MESI_SENZA_EFFETTO = 6
CALO_MENSILE = 0.02
# Soglie per mostrare l'ELO: nell'arco gli incontri per gara sono pochi (da 1 a 6), conta il numero di gare
SOGLIA_GARE_PROVVISORIO = 3
SOGLIA_GARE_STABILE = 6
MIN_INCONTRI = 3
DATA_VERIFICA = "2026-04-01"                 # da qui si misura la bontà delle previsioni
MIN_PRECEDENTI = 6                           # ... solo tra arcieri con almeno 6 incontri alle spalle

CATEGORIE = ["Recurve Men", "Recurve Women", "Compound Men", "Compound Women",
             "Recurve Men Team", "Recurve Women Team", "Recurve Mixed Team",
             "Compound Men Team", "Compound Women Team", "Compound Mixed Team"]
INDIVIDUALI = CATEGORIE[:4]
# categorie nel programma di LA28 [DA VERIFICARE in 03_qualificazioni.md]
OLIMPICHE = {"Recurve Men", "Recurve Women", "Recurve Men Team", "Recurve Women Team",
             "Recurve Mixed Team", "Compound Mixed Team"}

# Turno -> numero di fase dell'API World Archery (1/n): 0 finale, 1 bronzo, 2 semifinali, 4 quarti...
def fase_di(turno):
    fissi = {"Finale": 0, "Finale 3° posto": 1, "Semifinale": 2, "Quarti di finale": 4}
    if turno in fissi:
        return fissi[turno]
    m = re.search(r"(\d+)", turno or "")
    return int(m.group(1)) // 2 if m else 99


def inizio_fase(fase):
    """Primo numero di 'MatchNo' della fase nel tabellone World Archery (serve alla pagina dei risultati).
    Finale 0-1, bronzo 2-3, semifinali 4-7, quarti 8-15, ottavi 16-31, 1/16 32-63, 1/32 64-127...
    Le fasi 1/12, 1/24, 1/48 stanno dentro il tabellone più grande successivo (1/16, 1/32, 1/64)."""
    if fase <= 1:
        return 2 * fase
    return 2 * (1 << math.ceil(math.log2(fase)))


NEUTRALI = {"AIN": {"RUS", "BLR"}}
RE_DISCIPLINA = re.compile(r"^\W*(Men|Women)'?s?\s+(Recurve|Compound)", re.I)

PAUSA_NOTION = 0.35
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 165)
LIMITE_NOTION = 10000

FILE_PERF = CARTELLA / "archery-performance.json"
FILE_RIS = CARTELLA / "archery-risultati.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_archery.txt"
CSV_ABBINATI = CARTELLA / "archery_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "archery_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "archery_elo_incerti.csv"

# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_archery.txt."""
    print(testo, flush=True)
    _righe_log.append(str(testo))


def minuti():
    return (time.monotonic() - AVVIO) / 60


# ====================================================================== NOTION
def chiama(metodo, percorso, corpo=None):
    """Chiamata all'API di Notion; riprova se Notion è occupato (429) o in errore (5xx)."""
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
        except (urllib.error.URLError, TimeoutError) as errore:
            if tentativo < 5:
                time.sleep(2 ** tentativo)
                continue
            raise RuntimeError(f"Notion non raggiungibile: {errore}")


def valore(p):
    """Valore semplice di una proprietà Notion (testo, select, numero, data, multi-select, formula)."""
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
    if t == "formula":
        f = p["formula"] or {}
        return f.get(f.get("type"))
    return None


def interroga(ds, filtro=None):
    """Tutte le righe di un data source (100 alla volta)."""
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
            return pagine
        cursore = r["next_cursor"]


def colonne_db(ds):
    return chiama("GET", f"data_sources/{ds}")["properties"]


def leggi_incontri():
    """Incontri del db Agente Archery, letti per Categoria (10 ricerche) per il limite delle 10.000 righe."""
    props = colonne_db(DS_ARC)
    mancanti = [c for c in COL_R.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "{NOMI_DB[DS_ARC]}" non trovo le colonne: {", ".join(mancanti)}')
    incontri, visti = [], set()
    for cat in CATEGORIE:
        pagine = interroga(DS_ARC, {"property": COL_R["cat"], "select": {"equals": cat}})
        if len(pagine) >= LIMITE_NOTION:
            sys.exit(f"ERRORE: {cat}: {len(pagine)} righe, è il limite di Notion. Va divisa ancora la lettura.")
        for pg in pagine:
            if pg["id"] in visti:
                continue
            visti.add(pg["id"])
            p = pg["properties"]
            riga = {k: valore(p.get(c)) for k, c in COL_R.items()}
            for k in riga:                       # testi vuoti al posto di None (tranne i seed, numeri)
                if riga[k] is None and not k.startswith("seed"):
                    riga[k] = ""
            incontri.append(riga)
        log(f"  letti {cat}: {len(pagine)} incontri")
    return incontri


def leggi_athletes():
    """Arcieri in Athletes. Restituisce (righe, colonne nuove mancanti, bandiere {"ITA": "🇮🇹"})."""
    props = colonne_db(DS_ATHLETES)
    base = [COL_A[k] for k in ("nome", "sport", "noc", "disc")]
    mancanti_base = [c for c in base if c not in props]
    if mancanti_base:
        sys.exit(f'ERRORE: in Athletes non trovo le colonne: {", ".join(mancanti_base)}')
    nuove_mancanti = sorted(c for c in COLONNE_NUOVE_A if c not in props)
    bandiere = {}
    for o in ((props.get(COL_A["noc"]) or {}).get("select") or {}).get("options", []):
        m = re.match(r"^(.*?)([A-Z]{3})\s*$", o.get("name", ""))
        if m and m.group(1).strip():
            bandiere[m.group(2)] = m.group(1).strip()
    atleti = []
    for pg in interroga(DS_ATHLETES, {"property": COL_A["sport"], "select": {"equals": SPORT_ATHLETES}}):
        p = pg["properties"]
        atleti.append({"page": pg["id"].replace("-", ""), "nome": valore(p.get(COL_A["nome"])) or "",
                       "noc": valore(p.get(COL_A["noc"])) or "", "disc": valore(p.get(COL_A["disc"])) or [],
                       "id_wa": (valore(p.get(COL_A["id_wa"])) or "").strip() if COL_A["id_wa"] in props else "",
                       "elo": valore(p.get(COL_A["elo"])) if COL_A["elo"] in props else None,
                       "won": valore(p.get(COL_A["won"])), "q": valore(p.get(COL_A["pass"])) == "Q",
                       "dob": valore(p.get(COL_A["dob"])) or ""})
    return atleti, nuove_mancanti, bandiere


def aggiorna_riga(atleta, nuovi):
    """Scrive in una riga ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID WA" quando la cella contiene già qualcosa."""
    props = {}
    for col, val in nuovi.items():
        if col in SCRIVIBILI_SEMPRE:
            props[col] = {"number": val}
        elif col in SCRIVIBILI_SE_VUOTI:
            if atleta["id_wa"]:
                continue
            props[col] = {"rich_text": [{"text": {"content": str(val)}}]}
        else:
            raise RuntimeError(f"tentativo di scrivere la colonna non ammessa '{col}': bloccato")
    if props:
        chiama("PATCH", f"pages/{atleta['page']}", {"properties": props})
    return bool(props)


# ====================================================================== NOMI (come il taekwondo)
def senza_accenti(testo):
    t = unicodedata.normalize("NFKD", testo or "")
    return "".join(c for c in t if not unicodedata.combining(c))


def pulisci_nome(nome):
    """Toglie da un nome di Athletes i simboli aggiunti a mano (medaglie in apice, emoji)."""
    buone = []
    for parola in (nome or "").split():
        if all(unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo") or c in "'-’." for c in parola):
            buone.append(parola)
    return " ".join(buone)


def chiave_nome(nome):
    t = senza_accenti(pulisci_nome(nome)).upper()
    t = re.sub(r"[^A-Z ]+", " ", t)
    return " ".join(t.split())


def parti_nome(nome):
    """(COGNOME, Nome, parole in ordine alfabetico), normalizzati. Il cognome si riconosce dalle
    MAIUSCOLE: vale per 'COGNOME Nome' (agente) e per 'Nome COGNOME' (Athletes)."""
    parole = [p for p in re.sub(r"[^\w'’ -]+", " ", pulisci_nome(nome)).split() if p]
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    if not cognome or not altri:
        cognome, altri = parole, []
    c = chiave_nome("".join(cognome))
    n = chiave_nome("".join(altri))
    insieme = "".join(sorted(chiave_nome(p) for p in parole))
    return c.replace(" ", ""), n.replace(" ", ""), insieme.replace(" ", "")


def codice_noc(valore_noc):
    m = re.search(r"([A-Z]{3})\s*$", valore_noc or "")
    return m.group(1) if m else ""


def simile(x, y):
    return difflib.SequenceMatcher(None, x, y).ratio() if x and y else 0.0


# ====================================================================== PREPARAZIONE
def squadra(cat):
    return cat not in INDIVIDUALI


def chiave_entita(m, lato):
    """Chi è il concorrente: nelle gare individuali l'arciere (ID WA, oppure nome + NOC),
    nelle squadre la nazione. L'ELO è sempre DENTRO la categoria (es. 'Recurve Men|13418')."""
    if squadra(m["cat"]):
        return f"{m['cat']}|{m['noc' + lato]}"
    ida = (m["id" + lato] or "").strip()
    return f"{m['cat']}|{ida}" if ida else f"{m['cat']}|N:{chiave_nome(m['p' + lato])}|{m['noc' + lato]}"


def gara_di(uid):
    return (uid or "").split("|")[0]


def numero_seed(x):
    try:
        v = int(float(x))
        return v if v > 0 else None
    except (TypeError, ValueError):
        return None


def prepara(incontri):
    """Tiene gli incontri utilizzabili e li raggruppa per gara e categoria ("evento").
    Restituisce (eventi in ordine di data, scarti per motivo)."""
    scarti, eventi = Counter(), {}
    for m in incontri:
        if m["cat"] not in CATEGORIE:
            scarti[f"categoria sconosciuta '{m['cat']}'"] += 1
            continue
        if m["livello"] not in COEFF_LIVELLO:
            scarti[f"Livello sconosciuto '{m['livello']}'"] += 1
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["data"] or ""):
            scarti["data mancante"] += 1
            continue
        a, b = chiave_entita(m, "1"), chiave_entita(m, "2")
        if a == b:
            scarti["stesso concorrente nei due lati"] += 1
            continue
        g = gara_di(m["uid"])
        ev = eventi.setdefault((g, m["cat"]), {"gara": g, "cat": m["cat"], "data": m["data"], "livello": m["livello"],
                                               "torneo": m["torneo"], "incontri": [], "seed": {}})
        ev["data"] = max(ev["data"], m["data"])
        m = dict(m, a=a, b=b, fase=fase_di(m["turno"]), giocato=m["dec"] in DECISIONI_GIOCATE)
        ev["incontri"].append(m)
        for chiave, s in ((a, m.get("seed1")), (b, m.get("seed2"))):
            s = numero_seed(s)
            if s and chiave not in ev["seed"]:
                ev["seed"][chiave] = s
    ordinati = sorted(eventi.values(), key=lambda e: (e["data"], e["gara"], CATEGORIE.index(e["cat"])))
    for e in ordinati:          # dentro la gara: dal primo turno alla finale (fase più alta prima)
        e["incontri"].sort(key=lambda m: (-m["fase"], m["uid"]))
    return ordinati, scarti


# ====================================================================== CALCOLO ELO
def con_inattivita(rating, ultima, giorno, attiva=True):
    if not (USA_INATTIVITA and attiva) or not ultima:
        return rating
    d1, d2 = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi_fermo = (d2.year - d1.year) * 12 + (d2.month - d1.month) - (1 if d2.day < d1.day else 0)
    mesi_calo = mesi_fermo - MESI_SENZA_EFFETTO
    if mesi_calo <= 0:
        return rating
    return ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO_MENSILE) ** mesi_calo


def atteso(r_io, r_avv):
    return 1 / (1 + 10 ** ((r_avv - r_io) / 400))


def calcola_elo(eventi, oggi, k_base=K_BASE, k_qual=None, coeff=None, verifica_da=None, inattivita=True):
    """ELO di tutti i concorrenti, evento dopo evento.

    Restituisce (schede per concorrente, statistiche delle previsioni, ELO a inizio gara).
    ELO a inizio gara: {(gara, cat): {concorrente: [ELO, livello 'n'/'p'/'s']}} per la pagina dei risultati.
    """
    k_qual = (K_QUALIFICA if USA_QUALIFICA else 0) if k_qual is None else k_qual
    coeff = coeff or COEFF_LIVELLO
    A = {}
    prev = {"n": 0, "giuste": 0, "brier": 0.0, "logloss": 0.0}
    inizio_gara = {}

    def scheda(chiave, m, lato):
        a = A.get(chiave)
        if a is None:
            a = A[chiave] = {"chiave": chiave, "cat": m["cat"], "nome": "", "noc": "", "id": "", "comp": "",
                             "rating": float(ELO_PARTENZA), "n": 0, "v": 0, "ultima": None, "gare": [],
                             "storico": [], "max": float(ELO_PARTENZA)}
        a["nome"] = m["p" + lato] or a["nome"]          # tengo i dati più recenti
        a["noc"] = m["noc" + lato] or a["noc"]
        if not squadra(m["cat"]):
            a["id"] = (m["id" + lato] or "").strip() or a["id"]
        else:
            a["comp"] = m["comp" + lato] or a["comp"]
        return a

    for ev in eventi:
        k_ev = coeff[ev["livello"]]
        # 0. chi partecipa, con il calo per inattività fino all'inizio della gara
        partecipanti = {}
        for m in ev["incontri"]:
            for chiave, lato in ((m["a"], "1"), (m["b"], "2")):
                a = scheda(chiave, m, lato)
                if chiave not in partecipanti:
                    a["rating"] = con_inattivita(a["rating"], a["ultima"], ev["data"], inattivita)
                    partecipanti[chiave] = a
        inizio_gara[(ev["gara"], ev["cat"])] = {
            c: [round(a["rating"]), livello_elo(a["n"], len(a["gare"]), lettera=True)] for c, a in partecipanti.items()}
        # 1. qualifica: ogni arciere "batte" chi si è qualificato dietro di lui
        seed = sorted(((s, c) for c, s in ev["seed"].items() if c in partecipanti))
        nq = len(seed)
        if k_qual and nq > 1:
            k = k_qual * k_ev / (nq - 1)
            delta = defaultdict(float)
            for i in range(nq):
                for j in range(i + 1, nq):
                    ci, cj = seed[i][1], seed[j][1]
                    e = atteso(A[ci]["rating"], A[cj]["rating"])
                    delta[ci] += k * (1 - e)
                    delta[cj] -= k * (1 - e)
            for c, d in delta.items():
                A[c]["rating"] += d
        # 2. scontri diretti, dal primo turno alla finale
        for m in ev["incontri"]:
            if not m["giocato"]:
                continue                                  # a tavolino: non conta
            w, l = A[m["a"]], A[m["b"]]
            rw, rl = w["rating"], l["rating"]
            e_w = atteso(rw, rl)
            if verifica_da and ev["data"] >= verifica_da and w["n"] >= MIN_PRECEDENTI and l["n"] >= MIN_PRECEDENTI:
                prev["n"] += 1
                prev["giuste"] += 1 if e_w > 0.5 else (0.5 if e_w == 0.5 else 0)
                prev["brier"] += (1 - e_w) ** 2
                prev["logloss"] += -math.log(max(e_w, 1e-9))
            for x, r_io, r_avv, s in ((w, rw, rl, 1), (l, rl, rw, 0)):
                k = k_base * k_ev * (MOLT_NUOVO if x["n"] < SOGLIA_NUOVO else 1)
                x["rating"] = r_io + k * (s - atteso(r_io, r_avv))
                x["n"] += 1
                x["v"] += s
        # 3. fine gara: storico, gare, massimo
        for a in partecipanti.values():
            a["ultima"] = ev["data"]
            if ev["gara"] not in a["gare"]:
                a["gare"].append(ev["gara"])
            a["max"] = max(a["max"], a["rating"])
            a["storico"].append([ev["data"], round(a["rating"]), ev["gara"]])

    for a in A.values():
        a["elo"] = con_inattivita(a["rating"], a["ultima"], oggi.isoformat(), inattivita)
        a["n_gare"] = len(a["gare"])
        a["livello"] = livello_elo(a["n"], a["n_gare"])
    return A, prev, inizio_gara


def livello_elo(n, gare, lettera=False):
    """'nascosto' / 'provvisorio' / 'stabile' secondo le soglie (con lettera=True: 'n' / 'p' / 's')."""
    if n < MIN_INCONTRI or gare < SOGLIA_GARE_PROVVISORIO:
        liv = "nascosto"
    else:
        liv = "provvisorio" if gare < SOGLIA_GARE_STABILE else "stabile"
    return {"nascosto": "n", "provvisorio": "p", "stabile": "s"}[liv] if lettera else liv


def testo_previsioni(prev):
    if not prev["n"]:
        return "nessun incontro da valutare"
    return (f"{prev['n']} incontri · favorito vincente {100 * prev['giuste'] / prev['n']:.1f}% · "
            f"Brier {prev['brier'] / prev['n']:.4f} · log-loss {prev['logloss'] / prev['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def info_athletes(disc):
    """Discipline di una riga di Athletes -> (generi, divisioni) dell'arco.
    'Men's Recurve Individual' -> ({'Men'}, {'Recurve'}); 'Compound Mixed Team' -> (set(), {'Compound'})."""
    generi, divisioni = set(), set()
    for d in disc:
        d = (d or "").strip()
        m = RE_DISCIPLINA.match(d)
        if m:
            generi.add("Men" if m.group(1).lower() == "men" else "Women")
            divisioni.add(m.group(2).capitalize())
        elif re.search(r"compound", d, re.I):
            divisioni.add("Compound")
        elif re.search(r"recurve", d, re.I):
            divisioni.add("Recurve")
    return generi, divisioni


def persone_individuali(A):
    """Raggruppa le schede individuali per persona (un arciere può avere più categorie, raro)."""
    P = defaultdict(list)
    for a in A.values():
        if a["cat"] in INDIVIDUALI:
            P[a["id"] or a["chiave"].split("|", 1)[1]].append(a)
    return P


def abbina(P, athletes):
    """Divide le persone in abbinati / da creare / incerti. persona -> {"esito", "page", "motivo", "candidati"}."""
    per_id = defaultdict(list)
    for r in athletes:
        if r["id_wa"]:
            per_id[r["id_wa"]].append(r)
    liberi = []
    for r in athletes:
        r["_gen"], r["_div"] = info_athletes(r["disc"])
        if r["id_wa"]:
            continue
        r["_c"], r["_n"], r["_ins"] = parti_nome(r["nome"])
        r["_codice"] = codice_noc(r["noc"])
        liberi.append(r)
    esiti, certi_per_riga = {}, defaultdict(list)
    for pid, schede in P.items():
        a = max(schede, key=lambda x: x["n"])
        genere = "Men" if a["cat"].endswith("Men") else "Women"
        if a["id"] and per_id.get(a["id"]):
            righe = per_id[a["id"]]
            esiti[pid] = ({"esito": "abbinato", "page": righe[0]["page"], "motivo": "ID WA", "candidati": righe}
                          if len(righe) == 1 else
                          {"esito": "incerto", "page": None, "candidati": righe,
                           "motivo": f"ID WA presente in {len(righe)} righe di Athletes"})
            continue
        nocs = {a["noc"]}
        for neutro, paesi in NEUTRALI.items():
            if neutro in nocs:
                nocs |= paesi
        c, n, ins = parti_nome(a["nome"])
        esatti, simili = [], []
        for r in liberi:
            if (c == r["_c"] and n == r["_n"]) or (ins and ins == r["_ins"]):
                esatti.append(r)
            elif c == r["_c"] and (not n or not r["_n"] or n.startswith(r["_n"]) or r["_n"].startswith(n)
                                   or simile(n, r["_n"]) >= 0.75):
                simili.append(r)
            elif simile(c + n, r["_c"] + r["_n"]) >= 0.9:
                simili.append(r)
        buoni = [r for r in esatti if (r["_codice"] in nocs or not r["_codice"])
                 and (not r["_gen"] or genere in r["_gen"])]
        if len(buoni) == 1 and len(esatti) == 1:
            esiti[pid] = {"esito": "abbinato", "page": buoni[0]["page"],
                          "motivo": "nome + NOC" if buoni[0]["_codice"] else "nome (NOC vuoto in Athletes)",
                          "candidati": buoni}
            certi_per_riga[buoni[0]["page"]].append(pid)
        elif esatti or simili:
            motivi = []
            for r in esatti:
                diff = []
                if r["_codice"] and r["_codice"] not in nocs:
                    diff.append(f"NOC {r['_codice']}")
                if r["_gen"] and genere not in r["_gen"]:
                    diff.append("genere diverso")
                motivi.append("stesso nome" + (", ma " + " e ".join(diff) if diff else ""))
            if len(esatti) > 1:
                motivi.insert(0, f"{len(esatti)} righe con lo stesso nome")
            if simili:
                motivi.append("nome simile: " + ", ".join(r["nome"] for r in simili[:3]))
            esiti[pid] = {"esito": "incerto", "page": None, "motivo": "; ".join(motivi), "candidati": esatti + simili}
        else:
            esiti[pid] = {"esito": "da creare", "page": None, "motivo": "nessuna riga somigliante", "candidati": []}
    for page, pids in certi_per_riga.items():
        if len(pids) > 1:
            for pid in pids:
                esiti[pid].update(esito="incerto", page=None,
                                  motivo=f"{len(pids)} arcieri con lo stesso nome sulla stessa riga")
    prese = {e["page"] for e in esiti.values() if e["esito"] == "abbinato"}
    for e in esiti.values():
        if e["esito"] != "incerto" or e["motivo"].startswith("ID WA"):
            continue
        rimasti = [r for r in e["candidati"] if r["page"] not in prese]
        if not rimasti:
            e.update(esito="da creare", motivo="l'unica riga somigliante è già abbinata a un altro arciere", candidati=[])
        else:
            e["candidati"] = rimasti
    return esiti


def scheda_per_athletes(schede, riga):
    """Quale ELO scrivere in 'ELO Arc': la categoria individuale nella divisione della riga di Athletes
    (ricurvo se ha una disciplina del ricurvo, altrimenti compound); a parità, quella con più incontri."""
    div = riga.get("_div") or set()
    preferita = "Recurve" if "Recurve" in div or not div else "Compound"
    adatte = [a for a in schede if a["cat"].startswith(preferita)] or schede
    return max(adatte, key=lambda a: a["n"])


# ====================================================================== USCITE
def scrivi_csv(percorso, intestazione, righe):
    with open(percorso, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def link(page_id):
    return f"https://app.notion.com/p/{(page_id or '').replace('-', '')}" if page_id else ""


def nome_athletes(nome):
    """'TEMIÑO MEDIEL Andres' (agente) -> 'Andres TEMIÑO MEDIEL' (formato di Athletes)."""
    parole = nome.split()
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    return " ".join(altri + cognome) if cognome and altri else nome


def salva_elenchi(P, esiti, per_page):
    def base(pid):
        a = max(P[pid], key=lambda x: x["n"])
        return [a["id"], a["nome"], a["noc"], a["cat"], round(a["elo"]), a["n"], a["n_gare"], a["livello"]]
    intest = ["ID WA", "Nome", "NOC", "Categoria", "ELO", "Incontri", "Gare", "Livello"]
    ordina = lambda pid: (-max(x["n"] for x in P[pid]), pid)
    ab = sorted((p for p, e in esiti.items() if e["esito"] == "abbinato"), key=ordina)
    dc = sorted((p for p, e in esiti.items() if e["esito"] == "da creare"), key=ordina)
    inc = sorted((p for p, e in esiti.items() if e["esito"] == "incerto"), key=ordina)
    scrivi_csv(CSV_ABBINATI, intest + ["Riga Athletes", "NOC Athletes", "Come", "Link"],
               [base(p) + [per_page[esiti[p]["page"]]["nome"], per_page[esiti[p]["page"]]["noc"],
                           esiti[p]["motivo"], link(esiti[p]["page"])] for p in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes"],
               [base(p) + [nome_athletes(max(P[p], key=lambda x: x["n"])["nome"])] for p in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | disciplina | link)"],
               [base(p) + [esiti[p]["motivo"],
                           " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {'/'.join(r['disc']) or '-'} | "
                                       f"{link(r['page'])}" for r in esiti[p]["candidati"][:4])] for p in inc])
    return ab, dc, inc


def eta(dob, oggi):
    try:
        d = dt.date.fromisoformat(dob[:10])
    except (TypeError, ValueError):
        return None
    return oggi.year - d.year - ((oggi.month, oggi.day) < (d.month, d.day))


def salva_json(A, eventi, inizio_gara, P, esiti, per_page, bandiere, oggi):
    """Scrive archery-performance.json e archery-risultati.json (le due pagine HTML).

    Per stare leggeri i file usano elenchi di numeri invece di nomi ripetuti:
      gare[i]     = [ID World Archery, nome della gara, livello, data (ultimo giorno)]
      categorie, turni, decisioni = elenchi di testi; nei dati c'è la posizione nell'elenco
      atleti[k]   = un concorrente (arciere o squadra) IN UNA CATEGORIA, chiavi corte spiegate sotto
    Gli incontri sono TUTTI, anche quelli a tavolino (servono ai tabelloni e ai piazzamenti);
    le pagine sanno che quelli non contano nell'ELO.
    """
    turni = ["Tabellone da 128", "Tabellone da 96", "Tabellone da 64", "Tabellone da 48", "Tabellone da 32",
             "Tabellone da 24", "Tabellone da 16", "Quarti di finale", "Semifinale", "Finale 3° posto", "Finale"]
    for ev in eventi:
        for m in ev["incontri"]:
            if m["turno"] not in turni:
                turni.insert(0, m["turno"])
    gare = {}
    for ev in eventi:
        g = gare.setdefault(ev["gara"], [int(ev["gara"]) if ev["gara"].isdigit() else ev["gara"], ev["torneo"],
                                         ev["livello"], ev["data"]])
        g[3] = max(g[3], ev["data"])
    elenco_gare = sorted(gare.values(), key=lambda g: (g[3], str(g[0])))
    ig = {str(g[0]): i for i, g in enumerate(elenco_gare)}
    decisioni = sorted({m["dec"] for ev in eventi for m in ev["incontri"]})
    # concorrenti numerati
    chiavi = sorted(A, key=lambda c: (CATEGORIE.index(A[c]["cat"]), -A[c]["elo"]))
    ik = {c: i for i, c in enumerate(chiavi)}
    lettera = {"stabile": "s", "provvisorio": "p", "nascosto": "h"}
    dati_athletes = {}
    for pid, e in esiti.items():
        if e["esito"] == "abbinato":
            for a in P[pid]:
                dati_athletes[a["chiave"]] = per_page[e["page"]]
    atleti = []
    for c in chiavi:
        a = A[c]
        x = {"n": a["nome"], "c": a["noc"], "k": CATEGORIE.index(a["cat"]), "v": round(a["elo"]),
             "l": lettera[a["livello"]] if a["n"] else "-", "x": round(a["max"]), "i": a["n"], "w": a["v"],
             "ng": a["n_gare"], "u": a["ultima"]}
        if a["id"]:
            x["id"] = a["id"]
        if a["comp"]:
            x["cp"] = a["comp"]
        if a["livello"] != "nascosto" and a["n"]:
            x["st"] = [[ig[s[2]], s[1]] for s in a["storico"] if s[2] in ig]
        riga = dati_athletes.get(c)
        if riga:
            if isinstance(riga.get("won"), (int, float)):
                x["won"] = round(riga["won"], 2)
            if riga.get("q"):
                x["q"] = 1
            anni = eta(riga.get("dob"), oggi)
            if anni:
                x["e"] = anni
        atleti.append(x)
    # incontri: [gara, turno, categoria, vincitore, sconfitto, Score, decisione, Set, Shoot-off, seed V, seed S]
    incontri = []
    for ev in eventi:
        for m in sorted(ev["incontri"], key=lambda m: (-m["fase"], m["uid"])):
            incontri.append([ig[ev["gara"]], turni.index(m["turno"]), CATEGORIE.index(ev["cat"]), ik[m["a"]], ik[m["b"]],
                             (m["score"] or "").strip(), decisioni.index(m["dec"]), m["set"] or "", m["so"] or "",
                             numero_seed(m.get("seed1")) or 0, numero_seed(m.get("seed2")) or 0])
    usati = {x["c"] for x in atleti}
    regole = {"partenza": ELO_PARTENZA, "k": K_BASE, "k_qualifica": K_QUALIFICA if USA_QUALIFICA else 0,
              "nuovo_atleta": [SOGLIA_NUOVO, MOLT_NUOVO], "coefficienti": COEFF_LIVELLO,
              "decisioni_valide": sorted(DECISIONI_GIOCATE), "inattivita": USA_INATTIVITA,
              "gare_provvisorio": SOGLIA_GARE_PROVVISORIO, "gare_stabile": SOGLIA_GARE_STABILE,
              "min_incontri": MIN_INCONTRI}
    comuni = {"aggiornato": oggi.isoformat(), "versione": VERSIONE, "regole": regole, "categorie": CATEGORIE,
              "individuali": INDIVIDUALI, "olimpiche": [c for c in CATEGORIE if c in OLIMPICHE],
              "turni": turni, "decisioni": decisioni, "gare": elenco_gare,
              "bandiere": {c: f for c, f in bandiere.items() if c in usati}}
    perf = dict(comuni, atleti=atleti, incontri=incontri)
    FILE_PERF.write_text(json.dumps(perf, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # ---- risultati: un tabellone per gara e categoria, con la posizione di ogni incontro e l'ELO a inizio gara
    tabelloni = []
    for ev in eventi:
        righe = []
        for m in ev["incontri"]:
            try:
                mn = int(m["uid"].split("|")[-1])
            except ValueError:
                mn = 0
            pos = 0 if m["fase"] <= 1 else max(0, (mn - inizio_fase(m["fase"])) // 2)
            righe.append([m["fase"], pos, ik[m["a"]], ik[m["b"]], (m["score"] or "").strip(),
                          decisioni.index(m["dec"]), m["set"] or "", m["so"] or "",
                          numero_seed(m.get("seed1")) or 0, numero_seed(m.get("seed2")) or 0])
        elo0 = {str(ik[c]): v for c, v in inizio_gara.get((ev["gara"], ev["cat"]), {}).items()}
        tabelloni.append({"g": ig[ev["gara"]], "k": CATEGORIE.index(ev["cat"]), "m": righe, "e": elo0})
    concorrenti = [{"n": a["n"], "c": a["c"], **({"cp": a["cp"]} if "cp" in a else {})} for a in atleti]
    ris = dict(comuni, atleti=concorrenti, tabelloni=tabelloni)
    FILE_RIS.write_text(json.dumps(ris, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(atleti), len(incontri), len(elenco_gare), len(tabelloni)


def stampa_classifiche(A, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO (primi {quanti} per categoria, più gli italiani)")
    log("=" * 78)
    for cat in CATEGORIE:
        lista = sorted((a for a in A.values() if a["cat"] == cat and a["livello"] != "nascosto"), key=lambda a: -a["elo"])
        log(f"\n{cat}  ({len(lista)} con ELO mostrato)")
        for i, a in enumerate(lista, 1):
            if i <= quanti or a["noc"] == "ITA":
                segno = "  ← Italia" if a["noc"] == "ITA" and i > quanti else ""
                prov = " (provvisorio)" if a["livello"] == "provvisorio" else ""
                log(f"  {i:>3}. {a['nome'][:30]:<30} {a['noc']:<4} {a['elo']:7.0f} {a['n']:>3} inc. "
                    f"{a['n_gare']:>2} gare{prov}{segno}")


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {incontri, athletes, bandiere}: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Archery {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'} "
        f"· data del calcolo {oggi.isoformat()}")

    # 1. lettura
    nuove_mancanti = []
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        incontri, athletes, bandiere = raw["incontri"], raw.get("athletes", []), raw.get("bandiere", {})
    else:
        incontri = leggi_incontri()
        athletes, nuove_mancanti, bandiere = leggi_athletes()
    log(f"Incontri letti dal db Agente Archery: {len(incontri)} · con il seed: "
        f"{sum(1 for m in incontri if numero_seed(m.get('seed1')) and numero_seed(m.get('seed2')))}")
    log(f"Righe di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}, con ID WA già compilato: "
        f"{sum(1 for r in athletes if r['id_wa'])}")
    if nuove_mancanti:
        avviso = f"In Athletes mancano le proprietà {', '.join(nuove_mancanti)} (ID WA = Testo, ELO Arc = Numero)."
        if not solo_prova:
            sys.exit("ERRORE: " + avviso)
        log("AVVISO: " + avviso)
    senza_seed = sum(1 for m in incontri if not numero_seed(m.get("seed1")))
    if senza_seed > len(incontri) * 0.2:
        log(f"AVVISO: {senza_seed} incontri senza Seed 1: la parte «qualifica» dell'ELO lavora a metà. "
            "Lancia l'agente archery 0.3 (riempie le colonne Seed 1 e Seed 2).")

    # 2. calcolo
    eventi, scarti = prepara(incontri)
    giocati = sum(1 for ev in eventi for m in ev["incontri"] if m["giocato"])
    log("\n" + "=" * 78)
    log("CALCOLO")
    log("=" * 78)
    log(f"Gare: {len({ev['gara'] for ev in eventi})} · tabelloni (gara e categoria): {len(eventi)} · "
        f"incontri usati nell'ELO: {giocati} · a tavolino (esclusi): "
        f"{sum(1 for ev in eventi for m in ev['incontri'] if not m['giocato'])}")
    for motivo, n in scarti.most_common():
        log(f"  scartati {n}: {motivo}")
    A, prev, inizio_gara = calcola_elo(eventi, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(a["livello"] for a in A.values())
    log(f"Concorrenti con ELO: {len(A)} · stabili {livelli['stabile']} · provvisori {livelli['provvisorio']} · "
        f"non mostrati {livelli['nascosto']}")

    # 3. bontà delle previsioni e varianti
    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (incontri dal {DATA_VERIFICA}, entrambi con almeno {MIN_PRECEDENTI} incontri prima)")
    log("=" * 78)
    log(f"  Regole scelte (K {K_BASE}, qualifica K {K_QUALIFICA}):   {testo_previsioni(prev)}")
    varianti = [("solo incontri, K 24 (formula di partenza)", dict(k_base=24, k_qual=0)),
                ("solo incontri, K 40", dict(k_base=40, k_qual=0)),
                ("qualifica K 120", dict(k_qual=120)), ("qualifica K 240", dict(k_qual=240)),
                ("incontri K 24 con qualifica", dict(k_base=24)),
                ("pesi gara tutti 1", dict(coeff={k: 1.0 for k in COEFF_LIVELLO})),
                ("senza calo per inattività", dict(inattivita=False))]
    for nome, opz in varianti:
        _, p, _ = calcola_elo(eventi, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  Variante {nome:<42} {testo_previsioni(p)}")
    log("  (favorito vincente: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " un modello a caso darebbe 50%, Brier 0,25, log-loss 0,693)")

    # 4. abbinamento con Athletes (solo arcieri individuali)
    P = persone_individuali(A)
    esiti = abbina(P, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(P, esiti, per_page)
    mostrato = lambda pid: any(a["livello"] != "nascosto" for a in P[pid])
    log("\n" + "=" * 78)
    log("ABBINAMENTO CON IL DB ATHLETES (solo arcieri individuali)")
    log("=" * 78)
    log(f"Arcieri: {len(P)} · abbinati {len(ab)} ({dict(Counter(esiti[p]['motivo'] for p in ab))}); "
        f"con ELO mostrato: {sum(1 for p in ab if mostrato(p))}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for p in dc if mostrato(p))}")
    log(f"Incerti: {len(inc)}; con ELO mostrato: {sum(1 for p in inc if mostrato(p))}")
    for p in [p for p in inc if mostrato(p)][:40]:
        a = max(P[p], key=lambda x: x["n"])
        log(f"  · {a['nome']} ({a['noc']}, {a['cat']}, ELO {a['elo']:.0f}) → {esiti[p]['motivo']}")
    log("Da creare con ELO mostrato e NOC ITA: " + (", ".join(
        max(P[p], key=lambda x: x["n"])["nome"] for p in dc if mostrato(p)
        and any(a["noc"] == "ITA" for a in P[p])) or "nessuno"))
    usate = {esiti[p]["page"] for p in ab}
    righe_no = [r for r in athletes if r["page"] not in usate]
    log(f"Righe di Athletes non abbinate ({len(righe_no)}; molte sono arcieri delle sole gare a squadre): "
        + "; ".join(f"{r['nome']} ({codice_noc(r['noc']) or '-'})" for r in righe_no[:30]))

    stampa_classifiche(A)
    n_at, n_inc, n_gare, n_tab = salva_json(A, eventi, inizio_gara, P, esiti, per_page, bandiere, oggi)
    log(f"\n{FILE_PERF.name}: {n_at} concorrenti, {n_inc} incontri, {n_gare} gare, "
        f"{FILE_PERF.stat().st_size / 1e6:.2f} MB · {FILE_RIS.name}: {n_tab} tabelloni, "
        f"{FILE_RIS.stat().st_size / 1e6:.2f} MB")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 5. scrittura in Athletes (solo ELO Arc e ID WA vuoti; solo abbinati)
    log("\n" + "=" * 78)
    log("SCRITTURA IN ATHLETES")
    log("=" * 78)
    aggiornate = invariate = errori = 0
    for p in ab:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia.")
            return 1
        riga = per_page[esiti[p]["page"]]
        a = scheda_per_athletes(P[p], riga)
        elo = round(a["elo"])
        nuovi = {}
        if riga["elo"] is None or round(riga["elo"]) != elo:
            nuovi["ELO Arc"] = elo
        if not riga["id_wa"] and a["id"]:
            nuovi["ID WA"] = a["id"]
        if not nuovi:
            invariate += 1
            continue
        try:
            aggiorna_riga(riga, nuovi)
            aggiornate += 1
            time.sleep(PAUSA_NOTION)
        except RuntimeError as e:
            log(f"  Errore su {riga['nome']}: {e}")
            errori += 1
    log(f"Righe aggiornate: {aggiornate} · invariate: {invariate} · errori: {errori} · "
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
    except Exception:
        import traceback
        log(traceback.format_exc())
    finally:
        FILE_RAPPORTO.write_text("\n".join(_righe_log) + "\n", encoding="utf-8")
    sys.exit(codice)
