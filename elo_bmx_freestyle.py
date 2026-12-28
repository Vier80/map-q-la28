#!/usr/bin/env python3
"""ELO BMX Freestyle Park (scheda 95 §10) – repo map-q-la28 · versione 0.1 del 28/12/2026

Che cosa fa
-----------
1. Legge da Notion le righe del db "Agente BMX-Freestyle" (una riga per corridore e per gara).
2. Per ogni gara e ogni genere costruisce UNA classifica, nell'ordine della colonna "Posizione".
   Chi non ha la Posizione (non partito) non conta. Chi si è qualificato alla finale e poi non è partito ha
   Stato DNS ma anche la Posizione: conta, perché quel posto se l'è guadagnato (come nello skateboarding).
3. Calcola l'ELO con il metodo di tiro, trampolino, tuffi e skateboarding (schede 60, 81, 89, 92):
     - due ELO separati, uomini e donne; partenza 1500;
     - ogni classifica = confronti a coppie: chi è davanti "batte" chi è dietro, a pari posto è un pareggio;
     - variazione = K / (N − 1) × somma di (risultato − atteso) contro gli altri N − 1, con K = K base ×
       peso della gara (Olimpiadi 1,5 · Mondiali 1,25 · Coppa del Mondo 1,0 · continentali 0,9 ·
       Giochi asiatici 0,9 · Giochi Bolivariani, Sudamericani e Centroamericani 0,6);
     - tutti i rating di una classifica si aggiornano INSIEME, partendo dai valori di prima della gara;
     - nuovi corridori: K × 1,5 nelle prime 3 gare;
     - inattività: 6 mesi interi senza effetto, poi −2% al mese della distanza da 1500.
4. Misura quanto bene l'ELO prevede l'ordine delle classifiche e confronta diversi valori di K.
5. Abbina ogni corridore a una pagina di Athletes (Disciplina = Men's / Women's Freestyle Park):
   ABBINATI / DA CREARE / INCERTI. Lo script NON crea pagine.
6. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV e json.
7. Nel lancio vero scrive in Athletes, SOLO per gli abbinati:
     - "ELO BMX Free" (l'unico campo che viene riscritto), solo se l'ELO è mostrato (da 3 gare);
     - "ID UCI", solo dove è vuoto;
   e salva bmx-freestyle-elo.json, che servirà alle pagine HTML.

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO BMX Free" e "ID UCI".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_bmx_freestyle.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_bmx_freestyle.py      lancio vero
  python elo_bmx_freestyle.py --da-raw bmx_freestyle_raw.json     collaudo con dati salvati (non tocca Notion)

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

# ====================================================================== IMPOSTAZIONI
VERSIONE = "0.1"
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script ELO del repo map-q-la28
DS_BMXF = "444f48c9-aad9-817d-b2ad-000b03c57b9b"        # data source del db "Agente BMX-Freestyle"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"    # data source del db Athletes
NOMI_DB = {DS_BMXF: "Agente BMX-Freestyle", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente BMX-Freestyle (scheda 95 §7.1)
COL_T = {"uid": "ID univoco", "nome": "Corridore", "noc": "NOC", "id": "ID UCI", "gender": "Gender",
         "pos": "Posizione", "stato": "Stato", "torneo": "Torneo", "livello": "Livello", "data": "Data"}
# Nomi ESATTI delle proprietà di Athletes. "ID UCI" ed "ELO BMX Free" sono nuove: in "Solo prova" possono mancare
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "id": "ID UCI", "elo": "ELO BMX Free"}
SCRIVIBILI_SEMPRE = {"ELO BMX Free"}    # valore calcolato, appartiene allo script
SCRIVIBILI_SE_VUOTI = {"ID UCI"}     # solo se la cella è vuota

# Gender del db -> (nome italiano, Disciplina di Athletes)
PROVE = {"Men": ("Uomini", "Men's Freestyle Park"), "Women": ("Donne", "Women's Freestyle Park")}

# --- regole di calcolo (scheda 95 §10) ---
ELO_PARTENZA = 1500
K_BASE = 192                  # proposta di Claude dopo la prova sui dati veri (come lo skateboarding): scheda 95 §10.2
COEFF_GARA = {"Giochi Olimpici": 1.5, "Campionati del Mondo": 1.25, "Coppa del Mondo": 1.0,
              "Campionati continentali": 0.9, "Giochi multisport": 0.9}
# Giochi multisport con pochi corridori e livello regionale: si riconoscono dal nome del torneo
COEFF_GIOCHI_REGIONALI = 0.6
GIOCHI_REGIONALI = re.compile(r"bolivarian|suramerican|sudamerican|south american games|"
                              r"central american|centroamerican", re.I)
# Altri nomi con cui un corridore può comparire in Athletes: codice UCI -> nomi (scheda 95, F7)
ALTRI_NOMI = {"10061019953": ["LOUPOS Brandon"]}      # sul sito UCI è «LOUPOS Baios»
MOLT_NUOVO = 1.5              # K × 1,5 ...
PRIME_GARE = 3                # ... nelle prime 3 gare di un corridore
MESI_SENZA_EFFETTO = 6        # inattività: 6 mesi interi senza effetto...
CALO = 0.02                   # ... poi -2% al mese della distanza da 1500
SOGLIA_MOSTRA = 3             # da 3 gare l'ELO è "provvisorio"
SOGLIA_STABILE = 6            # da 6 gare è "stabile"
DATA_VERIFICA = "2026-01-01"  # da qui si misura la bontà delle previsioni (il 2025 serve da rodaggio)

TITOLI = {"WC", "OLY", "OC", "EC"}
TRASCRIZIONI = {"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH"}

PAUSA_NOTION = 0.35
LIMITE_NOTION = 10000
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 50)

FILE_JSON = CARTELLA / "bmx-freestyle-elo.json"
FILE_RAW = CARTELLA / "bmx_freestyle_raw.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_bmx_freestyle.txt"
CSV_ABBINATI = CARTELLA / "bmx_freestyle_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "bmx_freestyle_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "bmx_freestyle_elo_incerti.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_bmx_freestyle.txt."""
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


