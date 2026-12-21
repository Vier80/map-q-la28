#!/usr/bin/env python3
"""ELO Pentathlon (scheda 88) – repo map-q-la28 · versione 0.2 del 21/12/2026

Che cosa fa
-----------
1. Legge da Notion le righe del db "⭐ Agente Pentathlon" (scheda 67: una riga per atleta e per FASE:
   qualificazione A/B/C/D, semifinale A/B, finale).
2. Per ogni gara e ogni genere costruisce UNA classifica (decisione di Gualtiero del 21/12/2026):
     - prima i finalisti, nell'ordine della finale;
     - poi gli eliminati in semifinale, ordinati per punti totali (le due semifinali insieme);
     - poi gli eliminati in qualificazione, ordinati per punti totali (tutti i gruppi insieme);
     - a parità di punti: stesso posto (vale come pareggio);
     - chi ha 0 punti nella sua fase più avanzata (partito ma non classificato) è ESCLUSO da quella gara.
3. Calcola l'ELO con il metodo del tiro (scheda 60 §10.2), come il trampolino (scheda 81):
     - due ELO separati, uomini e donne; partenza 1500;
     - ogni classifica = confronti a coppie: chi è davanti "batte" chi è dietro;
     - variazione = K / (N − 1) × somma di (risultato − atteso) contro gli altri N − 1, con K = K base ×
       peso della gara (Olimpiadi 1,5 · Mondiali 1,25 · Finale di Coppa del Mondo 1,1 · Coppa del Mondo 1,0 ·
       continentali 0,9 · Giochi multisport 0,9 · Giochi regionali, cioè ODESUR e Centroamericani, 0,6);
     - tutti i rating di una classifica si aggiornano INSIEME, partendo dai valori di prima della gara;
     - nuovi atleti: K × 1,5 nelle prime 3 gare;
     - inattività: 6 mesi interi senza effetto, poi −2% al mese della distanza da 1500.
4. Misura quanto bene l'ELO prevede l'ordine delle classifiche e confronta diversi valori di K.
5. Abbina ogni atleta a una pagina di Athletes (Sport = Modern Pentathlon):
   ABBINATI / DA CREARE / INCERTI. Lo script NON crea pagine.
6. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV e json.
7. Nel lancio vero scrive in Athletes, SOLO per gli abbinati:
     - "ELO Pent" (l'unico campo che viene riscritto), solo se l'ELO è mostrato (da 3 gare);
     - "ID UIPM", solo dove è vuoto;
   e salva pentathlon-elo.json, che servirà alla pagina HTML. (pentathlon-performance.json della
   scheda 15, con l'indice PTS, NON viene toccato.)

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO Pent" e "ID UIPM".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_pentathlon.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_pentathlon.py      lancio vero
  python elo_pentathlon.py --da-raw pentathlon_raw.json         collaudo con dati salvati (non tocca Notion)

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

VERSIONE = "0.2"
AVVIO = time.monotonic()
CARTELLA = Path(__file__).resolve().parent

# ====================================================================== IMPOSTAZIONI
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script ELO del repo map-q-la28
DS_PENTATHLON = "42bf48c9-aad9-813e-bca0-000b84c76db9"  # data source del db "⭐ Agente Pentathlon"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"    # data source del db Athletes
NOMI_DB = {DS_PENTATHLON: "⭐ Agente Pentathlon", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Pentathlon (scheda 67 §6)
COL_P = {"uid": "ID univoco", "nome": "Player", "noc": "NOC", "id": "ID UIPM", "gender": "Gender",
         "fase": "Fase", "gruppo": "Gruppo", "pos": "Posizione", "tot": "Totale",
         "torneo": "Torneo", "livello": "Livello", "data": "Data"}
# Nomi ESATTI delle proprietà di Athletes ("ID UIPM" ed "ELO Pent" create da Claude il 21/12/2026)
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "id": "ID UIPM", "elo": "ELO Pent"}
SPORT_ATHLETES = "Modern Pentathlon"
SCRIVIBILI_SEMPRE = {"ELO Pent"}     # valore calcolato, appartiene allo script
SCRIVIBILI_SE_VUOTI = {"ID UIPM"}    # solo se la cella è vuota

# Gender del db -> (nome italiano, Disciplina di Athletes)
PROVE = {"Men": ("Uomini", "Men's Modern Pentathlon"), "Women": ("Donne", "Women's Modern Pentathlon")}

# Fasi del db -> livello raggiunto (0 = la più avanzata)
LIVELLO_FASE = {"Finale": 0, "Semifinale": 1, "Qualificazione": 2}

# --- regole di calcolo (scheda 88 §4, decise da Gualtiero il 21/12/2026) ---
ELO_PARTENZA = 1500
K_BASE = 192                  # scelto dopo la "Solo prova" del 21/12/2026: miglior % del favorito (74,5%), Brier 0,1738 (scheda 88 §6)
COEFF_GARA = {"Giochi Olimpici": 1.5, "Campionati del Mondo": 1.25, "Finale di Coppa del Mondo": 1.1,
              "Coppa del Mondo": 1.0, "Campionati continentali": 0.9, "Giochi multisport": 0.9}
# Giochi multisport con campi piccoli, di livello regionale: si riconoscono dal nome del torneo
COEFF_GIOCHI_REGIONALI = 0.6
GIOCHI_REGIONALI = re.compile(r"odesur|central american and caribbean|centroamericanos|bolivarian|"
                              r"bolivarianos|south american games|suramericanos|sudamericanos", re.I)
MOLT_NUOVO = 1.5              # K × 1,5 ...
PRIME_GARE = 3                # ... nelle prime 3 gare di un atleta
MESI_SENZA_EFFETTO = 6        # inattività: 6 mesi interi senza effetto...
CALO = 0.02                   # ... poi -2% al mese della distanza da 1500
SOGLIA_MOSTRA = 3             # da 3 gare l'ELO è "provvisorio"
SOGLIA_STABILE = 6            # da 6 gare è "stabile"
DATA_VERIFICA = "2026-01-01"  # da qui si misura la bontà delle previsioni (il 2025 serve da rodaggio)

TRASCRIZIONI = {"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH"}

PAUSA_NOTION = 0.35
LIMITE_NOTION = 10000
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 50)

FILE_JSON = CARTELLA / "pentathlon-elo.json"
FILE_RAW = CARTELLA / "pentathlon_raw.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_pentathlon.txt"
CSV_ABBINATI = CARTELLA / "pentathlon_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "pentathlon_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "pentathlon_elo_incerti.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_pentathlon.txt."""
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
    """Righe del db Agente Pentathlon, lette per Livello e Gender (12 ricerche, come l'agente):
    così nessuna ricerca si avvicina al limite delle 10.000 righe nemmeno nel 2028."""
    props = schema(DS_PENTATHLON)
    mancanti = [c for c in COL_P.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "⭐ Agente Pentathlon" non trovo le colonne: {", ".join(mancanti)}')
    righe = []
    for livello in COEFF_GARA:
        for gender in PROVE:
            filtro = {"and": [{"property": COL_P["livello"], "select": {"equals": livello}},
                              {"property": COL_P["gender"], "select": {"equals": gender}}]}
            for pg in interroga(DS_PENTATHLON, filtro, f"Agente Pentathlon, {livello}, {gender}"):
                righe.append({k: valore(pg["properties"].get(c)) for k, c in COL_P.items()})
    return righe


def leggi_athletes():
    """Pagine di pentathlon del db Athletes (Sport = Modern Pentathlon)."""
    props = schema(DS_ATHLETES)
    mancanti = [c for c in COL_A.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db Athletes non trovo le colonne: {", ".join(mancanti)}')
    atleti = []
    for pg in interroga(DS_ATHLETES, {"property": COL_A["sport"], "select": {"equals": SPORT_ATHLETES}},
                        f"Athletes, Sport = {SPORT_ATHLETES}"):
        p = pg["properties"]
        atleti.append({"page": pg["id"].replace("-", ""), "nome": valore(p.get(COL_A["nome"])) or "",
                       "noc": valore(p.get(COL_A["noc"])) or "", "disc": valore(p.get(COL_A["disc"])) or [],
                       "id": (valore(p.get(COL_A["id"])) or "").strip(), "elo": valore(p.get(COL_A["elo"])),
                       "pass": valore(p.get("🎟️Pass LA28")) or ""})     # solo lettura
    return atleti


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID UIPM" quando la cella contiene già qualcosa."""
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


# ====================================================================== NOMI (come vela e trampolino)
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
    """'GUZI Blanka' e 'Blanka GUZI' -> ('BLANKA', 'GUZI'): parole normalizzate in ordine alfabetico."""
    return tuple(sorted(senza_accenti(p) for p in lettere(nome).split()))


def parola_simile(a, b):
    if a == b:
        return True
    corta, lunga = sorted((a, b), key=len)
    if len(corta) >= 3 and lunga.startswith(corta):
        return True
    return len(corta) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= 0.85


def nomi_simili(n1, n2):
    """Due nomi (tuple di parole) probabilmente della stessa persona (stessa regola della vela)."""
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


# ====================================================================== CLASSIFICHE
def coefficiente(livello, torneo):
    """Peso della gara: dal Livello, tranne i Giochi regionali riconosciuti dal nome del torneo."""
    if livello == "Giochi multisport" and GIOCHI_REGIONALI.search(torneo or ""):
        return COEFF_GIOCHI_REGIONALI
    return COEFF_GARA[livello]


def prepara_righe(grezze):
    """Controlla le righe lette. Restituisce (righe utili, scarti per motivo).
    L'ID univoco è <slug gara>|<Gender>|<Fase e gruppo>|<slug atleta> (scheda 67 §4 punto 9)."""
    righe, scarti, visti = [], Counter(), set()
    for r in grezze:
        parti = (r.get("uid") or "").split("|")
        if len(parti) < 4 or not parti[0]:
            scarti["ID univoco illeggibile"] += 1
        elif r["uid"] in visti:
            scarti["ID univoco ripetuto (contato una volta)"] += 1
        elif r.get("gender") not in PROVE:
            scarti[f"Gender sconosciuto: '{r.get('gender')}'"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif r.get("fase") not in LIVELLO_FASE:
            scarti[f"Fase sconosciuta: '{r.get('fase')}'"] += 1
        elif not isinstance(r.get("pos"), (int, float)):
            scarti["senza Posizione"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        else:
            visti.add(r["uid"])
            tot = r.get("tot")
            righe.append({**r, "gara": parti[0], "pos": int(r["pos"]),
                          "tot": float(tot) if isinstance(tot, (int, float)) else 0.0,
                          "noc": (r.get("noc") or "").strip().upper(), "id": (r.get("id") or "").strip(),
                          "profilo": parti[3]})
    return righe, scarti


def chiave_persona(r):
    """Chiave di un atleta: (genere, 'ID:<ID UIPM>') se il codice c'è (sempre, nei dati del 2026);
    altrimenti (genere, 'P:<slug del profilo>'). Il NOC NON entra nella chiave: i neutrali cambiano
    NOC da una gara all'altra (AIN, poi BLR o RUS: scheda 67 A6) e restano la stessa persona."""
    if r["id"]:
        return (r["gender"], f"ID:{r['id']}")
    return (r["gender"], f"P:{r['profilo']}")


def costruisci_gare(righe):
    """Una classifica per gara e genere (regola del §2 dell'intestazione).
    Restituisce (classifiche, persone, esclusi per Totale 0)."""
    gruppi = defaultdict(list)
    for r in righe:
        gruppi[(r["gara"], r["gender"])].append(r)
    classifiche, persone, esclusi = [], {}, []
    for (gara, gender), rr in gruppi.items():
        # la fase più avanzata di ogni atleta (a parità, la riga con la posizione migliore)
        migliore = {}
        for r in rr:
            k = chiave_persona(r)
            cand = (LIVELLO_FASE[r["fase"]], r["pos"])
            if k not in migliore or cand < (LIVELLO_FASE[migliore[k]["fase"]], migliore[k]["pos"]):
                migliore[k] = r
        entrate = []
        for k, r in migliore.items():
            if r["tot"] <= 0:
                esclusi.append((r["torneo"] or gara, gender, r["nome"], r["fase"]))
                continue
            entrate.append((k, r))
        # ordine: livello della fase; in finale la posizione; nelle altre fasi i punti (più alti prima)
        def ordine(x):
            r = x[1]
            liv = LIVELLO_FASE[r["fase"]]
            return (liv, r["pos"] if liv == 0 else -r["tot"], r["pos"])
        entrate.sort(key=ordine)
        atleti, posto_prec, chiave_prec = [], 0, None
        for i, (k, r) in enumerate(entrate, 1):
            liv = LIVELLO_FASE[r["fase"]]
            uguale = (r["pos"] if liv == 0 else r["tot"])
            posto = posto_prec if chiave_prec == (liv, uguale) else i      # pari merito = stesso posto
            posto_prec, chiave_prec = posto, (liv, uguale)
            s = persone.setdefault(k, {"nomi": Counter(), "noc": Counter()})
            s["nomi"][r["nome"]] += 1
            if r["noc"]:
                s["noc"][r["noc"]] += 1
            atleti.append((k, posto, r))
        if len(atleti) < 2:
            continue
        torneo, livello = rr[0].get("torneo") or gara, rr[0]["livello"]
        classifiche.append({"id": f"{gara}|{gender}", "gara": gara, "gender": gender, "torneo": torneo,
                            "livello": livello, "coeff": coefficiente(livello, torneo),
                            "data": max(r["data"] for r in rr), "atleti": atleti,
                            "finalisti": sum(1 for _, _, r in atleti if r["fase"] == "Finale")})
    classifiche.sort(key=lambda c: (c["data"], c["gara"], c["gender"]))
    return classifiche, persone, esclusi


def possibili_doppi(E):
    """Atleti rimasti separati ma con nome identico, o molto simile e con lo stesso NOC."""
    trovati, chiavi = [], sorted(E)
    for i, a in enumerate(chiavi):
        for b in chiavi[i + 1:]:
            if a[0] != b[0]:
                continue
            na, nb = parole_nome(E[a]["nome"]), parole_nome(E[b]["nome"])
            if na == nb or (E[a]["noc"] == E[b]["noc"] and nomi_simili(na, nb)):
                trovati.append(f"{E[a]['nome']} ({E[a]['noc']}, {a[1]}) / {E[b]['nome']} ({E[b]['noc']}, {b[1]})")
    return trovati


# ====================================================================== CALCOLO ELO (metodo del tiro, scheda 60)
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


def livello_elo(n):
    if n < SOGLIA_MOSTRA:
        return "nascosto"
    return "provvisorio" if n < SOGLIA_STABILE else "stabile"


def calcola_elo(classifiche, oggi, k_base=K_BASE, usa_coeff=True, molt_nuovo=MOLT_NUOVO,
                prime=PRIME_GARE, verifica_da=None):
    """ELO di tutti gli atleti, classifica dopo classifica.
    Restituisce (E: chiave -> scheda, statistiche delle previsioni)."""
    E = {}
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}
    for cl in classifiche:
        coeff = cl["coeff"] if usa_coeff else 1.0
        schede = []
        for k, pos, r in cl["atleti"]:
            e = E.setdefault(k, {"chiave": k, "gender": k[0], "rating": float(ELO_PARTENZA), "n": 0,
                                 "ultima": None, "storico": [], "max": float(ELO_PARTENZA), "miglior_pos": None,
                                 "vittorie": 0, "podi": 0, "finali": 0, "nome": "", "noc": ""})
            e["rating"] = con_inattivita(e["rating"], e["ultima"], cl["data"])
            schede.append((e, pos, r))
        N = len(schede)
        R = [e["rating"] for e, _, _ in schede]               # rating PRIMA della gara
        P = [pos for _, pos, _ in schede]
        if verifica_da and cl["data"] >= verifica_da:
            esperti = [i for i in range(N) if schede[i][0]["n"] >= SOGLIA_MOSTRA]
            for x, i in enumerate(esperti):
                for j in esperti[x + 1:]:                     # i è arrivato davanti a j
                    if P[i] == P[j]:
                        continue
                    atteso = 1 / (1 + 10 ** ((R[j] - R[i]) / 400))
                    prev["n"] += 1
                    prev["giuste"] += 1 if atteso > 0.5 else (0.5 if atteso == 0.5 else 0)
                    prev["brier"] += (1 - atteso) ** 2
                    prev["logloss"] += -math.log(max(atteso, 1e-9))
        nuovi = []
        for i in range(N):
            somma = 0.0
            for j in range(N):
                if i != j:
                    s = 1.0 if P[i] < P[j] else (0.5 if P[i] == P[j] else 0.0)
                    somma += s - 1 / (1 + 10 ** ((R[j] - R[i]) / 400))
            k = k_base * coeff * (molt_nuovo if schede[i][0]["n"] < prime else 1.0)
            nuovi.append(R[i] + k / (N - 1) * somma)
        for (e, pos, r), nuovo in zip(schede, nuovi):
            e["rating"] = nuovo
            e["max"] = max(e["max"], nuovo)
            e["n"] += 1
            e["ultima"] = cl["data"]
            e["miglior_pos"] = pos if e["miglior_pos"] is None else min(e["miglior_pos"], pos)
            e["vittorie"] += 1 if pos == 1 else 0
            e["podi"] += 1 if pos <= 3 else 0
            e["finali"] += 1 if r["fase"] == "Finale" else 0
            e["nome"], e["noc"] = r["nome"], r["noc"] or e["noc"]      # gli ultimi usati
            # storico: [data, ELO dopo la gara, "gara|genere", posto, partenti, fase raggiunta]
            e["storico"].append([cl["data"], round(nuovo), cl["id"], pos, N, r["fase"]])
    for e in E.values():
        e["elo"] = con_inattivita(e["rating"], e["ultima"], oggi.isoformat())
        e["livello"] = livello_elo(e["n"])
    return E, prev


def testo_previsioni(prev):
    if not prev["n"]:
        return "nessun confronto da valutare"
    return (f"{prev['n']} confronti · davanti il favorito {100 * prev['giuste'] / prev['n']:.1f}% · "
            f"Brier {prev['brier'] / prev['n']:.4f} · log-loss {prev['logloss'] / prev['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def abbina(E, persone, athletes):
    """Divide gli atleti in abbinati / da creare / incerti (regole del tiro e del trampolino):
      1. pagina con lo stesso ID UIPM -> abbinato;
      2. una sola pagina con lo stesso nome (o quasi), un NOC usato dall'atleta (o NOC vuoto) e la
         Disciplina del suo genere -> abbinato; con il nome identico basta anche la Disciplina vuota;
      3. nomi simili o più candidati -> incerto;  4. nessuna pagina somigliante -> da creare.
    Per i neutrali conta qualunque NOC usato nelle gare (AIN, BLR, RUS...): in Athletes il NOC è
    quello nazionale."""
    genere_di = {d: g for g, (_, d) in PROVE.items()}
    for r in athletes:
        r["_nome"], r["_codice"] = parole_nome(r["nome"]), codice_noc(r["noc"])
        r["_generi"] = {genere_di[d] for d in r["disc"] if d in genere_di}
    per_id = defaultdict(list)
    for r in athletes:
        if r["id"]:
            per_id[r["id"]].append(r)
    liberi = [r for r in athletes if not r["id"]]
    esiti, per_pagina = {}, defaultdict(list)
    for k, e in E.items():
        gender, ident = k[0], k[1][3:] if k[1].startswith("ID:") else ""
        if ident and ident in per_id:
            righe = per_id[ident]
            esiti[k] = ({"esito": "abbinato", "page": righe[0]["page"], "motivo": "ID UIPM", "candidati": righe}
                        if len(righe) == 1 else
                        {"esito": "incerto", "page": None, "candidati": righe,
                         "motivo": f"ID UIPM presente in {len(righe)} pagine di Athletes"})
            continue
        nomi = [parole_nome(n) for n in persone[k]["nomi"]]
        noc_usati = set(persone[k]["noc"])
        # le pagine dell'altro genere non sono mai candidate
        possibili = [r for r in liberi if not r["_generi"] or gender in r["_generi"]]
        esatti = [r for r in possibili if r["_nome"] in nomi]
        simili = [r for r in possibili if r not in esatti and any(nomi_simili(n, r["_nome"]) for n in nomi)]
        # un nome simile con un NOC diverso è un'altra persona: non vale la pena segnalarlo
        simili = [r for r in simili if not r["_codice"] or r["_codice"] in noc_usati]
        scelta, come = None, ""
        if len(esatti) == 1 and (not esatti[0]["_codice"] or esatti[0]["_codice"] in noc_usati):
            scelta = esatti[0]
            come = "nome + NOC" if scelta["_codice"] else "nome (NOC vuoto in Athletes)"
        elif not esatti and len(simili) == 1 and simili[0]["_generi"]:
            scelta = simili[0]
            come = "nome quasi uguale + NOC" if scelta["_codice"] else "nome quasi uguale (NOC vuoto in Athletes)"
        if scelta:
            esiti[k] = {"esito": "abbinato", "page": scelta["page"], "motivo": come, "candidati": [scelta]}
            per_pagina[scelta["page"]].append(k)
        elif esatti or simili:
            motivi = [f"stesso nome, NOC {r['_codice'] or 'vuoto'}" for r in esatti[:3]]
            motivi += [f"nome simile: {r['nome']}" for r in simili[:3]]
            esiti[k] = {"esito": "incerto", "page": None, "motivo": "; ".join(motivi), "candidati": esatti + simili}
        else:
            esiti[k] = {"esito": "da creare", "page": None, "motivo": "nessuna pagina somigliante", "candidati": []}
    # due atleti sulla STESSA pagina: vince il nome identico se è uno solo, altrimenti nessuno è certo
    for page, chiavi in per_pagina.items():
        if len(chiavi) > 1:
            identici = [k for k in chiavi if esiti[k]["motivo"].startswith("nome +") or
                        esiti[k]["motivo"].startswith("nome (")]
            for k in chiavi:
                if len(identici) == 1 and k == identici[0]:
                    continue
                esiti[k].update(esito="incerto", page=None, motivo=f"{len(chiavi)} atleti per la stessa pagina")
    return esiti


# ====================================================================== USCITE
def nome_athletes(nome):
    """'GUZI Blanka' (UIPM) -> 'Blanka GUZI' (formato di Athletes)."""
    parole = nome.split()
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    return " ".join(altri + cognome) if cognome and altri else nome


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


def stampa_classifiche(E, quanti=15):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO (primi {quanti} per genere, solo ELO mostrati; più tutti gli italiani)")
    log("=" * 78)
    for gender, (breve, _) in PROVE.items():
        tutte = [e for e in E.values() if e["gender"] == gender]
        lista = sorted((e for e in tutte if e["livello"] != "nascosto"), key=lambda e: -e["elo"])
        log(f"\n{breve}  ({len(lista)} con ELO mostrato su {len(tutte)})")
        for i, e in enumerate(lista, 1):
            ita = e["noc"] == "ITA"
            if i <= quanti or ita:
                log(f"  {i:>3}. {e['nome'][:40]:<40} {e['noc']:<4} {e['elo']:6.0f}  {e['n']:>2} gare, "
                    f"{e['finali']:>2} finali, migliore {e['miglior_pos']}°{tag(e)}{'  ← Italia' if ita else ''}")
        for e in sorted((e for e in tutte if e["livello"] == "nascosto" and e["noc"] == "ITA"),
                        key=lambda e: -e["elo"]):
            log(f"    –  {e['nome'][:40]:<40} {e['noc']:<4} {e['elo']:6.0f}  {e['n']:>2} gare{tag(e)}  ← Italia")


def salva_elenchi(E, esiti, per_page):
    """Tre CSV: abbinati, da creare, incerti (prima chi ha più gare)."""
    def base(k):
        e = E[k]
        return [e["nome"], e["noc"], k[1][3:] if k[1].startswith("ID:") else "", PROVE[k[0]][0],
                round(e["elo"]), e["n"], e["livello"]]
    intest = ["Nome UIPM", "NOC", "ID UIPM", "Genere", "ELO", "Gare", "Livello"]
    elenco = lambda esito: sorted((k for k, x in esiti.items() if x["esito"] == esito),
                                  key=lambda k: (-E[k]["n"], -E[k]["elo"]))
    ab, dc, inc = elenco("abbinato"), elenco("da creare"), elenco("incerto")
    scrivi_csv(CSV_ABBINATI, intest + ["Pagina Athletes", "NOC Athletes", "Come", "Link"],
               [base(k) + [per_page[esiti[k]["page"]]["nome"], per_page[esiti[k]["page"]]["noc"],
                           esiti[k]["motivo"], link(esiti[k]["page"])] for k in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes", "Disciplina"],
               [base(k) + [nome_athletes(E[k]["nome"]), PROVE[k[0]][1]] for k in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | link)"],
               [base(k) + [esiti[k]["motivo"], " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {link(r['page'])}"
                                                           for r in esiti[k]["candidati"][:4])] for k in inc])
    return ab, dc, inc


def salva_json(E, esiti, classifiche, athletes, oggi):
    """pentathlon-elo.json: tutte le gare (con il podio) e tutti gli atleti (con lo storico)."""
    per_page = {r["page"]: r for r in athletes}
    atleti = []
    for k, e in sorted(E.items(), key=lambda x: -x[1]["elo"]):
        pagina = per_page.get(esiti[k]["page"] or "")
        atleti.append({"nome": e["nome"], "noc": e["noc"], "gender": e["gender"],
                       "id_uipm": k[1][3:] if k[1].startswith("ID:") else None,
                       "notion": esiti[k]["page"], "pass": 1 if pagina and pagina["pass"] == "Q" else 0,
                       "elo": round(e["elo"]), "elo_max": round(e["max"]), "livello": e["livello"],
                       "gare": e["n"], "miglior_pos": e["miglior_pos"], "vittorie": e["vittorie"],
                       "podi": e["podi"], "finali": e["finali"], "ultimo": e["ultima"], "storico": e["storico"]})
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "coeff_giochi_regionali": COEFF_GIOCHI_REGIONALI,
                       "nuovi": {"moltiplicatore": MOLT_NUOVO, "prime_gare": PRIME_GARE},
                       "inattivita": {"mesi_senza_effetto": MESI_SENZA_EFFETTO, "calo_mensile": CALO},
                       "soglia_provvisorio": SOGLIA_MOSTRA, "soglia_stabile": SOGLIA_STABILE},
            "gare": [{"id": c["id"], "torneo": c["torneo"], "livello": c["livello"], "coeff": c["coeff"],
                      "gender": c["gender"], "data": c["data"], "partenti": len(c["atleti"]),
                      "finalisti": c["finalisti"],
                      "podio": [[r["nome"], r["noc"]] for _, _, r in c["atleti"][:3]]} for c in classifiche],
            "atleti": atleti}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Pentathlon {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'}"
        f" · data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        grezze, athletes = raw["righe"], raw["athletes"]
    else:
        grezze, athletes = leggi_righe(), leggi_athletes()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes}, ensure_ascii=False),
                            encoding="utf-8")
    log(f"Righe lette dal db Agente Pentathlon: {len(grezze)}")
    log(f"Pagine di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}, con ID UIPM già compilato: "
        f"{sum(1 for r in athletes if r['id'])}")

    # 2. classifiche
    righe, scarti = prepara_righe(grezze)
    if not righe:
        sys.exit("ERRORE: nessuna riga utile nel db Agente Pentathlon: mi fermo senza toccare nulla.")
    log(f"Righe usate: {len(righe)} · senza ID UIPM: {sum(1 for r in righe if not r['id'])}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    classifiche, persone, esclusi = costruisci_gare(righe)
    log(f"Classifiche (gara × genere): {len(classifiche)} · piazzamenti: "
        f"{sum(len(c['atleti']) for c in classifiche)}")
    log(f"Atleti esclusi da una gara perché con 0 punti nella fase più avanzata: {len(esclusi)}")
    for torneo, g, nome, fase in sorted(esclusi):
        log(f"  · {torneo} · {PROVE[g][0]} · {nome} ({fase})")
    cambi_noc = {k: s["noc"] for k, s in persone.items() if len(s["noc"]) > 1}
    log(f"Atleti con più NOC nelle gare (neutrali e cambi di bandiera, stessa persona): {len(cambi_noc)}")
    for k, noc in sorted(cambi_noc.items(), key=lambda x: x[1].most_common(1)[0][0]):
        log(f"  · {persone[k]['nomi'].most_common(1)[0][0]} ({k[1][3:]}): "
            f"{', '.join(f'{c} {n}' for c, n in noc.most_common())}")
    log("\nClassifiche in ordine di calcolo (data · genere · livello e peso · atleti · finalisti · gara):")
    for c in classifiche:
        log(f"  {c['data']} · {PROVE[c['gender']][0]:<6} · {c['livello']} ({c['coeff']}) · "
            f"{len(c['atleti']):>3} · {c['finalisti']:>2} · {c['torneo']}")

    # 3. calcolo
    E, prev = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(e["livello"] for e in E.values())
    log(f"\nAtleti con un ELO: {len(E)} · stabili {livelli['stabile']} · provvisori {livelli['provvisorio']} · "
        f"non mostrati {livelli['nascosto']}")
    doppi = possibili_doppi(E)
    log(f"Possibili stessi atleti con due codici UIPM: {len(doppi)}")
    for d in doppi:
        log(f"  · {d}")

    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (gare dal {DATA_VERIFICA}, coppie con almeno {SOGLIA_MOSTRA} gare alle spalle)")
    log("=" * 78)
    log(f"  Regole attuali (K {K_BASE}, nuovi ×{MOLT_NUOVO} per {PRIME_GARE} gare): {testo_previsioni(prev)}")
    varianti = [(f"K {k}", dict(k_base=k)) for k in (64, 96, 128, 160, 224, 256, 320, 384) if k != K_BASE]
    for nome, opz in varianti + [("senza moltiplicatore nuovi", dict(molt_nuovo=1.0)),
                                 ("senza pesi delle gare", dict(usa_coeff=False))]:
        _, p = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  Variante {nome:<28} {testo_previsioni(p)}")
    log("  (davanti il favorito: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " a caso: 50%, Brier 0,25, log-loss 0,693)")

    # 4. abbinamento con Athletes
    esiti = abbina(E, persone, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(E, esiti, per_page)
    mostrato = lambda k: E[k]["livello"] != "nascosto"
    log("\n" + "=" * 78)
    log(f"ABBINAMENTO CON IL DB ATHLETES (Sport = {SPORT_ATHLETES})")
    log("=" * 78)
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[k]['motivo'] for k in ab))}); con ELO mostrato: "
        f"{sum(1 for k in ab if mostrato(k))}")
    for k in ab:
        if "quasi" in esiti[k]["motivo"]:
            log(f"  · quasi uguale: {E[k]['nome']} ({E[k]['noc']}) → {per_page[esiti[k]['page']]['nome']}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for k in dc if mostrato(k))}")
    log(f"Incerti: {len(inc)}")
    for k in inc:
        log(f"  · {E[k]['nome']} ({E[k]['noc']}, {PROVE[k[0]][0]}) → {esiti[k]['motivo']}")
    usate = {esiti[k]["page"] for k in ab}
    libere = [r for r in athletes if r["page"] not in usate]
    log(f"Pagine di Athletes senza un atleta nelle gare dal 2025: {len(libere)}")
    for r in libere:
        log(f"  · {r['nome']} ({r['noc'] or 'NOC vuoto'})")

    stampa_classifiche(E)
    salva_json(E, esiti, classifiche, athletes, oggi)
    log(f"\n{FILE_JSON.name}: {len(E)} atleti, {len(classifiche)} classifiche")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 5. scrittura (solo Athletes; solo ELO Pent e ID UIPM vuoti; solo abbinati)
    log("\n" + "=" * 78)
    log("SCRITTURA IN ATHLETES")
    log("=" * 78)
    aggiornate = invariate = errori = 0
    for k in ab:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia.")
            return 1
        riga, elo, nuovi = per_page[esiti[k]["page"]], round(E[k]["elo"]), {}
        if mostrato(k) and (riga["elo"] is None or round(riga["elo"]) != elo):
            nuovi["ELO Pent"] = elo
        if not riga["id"] and k[1].startswith("ID:"):
            nuovi["ID UIPM"] = k[1][3:]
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
    log(f"Pagine aggiornate: {aggiornate} · invariate: {invariate} · errori: {errori} · "
        f"incerti non scritti: {len(inc)} · da creare non scritti: {len(dc)} · minuti: {minuti():.1f}")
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