def interroga(ds, filtro=None, etichetta="", ordine=None):
    """Tutte le righe di un data source (100 alla volta). Si ferma al limite delle 10.000 righe."""
    pagine, cursore = [], None
    while True:
        corpo = {"page_size": 100}
        if filtro:
            corpo["filter"] = filtro
        if ordine:
            corpo["sorts"] = [ordine]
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
    """Righe del db Agente BMX-Freestyle, un Gender alla volta e DUE volte in due ordini diversi: a volte
    Notion nasconde qualche riga, e quali dipende dall'ordine (README, regola 12)."""
    props = schema(DS_BMXF)
    mancanti = [c for c in COL_T.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "Agente BMX-Freestyle" non trovo le colonne: {", ".join(mancanti)}')
    pagine = {}
    for gender in PROVE:
        filtro = {"property": COL_T["gender"], "select": {"equals": gender}}
        for ordine in ({"property": COL_T["uid"], "direction": "ascending"},
                       {"timestamp": "created_time", "direction": "ascending"}):
            for pg in interroga(DS_BMXF, filtro, f"Agente BMX-Freestyle, {gender}", ordine):
                pagine[pg["id"]] = {k: valore(pg["properties"].get(c)) for k, c in COL_T.items()}
    return list(pagine.values())


def leggi_athletes():
    """Pagine del BMX Freestyle del db Athletes. In Athletes il ciclismo è tutto sotto Sport = Cycling:
    per questo il filtro usa la Disciplina. Restituisce (pagine, proprietà nuove che mancano)."""
    props = schema(DS_ATHLETES)
    nuove = {COL_A["id"]: "rich_text", COL_A["elo"]: "number"}          # nome -> tipo atteso
    mancanti = [c for c in COL_A.values() if c not in props and c not in nuove]
    if mancanti:
        sys.exit(f'ERRORE: nel db Athletes non trovo le colonne: {", ".join(mancanti)}')
    assenti = [c for c, tipo in nuove.items() if props.get(c, {}).get("type") != tipo]
    filtro = {"or": [{"property": COL_A["disc"], "multi_select": {"contains": d}} for _, d in PROVE.values()]}
    atleti = {}
    for ordine in ({"property": COL_A["nome"], "direction": "ascending"},
                   {"timestamp": "created_time", "direction": "ascending"}):
        for pg in interroga(DS_ATHLETES, filtro, "Athletes, Freestyle Park", ordine):
            p = pg["properties"]
            atleti[pg["id"]] = {
                "page": pg["id"].replace("-", ""), "nome": valore(p.get(COL_A["nome"])) or "",
                "noc": valore(p.get(COL_A["noc"])) or "", "disc": valore(p.get(COL_A["disc"])) or [],
                "id": (valore(p.get(COL_A["id"])) or "").strip(), "elo": valore(p.get(COL_A["elo"])),
                "pass": valore(p.get("🎟️Pass LA28")) or ""}                 # solo lettura
    return list(atleti.values()), assenti


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID UCI" quando la cella contiene già qualcosa."""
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


# ====================================================================== NOMI (come la vela)
def lettere(testo):
    """Tiene solo lettere vere e spazi; toglie apici, emoji, punteggiatura e titoli."""
    out = []
    for ch in testo or "":
        cat = unicodedata.category(ch)
        out.append(ch if cat in ("Lu", "Ll", "Lt", "Lo") else " ")   # NON "Lm": ˣ ᵒ ᶜ sono decorazioni
    return " ".join(p for p in "".join(out).split() if p not in TITOLI)


def senza_accenti(testo):
    """Maiuscolo, senza accenti e con le lettere speciali trascritte."""
    t = unicodedata.normalize("NFKD", (testo or "").upper())
    t = "".join(TRASCRIZIONI.get(c, c) for c in t if not unicodedata.combining(c))
    t = t.replace("SS", "S")
    for doppia, semplice in (("AE", "A"), ("OE", "O"), ("UE", "U")):
        t = t.replace(doppia, semplice)
    return t


def parole_nome(nome):
    """'WANG Li' e 'Li Wang' -> ('LI', 'WANG'): parole normalizzate in ordine alfabetico."""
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
    """Controlla le righe lette. Restituisce (righe utili, scarti per motivo)."""
    righe, scarti, visti = [], Counter(), set()
    for r in grezze:
        parti = (r.get("uid") or "").split("|")
        if len(parti) != 5 or parti[0] != "UCI" or parti[2] != "PRK":
            scarti["ID univoco illeggibile"] += 1
        elif r["uid"] in visti:
            scarti["ID univoco ripetuto (contato una volta)"] += 1
        elif r.get("gender") not in PROVE:
            scarti[f"Gender sconosciuto: '{r.get('gender')}'"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif not isinstance(r.get("pos"), (int, float)):
            scarti[f"senza Posizione (Stato {r.get('stato') or 'vuoto'})"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        elif not (r.get("id") or "").strip():
            scarti["ID UCI vuoto"] += 1
        else:
            visti.add(r["uid"])
            righe.append({**r, "gara": parti[1], "pos": int(r["pos"]),
                          "noc": (r.get("noc") or "").strip().upper(), "id": (r.get("id") or "").strip()})
    return righe, scarti


def costruisci_gare(righe):
    """Una classifica per gara e genere. Un corridore si riconosce dal codice UCI, presente in tutte le righe:
    chiave = (genere, 'ID:<codice UCI>'). Nome e NOC possono cambiare senza dividere la persona.
    Restituisce (classifiche, persone)."""
    persone = {}
    gruppi = defaultdict(list)
    for r in righe:
        gruppi[(r["gara"], r["gender"])].append(r)
    classifiche = []
    for (gara, gender), rr in gruppi.items():
        rr.sort(key=lambda r: r["pos"])
        corridori, viste = [], set()
        for r in rr:
            k = (gender, f"ID:{r['id']}")
            if k in viste:
                log(f"ATTENZIONE: {r['nome']} compare due volte in {r['torneo']}: tengo la posizione migliore")
                continue
            viste.add(k)
            s = persone.setdefault(k, {"nomi": Counter()})
            s["nomi"][r["nome"]] += 1
            corridori.append((k, r["pos"], r))
        if len(corridori) < 2:
            continue
        torneo, livello = rr[0].get("torneo") or gara, rr[0]["livello"]
        classifiche.append({"id": f"{gara}|{gender}", "gara": gara, "gender": gender, "torneo": torneo,
                            "livello": livello, "coeff": coefficiente(livello, torneo),
                            "data": max(r["data"] for r in rr), "corridori": corridori})
    classifiche.sort(key=lambda c: (c["data"], c["gara"], c["gender"]))
    for (_, ident), p in persone.items():              # nomi in più, solo per cercare la pagina in Athletes
        for nome in ALTRI_NOMI.get(ident[3:], []):
            p["nomi"][nome] += 1
    return classifiche, persone


def possibili_doppi(E, persone):
    """Corridori rimasti separati ma con nome identico (NOC diverso) o molto simile (stesso NOC)."""
    trovati, chiavi = [], sorted(E)
    for i, a in enumerate(chiavi):
        for b in chiavi[i + 1:]:
            if a[0] != b[0]:
                continue
            na, nb = parole_nome(E[a]["nome"]), parole_nome(E[b]["nome"])
            if na == nb or (E[a]["noc"] == E[b]["noc"] and nomi_simili(na, nb)):
                trovati.append(f"{E[a]['nome']} ({E[a]['noc']}, {a[1][:12]}) / "
                               f"{E[b]['nome']} ({E[b]['noc']}, {b[1][:12]})")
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
    """ELO di tutti i corridori, classifica dopo classifica.
    Restituisce (E: chiave -> scheda, statistiche delle previsioni)."""
    E = {}
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}
    for cl in classifiche:
        coeff = cl["coeff"] if usa_coeff else 1.0
        schede = []
        for k, pos, r in cl["corridori"]:
            e = E.setdefault(k, {"chiave": k, "gender": k[0], "rating": float(ELO_PARTENZA), "n": 0,
                                 "ultima": None, "storico": [], "max": float(ELO_PARTENZA), "miglior_pos": None,
                                 "vittorie": 0, "podi": 0, "nome": "", "noc": ""})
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
            e["nome"], e["noc"] = r["nome"], r["noc"] or e["noc"]      # gli ultimi usati
            e["storico"].append([cl["data"], round(nuovo), cl["id"], pos, N])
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
    """Divide i corridori in abbinati / da creare / incerti (regole del tiro):
      1. pagina con lo stesso ID UCI -> abbinato;
      2. una sola pagina con lo stesso nome (o quasi), lo stesso NOC (o NOC vuoto) e la Disciplina del
         suo genere -> abbinato; con il nome identico basta anche la Disciplina vuota;
      3. nomi simili o più candidati -> incerto;  4. nessuna pagina somigliante -> da creare."""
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
            esiti[k] = ({"esito": "abbinato", "page": righe[0]["page"], "motivo": "ID UCI", "candidati": righe}
                        if len(righe) == 1 else
                        {"esito": "incerto", "page": None, "candidati": righe,
                         "motivo": f"ID UCI presente in {len(righe)} pagine di Athletes"})
            continue
        nomi = [parole_nome(n) for n in persone[k]["nomi"]]
        # le pagine dell'altro genere non sono mai candidate
        possibili = [r for r in liberi if not r["_generi"] or gender in r["_generi"]]
        esatti = [r for r in possibili if r["_nome"] in nomi]
        simili = [r for r in possibili if r not in esatti and any(nomi_simili(n, r["_nome"]) for n in nomi)]
        # un nome simile con un NOC diverso è un'altra persona: non vale la pena segnalarlo
        simili = [r for r in simili if not r["_codice"] or r["_codice"] == e["noc"]]
        scelta, come = None, ""
        if len(esatti) == 1 and (not esatti[0]["_codice"] or esatti[0]["_codice"] == e["noc"]):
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
    # due corridori sulla STESSA pagina: vince il nome identico se è uno solo, altrimenti nessuno è certo
    for page, chiavi in per_pagina.items():
        if len(chiavi) > 1:
            identici = [k for k in chiavi if esiti[k]["motivo"].startswith("nome +") or
                        esiti[k]["motivo"].startswith("nome (")]
            for k in chiavi:
                if len(identici) == 1 and k == identici[0]:
                    continue
                esiti[k].update(esito="incerto", page=None, motivo=f"{len(chiavi)} corridori per la stessa pagina")
    return esiti


# ====================================================================== USCITE
def nome_athletes(nome):
    """'NAKAMURA Rimu' (UCI) -> 'Rimu NAKAMURA' (formato di Athletes)."""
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
                    f"migliore {e['miglior_pos']}°{tag(e)}{'  ← Italia' if ita else ''}")
        for e in sorted((e for e in tutte if e["livello"] == "nascosto" and e["noc"] == "ITA"),
                        key=lambda e: -e["elo"]):
            log(f"    –  {e['nome'][:40]:<40} {e['noc']:<4} {e['elo']:6.0f}  {e['n']:>2} gare{tag(e)}  ← Italia")


def salva_elenchi(E, esiti, per_page):
    """Tre CSV: abbinati, da creare, incerti (prima chi ha più gare)."""
    def base(k):
        e = E[k]
        return [e["nome"], e["noc"], k[1][3:] if k[1].startswith("ID:") else "", PROVE[k[0]][0],
                round(e["elo"]), e["n"], e["livello"]]
    intest = ["Nome UCI", "NOC", "ID UCI", "Genere", "ELO", "Gare", "Livello"]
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
    """bmx-freestyle-elo.json: tutte le gare (con il podio) e tutti i corridori (con lo storico)."""
    per_page = {r["page"]: r for r in athletes}
    corridori = []
    for k, e in sorted(E.items(), key=lambda x: -x[1]["elo"]):
        pagina = per_page.get(esiti[k]["page"] or "")
        corridori.append({"nome": e["nome"], "noc": e["noc"], "gender": e["gender"],
                         "id_uci": k[1][3:] if k[1].startswith("ID:") else None,
                         "notion": esiti[k]["page"], "pass": 1 if pagina and pagina["pass"] == "Q" else 0,
                         "elo": round(e["elo"]), "elo_max": round(e["max"]), "livello": e["livello"],
                         "gare": e["n"], "miglior_pos": e["miglior_pos"], "vittorie": e["vittorie"],
                         "podi": e["podi"], "ultimo": e["ultima"], "storico": e["storico"]})
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "coeff_giochi_regionali": COEFF_GIOCHI_REGIONALI,
                       "nuovi": {"moltiplicatore": MOLT_NUOVO, "prime_gare": PRIME_GARE},
                       "inattivita": {"mesi_senza_effetto": MESI_SENZA_EFFETTO, "calo_mensile": CALO},
                       "soglia_provvisorio": SOGLIA_MOSTRA, "soglia_stabile": SOGLIA_STABILE},
            "gare": [{"id": c["id"], "torneo": c["torneo"], "livello": c["livello"], "coeff": c["coeff"],
                      "gender": c["gender"], "data": c["data"], "partenti": len(c["corridori"]),
                      "podio": [[r["nome"], r["noc"]] for _, _, r in c["corridori"][:3]]} for c in classifiche],
            "corridori": corridori}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO BMX Freestyle {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'}"
        f" · data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        grezze, athletes, assenti = raw["righe"], raw["athletes"], raw.get("assenti", [])
    else:
        grezze, (athletes, assenti) = leggi_righe(), leggi_athletes()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes, "assenti": assenti}, ensure_ascii=False),
                            encoding="utf-8")
    log(f"Righe lette dal db Agente BMX-Freestyle: {len(grezze)}")
    log(f"Pagine di Athletes con Disciplina Freestyle Park: {len(athletes)}, con ID UCI già compilato: "
        f"{sum(1 for r in athletes if r['id'])}")
    if assenti:
        log(f"Proprietà che in Athletes ancora mancano: {', '.join(assenti)}")
        if not solo_prova:
            sys.exit("ERRORE: senza queste proprietà non posso scrivere: mi fermo senza toccare nulla.")

    # 2. classifiche
    righe, scarti = prepara_righe(grezze)
    if not righe:
        sys.exit("ERRORE: nessuna riga utile nel db Agente BMX-Freestyle: mi fermo senza toccare nulla.")
    log(f"Righe usate: {len(righe)}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    classifiche, persone = costruisci_gare(righe)
    log(f"Classifiche (gara × genere): {len(classifiche)} · piazzamenti: "
        f"{sum(len(c['corridori']) for c in classifiche)}")
    log("\nClassifiche in ordine di calcolo (data · genere · livello e peso · corridori · gara):")
    for c in classifiche:
        log(f"  {c['data']} · {PROVE[c['gender']][0]:<6} · {c['livello']} ({c['coeff']}) · "
            f"{len(c['corridori']):>3} · {c['torneo']}")

    # 3. calcolo
    E, prev = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(e["livello"] for e in E.values())
    log(f"\nCorridori con un ELO: {len(E)} · stabili {livelli['stabile']} · provvisori {livelli['provvisorio']} · "
        f"non mostrati {livelli['nascosto']}")
    doppi = possibili_doppi(E, persone)
    log(f"Possibili stessi corridori rimasti separati: {len(doppi)}")
    for d in doppi:
        log(f"  · {d}")

    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (gare dal {DATA_VERIFICA}, coppie con almeno {SOGLIA_MOSTRA} gare alle spalle)")
    log("=" * 78)
    log(f"  Regole attuali (K {K_BASE}, nuovi ×{MOLT_NUOVO} per {PRIME_GARE} gare): {testo_previsioni(prev)}")
    varianti = [(f"K {k}", dict(k_base=k)) for k in (48, 64, 96, 128, 160, 192, 256, 320) if k != K_BASE]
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
    log("ABBINAMENTO CON IL DB ATHLETES (Disciplina = Freestyle Park)")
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
    log(f"Pagine di Athletes senza un corridore nelle gare dal 2025: {len(libere)}")
    for r in libere:
        log(f"  · {r['nome']} ({r['noc'] or 'NOC vuoto'})")

    stampa_classifiche(E)
    salva_json(E, esiti, classifiche, athletes, oggi)
    log(f"\n{FILE_JSON.name}: {len(E)} corridori, {len(classifiche)} classifiche")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 5. scrittura (solo Athletes; solo ELO BMX Free e ID UCI vuoti; solo abbinati)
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
            nuovi["ELO BMX Free"] = elo
        if not riga["id"] and k[1].startswith("ID:"):
            nuovi["ID UCI"] = k[1][3:]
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
