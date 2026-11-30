#!/usr/bin/env python3
"""ELO Shooting (scheda 60, sessione 3) – repo map-q-la28 · versione 1.4 del 30/11/2026

Novità della versione 1.4: in shooting-performance.json ogni gara porta anche il suo PODIO (primi 3 della
classifica, con nome, NOC e bandiera). Prima la pagina cercava il vincitore solo tra i tiratori con
l'ELO mostrato (almeno 3 gare): chi vinceva alla prima o seconda gara (es. Coppa del Mondo Cairo,
pistola 10m U) compariva come «—».

Novità della versione 1.3: scrive anche shooting-performance.json, il file COMPATTO letto dalla pagina
shooting-performance.html (solo ELO mostrati più tutti gli italiani; bandiera e pass LA28 presi da
Athletes). Athletes: si legge anche "🎟️Pass LA28" (solo lettura, se la proprietà c'è).

Novità della versione 1.2: i nomi INCOMPLETI delle righe da PDF ("YECHSHENKO", "ABUSHARIB Saeed Hamad R")
ricevono l'ID ISSF se, con lo stesso NOC, c'è UN SOLO tiratore il cui nome contiene tutte quelle parole
(o è contenuto in esse). Un nome di una sola parola deve avere almeno 5 lettere.

Novità della versione 1.1 (dopo la prima Solo prova del 30/11/2026, decisioni di Gualtiero):
  - K base 96 invece di 64: Brier 0,1948 contro 0,2045 e log-loss 0,576 contro 0,599
    (con un solo anno di gare i valori restavano troppo vicini a 1500); variante K 128 nel rapporto;
  - abbinamento: le pagine di coppia di Athletes ("Manu BHAKER/Sarabjot SINGH") sono escluse;
    una sola pagina con lo stesso nome, NOC uguale o vuoto e Disciplina vuota viene abbinata
    (come la vela 1.1);
  - AIN NON è considerato uguale a RUS o BLR: quei tiratori restano incerti (decisione del 30/11);
  - righe da PDF (Doha): la qualificazione si ordina per punteggio, perché le posizioni già scritte
    in Notion non vengono mai corrette quando si aggiungono righe mancanti.

Che cosa fa
-----------
1. Legge da Notion le righe del db "🎯 Agente Shooting" (una riga per tiratore e fase, scritte
   dall'agente shooting dal sito ISSF).
2. Per ogni gara ISSF e ogni specialità costruisce UNA classifica (decisione di Gualtiero del 29/11/2026):
     - prima i finalisti, nell'ordine della finale;
     - poi tutti gli altri, nell'ordine della qualificazione (chi è già finalista non si ripete);
     - DNS e DSQ esclusi (non hanno posizione);
     - una specialità senza finale (finale non ancora disputata) NON si calcola: entra al lancio
       successivo, quando la finale c'è.
3. Calcola l'ELO come la vela (scheda 34 §5):
     - un ELO separato per ciascuna delle 16 specialità (12 individuali + 4 squadre miste), partenza 1500;
     - ogni classifica = confronti a coppie: chi è davanti "batte" chi è dietro;
     - variazione = K / (N − 1) × somma di (risultato − atteso) contro gli altri N − 1, con
       K = 96 × coefficiente della gara (Olimpiadi 1,5 · Mondiali 1,25 · Finale di Coppa del Mondo 1,1 ·
       Coppa del Mondo 1,0 · Campionati continentali 0,9 · Giochi continentali 0,9);
     - tutti i rating di una classifica si aggiornano INSIEME, partendo dai valori di prima della gara;
     - nuovi tiratori (e nuove coppie): K × 1,5 nelle prime 3 gare (decisione del 30/11/2026);
     - squadre miste: la COPPIA è un'unica entità (stessi due tiratori, in qualunque ordine).
       Una coppia nuova parte come un equipaggio nuovo della vela: media degli ultimi ELO dei suoi due
       tiratori in quella specialità a squadre (1500 per chi non ne ha), avvicinata a 1500 del 20%;
     - inattività come judo e vela: 6 mesi interi senza effetto, poi −2% al mese della distanza da 1500.
4. Misura quanto bene l'ELO prevede l'ordine della classifica e confronta qualche variante.
5. Abbina ogni tiratore (solo individuali) a una pagina di Athletes (Sport = Shooting):
   ABBINATI / DA CREARE / INCERTI, come scherma e vela. Lo script NON crea pagine.
6. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV, shooting_raw.json.
7. Nel lancio vero scrive in Athletes, SOLO per gli abbinati:
     - "ELO Sho" (l'unico campo che viene riscritto): ELO della specialità principale (quella con più gare);
     - "ID ISSF" solo dove è vuoto;
   e salva shooting-elo.json per la pagina performance.

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO Sho" e "ID ISSF".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_shooting.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_shooting.py      lancio vero
  python elo_shooting.py --da-raw shooting_raw.json           collaudo con dati salvati (non tocca Notion)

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
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script ELO del repo map-q-la28
DS_SHOOTING = "425f48c9-aad9-813e-a856-000b9c9c8a64"   # data source del db "🎯 Agente Shooting"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"   # data source del db Athletes
NOMI_DB = {DS_SHOOTING: "🎯 Agente Shooting", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Shooting (scheda 60 §5)
COL_S = {"uid": "ID univoco", "nome": "Nome", "noc": "NOC", "id": "ID ISSF", "membri": "Membri",
         "id_membri": "ID ISSF membri", "disciplina": "Disciplina", "gender": "Gender", "fase": "Fase",
         "livello": "Livello", "torneo": "Torneo", "pos": "Pos", "punteggio": "Punteggio",
         "note": "Note", "data": "Data"}
# Nomi ESATTI delle proprietà di Athletes ("ID ISSF" ed "ELO Sho" create da Claude il 30/11/2026)
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "id": "ID ISSF", "elo": "ELO Sho"}
SCRIVIBILI_SEMPRE = {"ELO Sho"}       # valore calcolato, appartiene allo script
SCRIVIBILI_SE_VUOTI = {"ID ISSF"}     # solo se la cella è vuota

# Le 16 specialità: codice ISSF (2° pezzo dell'ID univoco) -> (nome breve, Disciplina di Athletes)
# Le Discipline di Athletes sono state lette in Notion il 30/11/2026.
SPECIALITA = {
    "ARM": ("Carabina 10m U", "Men's 10m Air Rifle"), "ARW": ("Carabina 10m D", "Women's 10m Air Rifle"),
    "R3PM": ("Carabina 3 pos. U", "Men's 50m Rifle 3 Positions"),
    "R3PW": ("Carabina 3 pos. D", "Women's 50m Rifle 3 Positions"),
    "APM": ("Pistola 10m U", "Men's 10m Air Pistol"), "APW": ("Pistola 10m D", "Women's 10m Air Pistol"),
    "RFPM": ("Pistola automatica U", "Men's 25m Rapid Fire Pistol"), "SPW": ("Pistola 25m D", "Women's 25m Pistol"),
    "TRM": ("Trap U", "Men's Trap"), "TRW": ("Trap D", "Women's Trap"),
    "SKM": ("Skeet U", "Men's Skeet"), "SKW": ("Skeet D", "Women's Skeet"),
    "ARMT": ("Carabina 10m mista", "10m Air Rifle Mixed Team"),
    "APMT": ("Pistola 10m mista", "10m Air Pistol Mixed Team"),
    "TRMT": ("Trap misto", "Trap Mixed Team"), "SKMT": ("Skeet misto", None),   # "Skeet Mixed Team" non c'è in Athletes
}
MISTE = {"ARMT", "APMT", "TRMT", "SKMT"}

# --- regole di calcolo (scheda 60 §10, decise da Gualtiero il 29-30/11/2026) ---
ELO_PARTENZA = 1500
K_BASE = 96                   # 64 nella versione 1.0; 96 deciso il 30/11/2026 dopo la Solo prova
COEFF_GARA = {"Olimpiadi": 1.5, "Campionati del Mondo": 1.25, "Finale di Coppa del Mondo": 1.1,
              "Coppa del Mondo": 1.0, "Campionati continentali": 0.9, "Giochi continentali": 0.9}
MOLT_NUOVO = 1.5              # K × 1,5 ...
PRIME_GARE = 3                # ... nelle prime 3 gare di un tiratore (o di una coppia) in quella specialità
SCONTO_CAMBIO = 0.20          # coppia nuova: quota della distanza da 1500 che si perde (come la vela)
MESI_SENZA_EFFETTO = 6        # inattività: 6 mesi interi senza effetto...
CALO = 0.02                   # ... poi -2% al mese della distanza da 1500
SOGLIA_MOSTRA = 3             # da 3 gare l'ELO è "provvisorio"
SOGLIA_STABILE = 6            # da 6 gare è "stabile"
DATA_VERIFICA = "2026-09-01"  # da qui si misura la bontà delle previsioni

TITOLI = {"WC", "OLY", "OC", "EC"}
TRASCRIZIONI = {"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH"}

PAUSA_NOTION = 0.35
LIMITE_NOTION = 10000
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 165)

FILE_JSON = CARTELLA / "shooting-elo.json"
FILE_RAW = CARTELLA / "shooting_raw.json"
FILE_PAGINA = CARTELLA / "shooting-performance.json"   # 1.3: per shooting-performance.html
FILE_RAPPORTO = CARTELLA / "rapporto_elo_shooting.txt"
CSV_ABBINATI = CARTELLA / "shooting_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "shooting_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "shooting_elo_incerti.csv"
CSV_PDF = CARTELLA / "shooting_elo_nomi_pdf.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_shooting.txt."""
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
    """Righe del db Agente Shooting, lette una Disciplina e una Fase alla volta (limite 10.000)."""
    props = schema(DS_SHOOTING)
    mancanti = [c for c in COL_S.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "🎯 Agente Shooting" non trovo le colonne: {", ".join(mancanti)}')
    discipline = [o["name"] for o in props[COL_S["disciplina"]]["select"]["options"]]
    righe, visti, conteggi = [], set(), []
    for disc in discipline:
        for fase in ("Qualificazione", "Finale"):
            filtro = {"and": [{"property": COL_S["disciplina"], "select": {"equals": disc}},
                              {"property": COL_S["fase"], "select": {"equals": fase}}]}
            pagine = interroga(DS_SHOOTING, filtro, f"{disc} {fase}")
            conteggi.append(len(pagine))
            for pg in pagine:
                if pg["id"] in visti:
                    continue
                visti.add(pg["id"])
                p = pg["properties"]
                righe.append({k: valore(p.get(c)) for k, c in COL_S.items()})
    log(f"Lettura del db Agente Shooting: {sum(conteggi)} righe in {len(conteggi)} ricerche "
        f"(la più grande: {max(conteggi or [0])})")
    return righe


def leggi_athletes():
    """Pagine di tiro del db Athletes (Sport = Shooting)."""
    props = schema(DS_ATHLETES)
    mancanti = [c for c in COL_A.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db Athletes non trovo le colonne: {", ".join(mancanti)}')
    atleti = []
    for pg in interroga(DS_ATHLETES, {"property": COL_A["sport"], "select": {"equals": "Shooting"}},
                        "Athletes, Sport = Shooting"):
        p = pg["properties"]
        atleti.append({"page": pg["id"].replace("-", ""), "nome": valore(p.get(COL_A["nome"])) or "",
                       "noc": valore(p.get(COL_A["noc"])) or "", "disc": valore(p.get(COL_A["disc"])) or [],
                       "id": (valore(p.get(COL_A["id"])) or "").strip(), "elo": valore(p.get(COL_A["elo"])),
                       # 1.3: solo lettura, per il simbolo «Q LA28» nella pagina
                       "pass": valore(p.get("🎟️Pass LA28")) or ""})
    return atleti


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID ISSF" quando la cella contiene già qualcosa."""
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
    """Tiene solo lettere vere e spazi; toglie apici, emoji, punteggiatura, mano [R]/[L] e titoli."""
    testo = re.sub(r"\[[RLrl]\]", " ", testo or "")
    out = []
    for ch in testo:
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
    """'SHENG Lihao' e 'Lihao Sheng' -> ('LIHAO', 'SHENG'): parole normalizzate in ordine alfabetico."""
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
def prepara_righe(grezze):
    """Controlla le righe lette. Restituisce (righe utili, scarti per motivo)."""
    righe, scarti = [], Counter()
    for r in grezze:
        parti = (r.get("uid") or "").split("|")
        if len(parti) < 4:
            scarti["ID univoco illeggibile"] += 1
            continue
        gara, codice, fase = parti[0], parti[1], parti[2]
        if codice not in SPECIALITA:
            scarti[f"specialità sconosciuta: '{codice}'"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif fase not in ("Q", "F"):
            scarti[f"fase sconosciuta: '{fase}'"] += 1
        elif not isinstance(r.get("pos"), (int, float)):
            scarti["senza posizione (DNS, DSQ): escluse"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        else:
            righe.append({**r, "gara": gara, "codice": codice, "fase_c": fase, "pos": int(r["pos"]),
                          "noc": (r.get("noc") or "").strip().upper(), "id": (r.get("id") or "").strip()})
    return righe, scarti


def indice_nomi(righe):
    """(NOC, parole del nome) -> insieme degli ID ISSF visti: serve a dare un ID alle righe da PDF."""
    indice = defaultdict(set)
    for r in righe:
        if r["codice"] in MISTE:
            nomi = [x.strip() for x in (r.get("membri") or "").split("/")]
            ids = [x.strip() for x in (r.get("id_membri") or "").split("/")]
            for n, i in zip(nomi, ids):
                if n and i:
                    indice[(r["noc"], parole_nome(n))].add(i)
        elif r["id"]:
            indice[(r["noc"], parole_nome(r["nome"]))].add(r["id"])
    return indice


def persona(nome, noc, ident, indice, uniti_pdf, codice):
    """Chiave di una persona: 'ID:<ID ISSF>' se c'è; per le righe da PDF si cerca lo stesso nome
    e NOC tra le righe con l'ID (un solo ID trovato = è lui); altrimenti 'N:<NOC>:<parole>'."""
    if ident:
        return f"ID:{ident}"
    parole = parole_nome(nome)
    trovati = indice.get((noc, parole), set())
    if len(trovati) == 1:
        i = next(iter(trovati))
        uniti_pdf.append((codice, noc, nome, i, "ID trovato con lo stesso nome e NOC"))
        return f"ID:{i}"
    if not trovati and parole and (len(parole) >= 2 or len(parole[0]) >= 5):
        # versione 1.2: nome incompleto nel PDF -> stesso NOC e nome contenuto (o che contiene), un solo ID
        insieme = set(parole)
        simili = set()
        for (n, p), ids in indice.items():
            if n == noc and (insieme <= set(p) or set(p) <= insieme) and len(set(p)) >= 1:
                simili |= ids
        if len(simili) == 1:
            i = next(iter(simili))
            uniti_pdf.append((codice, noc, nome, i, "ID trovato con nome parziale e stesso NOC (da controllare)"))
            return f"ID:{i}"
        trovati = simili
    uniti_pdf.append((codice, noc, nome, "", "nessun ID" if not trovati else f"{len(trovati)} ID possibili"))
    return f"N:{noc}:{' '.join(parole_nome(nome))}"


def costruisci_gare(righe):
    """Una classifica per gara e specialità: prima i finalisti (ordine della finale), poi gli altri
    (ordine della qualificazione). Restituisce (classifiche, senza finale, persone, nomi da PDF)."""
    indice = indice_nomi(righe)
    uniti_pdf, persone = [], {}
    gruppi = defaultdict(list)
    for r in righe:
        gruppi[(r["gara"], r["codice"])].append(r)

    def chiave(r):
        """Entità dell'ELO: (specialità, (persona,)) oppure (specialità, (persona1, persona2)) per le coppie."""
        if r["codice"] in MISTE:
            nomi = [x.strip() for x in (r.get("membri") or "").split("/") if x.strip()]
            ids = [x.strip() for x in (r.get("id_membri") or "").split("/")]
            ids += [""] * (len(nomi) - len(ids))
            membri = [persona(n, r["noc"], i, indice, uniti_pdf, r["codice"]) for n, i in zip(nomi, ids)]
            for n, m in zip(nomi, membri):
                persone.setdefault(m, {"nomi": Counter(), "noc": r["noc"]})["nomi"][n] += 1
            if len(membri) != 2:
                membri = [f"S:{r['noc']}:{r['nome']}"]          # componenti mancanti: la squadra con il suo nome
            return (r["codice"], tuple(sorted(membri)))
        p = persona(r["nome"], r["noc"], r["id"], indice, uniti_pdf, r["codice"])
        persone.setdefault(p, {"nomi": Counter(), "noc": r["noc"]})["nomi"][r["nome"]] += 1
        return (r["codice"], (p,))

    classifiche, senza_finale = [], []
    for (gara, codice), rr in gruppi.items():
        finale = sorted((r for r in rr if r["fase_c"] == "F"), key=lambda r: r["pos"])
        qual = [r for r in rr if r["fase_c"] == "Q"]
        if qual and all("da PDF" in (r.get("note") or "") for r in qual):
            # PDF di Doha: le posizioni di qualificazione sono ricalcolate dall'agente ordinando per punteggio;
            # se un lancio successivo aggiunge righe mancanti, quelle vecchie restano con la posizione vecchia.
            # Quindi qui si riordina per punteggio (a parità vale la posizione scritta).
            qual.sort(key=lambda r: (-(r.get("punteggio") or 0), r["pos"]))
        else:
            qual.sort(key=lambda r: r["pos"])
        if not finale:
            senza_finale.append(f"{rr[0].get('torneo')} · {SPECIALITA[codice][0]} ({len(qual)} in qualificazione)")
            continue
        ordine, viste = [], set()
        for r in finale + qual:
            k = chiave(r)
            if k in viste:
                continue                                       # finalista già messo: non si ripete
            viste.add(k)
            ordine.append((k, r))
        if len(ordine) < 2:
            continue
        classifiche.append({
            "id": f"{gara}|{codice}", "gara": gara, "codice": codice, "torneo": rr[0].get("torneo") or gara,
            "livello": rr[0]["livello"], "data": max(r["data"] for r in finale),
            "finalisti": len({chiave(r) for r in finale}),
            "tiratori": [(k, pos, r) for pos, (k, r) in enumerate(ordine, 1)]})
    classifiche.sort(key=lambda c: (c["data"], c["gara"], c["codice"]))
    return classifiche, senza_finale, persone, uniti_pdf


# ====================================================================== CALCOLO ELO (come la vela)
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
                prime=PRIME_GARE, sconto=SCONTO_CAMBIO, verifica_da=None):
    """ELO di tutte le entità (tiratore o coppia), classifica dopo classifica.
    Restituisce (E: chiave -> scheda, statistiche delle previsioni)."""
    E = {}
    ultimo_atleta = {}                # (specialità mista, persona) -> (rating dell'ultima sua coppia, data)
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}
    for cl in classifiche:
        coeff = COEFF_GARA[cl["livello"]] if usa_coeff else 1.0
        schede = []
        for k, pos, r in cl["tiratori"]:
            e = E.get(k)
            if e is None:
                partenza, da_coppie = float(ELO_PARTENZA), False
                if cl["codice"] in MISTE and len(k[1]) == 2:
                    # coppia nuova come un equipaggio nuovo della vela
                    valori = []
                    for p in k[1]:
                        prima = ultimo_atleta.get((cl["codice"], p))
                        if prima:
                            valori.append(con_inattivita(prima[0], prima[1], cl["data"]))
                            da_coppie = True
                        else:
                            valori.append(float(ELO_PARTENZA))
                    if da_coppie:
                        partenza = ELO_PARTENZA + (1 - sconto) * (sum(valori) / 2 - ELO_PARTENZA)
                e = E[k] = {"chiave": k, "codice": cl["codice"], "rating": partenza, "partenza": round(partenza),
                            "da_coppie": da_coppie, "n": 0, "ultima": None, "storico": [], "max": partenza,
                            "miglior_pos": None, "vittorie": 0, "podi": 0, "finali": 0, "nome": "", "noc": "",
                            "membri": ""}
            e["rating"] = con_inattivita(e["rating"], e["ultima"], cl["data"])
            schede.append((e, pos, r))
        N = len(schede)
        R = [e["rating"] for e, _, _ in schede]               # rating PRIMA della gara
        P = [pos for _, pos, _ in schede]
        if verifica_da and cl["data"] >= verifica_da:
            for i in range(N):
                if schede[i][0]["n"] < SOGLIA_MOSTRA:
                    continue
                for j in range(i + 1, N):
                    if schede[j][0]["n"] < SOGLIA_MOSTRA:
                        continue
                    a, c = (i, j) if P[i] < P[j] else (j, i)          # a = arrivato davanti
                    atteso = 1 / (1 + 10 ** ((R[c] - R[a]) / 400))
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
            e["finali"] += 1 if pos <= cl["finalisti"] else 0
            e["nome"], e["noc"], e["membri"] = r["nome"], r["noc"] or e["noc"], r.get("membri") or ""
            e["storico"].append([cl["data"], round(nuovo), cl["id"], pos, N])
            if cl["codice"] in MISTE:
                for p in e["chiave"][1]:
                    ultimo_atleta[(cl["codice"], p)] = (nuovo, cl["data"])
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
def persone_individuali(E, persone):
    """Raggruppa gli ELO individuali per persona e sceglie la specialità principale
    (quella con più gare; a parità, quella della gara più recente)."""
    P = {}
    for k, e in E.items():
        if e["codice"] in MISTE:
            continue
        p = k[1][0]
        P.setdefault(p, {"chiave": p, "spec": {}, "noc": e["noc"]})["spec"][e["codice"]] = e
    for p, s in P.items():
        s["principale"] = max(s["spec"].values(), key=lambda e: (e["n"], e["ultima"]))["codice"]
        s["noc"] = max(s["spec"].values(), key=lambda e: e["ultima"])["noc"]
        s["nomi"] = list(persone.get(p, {}).get("nomi", Counter()) or [s["spec"][s["principale"]]["nome"]])
        s["nome"] = Counter(persone.get(p, {}).get("nomi", {})).most_common(1)[0][0] if persone.get(p) \
            else s["spec"][s["principale"]]["nome"]
        s["id"] = p[3:] if p.startswith("ID:") else ""
    return P


def abbina(P, athletes):
    """Divide i tiratori in abbinati / da creare / incerti (regole di scherma e vela):
      1. pagina con lo stesso ID ISSF -> abbinato;
      2. una sola pagina con lo stesso nome, lo stesso NOC (o NOC vuoto) e una specialità del tiratore
         in Disciplina -> abbinato; se la pagina è l'unica candidata, basta il nome quasi uguale con
         la specialità, oppure la Disciplina vuota con lo stesso NOC (come la vela 1.1);
      3. nomi simili o più candidati -> incerto;  4. nessuna pagina somigliante -> da creare."""
    disc_di = {d: c for c, (_, d) in SPECIALITA.items() if d}
    for r in athletes:
        r["_nome"] = parole_nome(r["nome"])
        r["_codice"] = codice_noc(r["noc"])
        r["_spec"] = {disc_di[d] for d in r["disc"] if d in disc_di}
        r["_solo_squadre"] = bool(r["_spec"]) and all(c in MISTE for c in r["_spec"])
    # pagine candidate per il nome: senza ID ISSF, non solo a squadre e non pagine di coppia ("A/B")
    liberi = [r for r in athletes if not r["id"] and not r["_solo_squadre"] and "/" not in r["nome"]]
    per_id = defaultdict(list)
    for r in athletes:
        if r["id"]:
            per_id[r["id"]].append(r)
    esiti, certi_per_pagina = {}, defaultdict(list)
    for p, s in P.items():
        if s["id"] and s["id"] in per_id:
            righe = per_id[s["id"]]
            esiti[p] = ({"esito": "abbinato", "page": righe[0]["page"], "motivo": "ID ISSF", "candidati": righe}
                        if len(righe) == 1 else
                        {"esito": "incerto", "page": None, "candidati": righe,
                         "motivo": f"ID ISSF presente in {len(righe)} pagine di Athletes"})
            continue
        nomi = [parole_nome(n) for n in s["nomi"]]
        spec = set(s["spec"])
        esatti = [r for r in liberi if r["_nome"] in nomi]
        simili = [r for r in liberi if r not in esatti and any(nomi_simili(n, r["_nome"]) for n in nomi)]
        buoni = [r for r in esatti if (not r["_codice"] or r["_codice"] == s["noc"]) and r["_spec"] & spec]
        unica = (esatti + simili)[0] if len(esatti) + len(simili) == 1 else None
        accetta, come = False, ""
        if len(buoni) == 1 and len(esatti) == 1 and not simili:
            accetta, unica = True, buoni[0]
            come = "nome + NOC + specialità" if unica["_codice"] else "nome + specialità (NOC vuoto in Athletes)"
        elif unica is not None:
            stesso_noc = unica["_codice"] == s["noc"]
            noc_ok = stesso_noc or not unica["_codice"]
            spec_ok = bool(unica["_spec"] & spec)
            if noc_ok and spec_ok:
                accetta, come = True, "nome quasi uguale + NOC + specialità"
            elif noc_ok and not unica["_spec"] and unica in esatti:
                # versione 1.1, come la vela: nome identico, unica pagina, Disciplina vuota, NOC uguale o vuoto
                accetta, come = True, ("nome + NOC (Disciplina vuota in Athletes)" if stesso_noc
                                       else "nome (NOC e Disciplina vuoti in Athletes)")
        if accetta:
            esiti[p] = {"esito": "abbinato", "page": unica["page"], "motivo": come, "candidati": [unica]}
            certi_per_pagina[unica["page"]].append(p)
        elif esatti or simili:
            motivi = []
            if len(esatti) > 1:
                motivi.append(f"{len(esatti)} pagine con lo stesso nome")
            for r in esatti[:3]:
                diff = []
                if r["_codice"] and r["_codice"] != s["noc"]:
                    diff.append(f"NOC {r['_codice']}")
                if not r["_spec"] & spec:
                    diff.append("specialità diversa" if r["_spec"] else "Disciplina vuota")
                motivi.append("stesso nome" + (", ma " + " e ".join(diff) if diff else ""))
            if simili:
                motivi.append("nome simile: " + ", ".join(r["nome"] for r in simili[:3]))
            esiti[p] = {"esito": "incerto", "page": None, "motivo": "; ".join(motivi), "candidati": esatti + simili}
        else:
            esiti[p] = {"esito": "da creare", "page": None, "motivo": "nessuna pagina somigliante", "candidati": []}
    # due tiratori abbinati alla STESSA pagina: nessuno dei due è certo
    for page, chiavi in certi_per_pagina.items():
        if len(chiavi) > 1:
            for p in chiavi:
                esiti[p].update(esito="incerto", page=None,
                                motivo=f"{len(chiavi)} tiratori ISSF abbinati alla stessa pagina")
    prese = {e["page"] for e in esiti.values() if e["esito"] == "abbinato"}
    for e in esiti.values():
        if e["esito"] == "incerto" and not e["motivo"].startswith("ID ISSF"):
            rimasti = [r for r in e["candidati"] if r["page"] not in prese]
            if not rimasti:
                e.update(esito="da creare", motivo="l'unica pagina somigliante è già abbinata a un altro tiratore",
                         candidati=[])
            else:
                e["candidati"] = rimasti
    return esiti


# ====================================================================== USCITE
def nome_entita(e, persone):
    if e["codice"] in MISTE:
        return f"{e['nome']} ({e['membri']})" if e["membri"] else e["nome"]
    p = e["chiave"][1][0]
    nomi = persone.get(p, {}).get("nomi")
    return nomi.most_common(1)[0][0] if nomi else e["nome"]


def nome_athletes(nome_issf):
    """'SHENG Lihao' (ISSF) -> 'Lihao SHENG' (formato di Athletes)."""
    parole = nome_issf.split()
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    return " ".join(altri + cognome) if cognome and altri else nome_issf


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


def stampa_classifiche(E, persone, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO DI PROVA (primi {quanti} per specialità, solo ELO mostrati; più gli italiani)")
    log("=" * 78)
    for codice, (breve, _) in SPECIALITA.items():
        tutte = [e for e in E.values() if e["codice"] == codice]
        if not tutte:
            continue
        lista = sorted((e for e in tutte if e["livello"] != "nascosto"), key=lambda e: -e["elo"])
        log(f"\n{breve}  ({len(lista)} con ELO mostrato su {len(tutte)})")
        for i, e in enumerate(lista, 1):
            ita = e["noc"] == "ITA"
            if i <= quanti or ita:
                segno = "  ← Italia" if ita and i > quanti else ""
                log(f"  {i:>3}. {nome_entita(e, persone)[:48]:<48} {e['noc']:<4} {e['elo']:7.0f}  "
                    f"{e['n']:>2} gare, migliore {e['miglior_pos']}°{tag(e)}{segno}")


def salva_elenchi(P, esiti, per_page, uniti_pdf):
    def base(p):
        s = P[p]
        e = s["spec"][s["principale"]]
        return [s["nome"], s["noc"], s["id"], SPECIALITA[s["principale"]][0], round(e["elo"]), e["n"], e["livello"]]
    intest = ["Nome ISSF", "NOC", "ID ISSF", "Specialità principale", "ELO", "Gare", "Livello"]
    ordina = lambda p: (-P[p]["spec"][P[p]["principale"]]["n"], P[p]["nome"])
    ab = sorted((p for p, e in esiti.items() if e["esito"] == "abbinato"), key=ordina)
    dc = sorted((p for p, e in esiti.items() if e["esito"] == "da creare"), key=ordina)
    inc = sorted((p for p, e in esiti.items() if e["esito"] == "incerto"), key=ordina)
    scrivi_csv(CSV_ABBINATI, intest + ["Pagina Athletes", "NOC Athletes", "Come", "Link"],
               [base(p) + [per_page[esiti[p]["page"]]["nome"], per_page[esiti[p]["page"]]["noc"],
                           esiti[p]["motivo"], link(esiti[p]["page"])] for p in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes", "Disciplina da scegliere"],
               [base(p) + [nome_athletes(P[p]["nome"]), SPECIALITA[P[p]["principale"]][1]] for p in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | disciplina | link)"],
               [base(p) + [esiti[p]["motivo"],
                           " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {'/'.join(r['disc']) or '-'} | "
                                       f"{link(r['page'])}" for r in esiti[p]["candidati"][:4])] for p in inc])
    scrivi_csv(CSV_PDF, ["Specialità", "NOC", "Nome nel PDF", "ID ISSF trovato", "Esito"],
               sorted(set(uniti_pdf)))
    return ab, dc, inc


def salva_json(E, P, esiti, classifiche, persone, oggi):
    """shooting-elo.json: ciò che serve alla pagina. Una voce per tiratore (o coppia) e specialità."""
    voci = []
    for k, e in sorted(E.items(), key=lambda x: -x[1]["elo"]):
        individuale = e["codice"] not in MISTE
        p = k[1][0] if individuale else None
        s = P.get(p) if p else None
        voci.append({"nome": nome_entita(e, persone), "noc": e["noc"], "specialita": e["codice"],
                     "coppia": not individuale, "membri": e["membri"] or None,
                     "id_issf": (s or {}).get("id") or None,
                     "principale": bool(s and s["principale"] == e["codice"]),
                     "notion": (esiti.get(p, {}).get("page") or None) if p else None,
                     "elo": round(e["elo"]), "elo_max": round(e["max"]), "partenza": e["partenza"],
                     "livello": e["livello"], "gare": e["n"], "miglior_pos": e["miglior_pos"],
                     "vittorie": e["vittorie"], "podi": e["podi"], "finali": e["finali"], "ultimo": e["ultima"],
                     "storico": e["storico"]})
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "nuovi": {"moltiplicatore": MOLT_NUOVO, "prime_gare": PRIME_GARE},
                       "sconto_coppia_nuova": SCONTO_CAMBIO,
                       "inattivita": {"mesi_senza_effetto": MESI_SENZA_EFFETTO, "calo_mensile": CALO},
                       "soglia_provvisorio": SOGLIA_MOSTRA, "soglia_stabile": SOGLIA_STABILE},
            "specialita": {c: {"nome": b, "disciplina": d} for c, (b, d) in SPECIALITA.items()},
            "gare": [{"id": c["id"], "torneo": c["torneo"], "livello": c["livello"], "specialita": c["codice"],
                      "data": c["data"], "tiratori": len(c["tiratori"]), "finalisti": c["finalisti"]}
                     for c in classifiche],
            "tiratori": voci}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def salva_pagina(E, P, esiti, classifiche, persone, athletes, oggi):
    """shooting-performance.json (1.3): il file COMPATTO della pagina shooting-performance.html.

    Chiavi corte per tenerlo leggero sul telefono:
      gare: "gara|specialità" -> [torneo, livello, data, tiratori in classifica, podio]
            podio (1.4) = [[nome, NOC, bandiera, posizione nell'elenco t oppure -1], ...] per 1°, 2° e 3°
      t[]:  s = specialità, n = nome, c = NOC, f = bandiera, q = 1 se ha la Q in Athletes, m = membri (coppie),
            v = ELO, x = ELO massimo, l = livello ("s" stabile, "p" provvisorio, "h" non mostrato),
            g = gare, b = miglior posizione, w = vittorie, p = podi, fi = finali, u = ultima gara,
            st = storico [[data, ELO dopo la gara, "gara|specialità", posizione, tiratori], ...]
    Ci sono solo gli ELO mostrati (provvisori e stabili) e, in più, TUTTI gli italiani."""
    per_page = {r["page"]: r for r in athletes}
    bandiera = {}                                    # "ITA" -> "🇮🇹", dalle pagine di Athletes
    for r in athletes:
        m = re.match(r"^(\W+?)([A-Z]{3})$", (r.get("noc") or "").strip())
        if m:
            bandiera.setdefault(m.group(2), m.group(1))
    livelli = {"stabile": "s", "provvisorio": "p", "nascosto": "h"}
    voci = []
    posto_in_t = {}                                  # 1.4: chiave dell'entità -> posizione nell'elenco t
    for k, e in sorted(E.items(), key=lambda x: -x[1]["elo"]):
        if e["livello"] == "nascosto" and e["noc"] != "ITA":
            continue
        posto_in_t[k] = len(voci)
        q = 0
        if e["codice"] not in MISTE:
            pagina = per_page.get(esiti.get(k[1][0], {}).get("page") or "")
            q = 1 if pagina and pagina.get("pass") == "Q" else 0
        v = {"s": e["codice"], "n": nome_entita(e, persone) if e["codice"] not in MISTE else e["nome"],
             "c": e["noc"], "f": bandiera.get(e["noc"], ""), "v": round(e["elo"]), "x": round(e["max"]),
             "l": livelli[e["livello"]], "g": e["n"], "b": e["miglior_pos"], "w": e["vittorie"], "p": e["podi"],
             "fi": e["finali"], "u": e["ultima"], "st": e["storico"]}
        if e["codice"] in MISTE:
            v["m"] = e["membri"]
        if q:
            v["q"] = 1
        voci.append(v)
    def podio(c):
        """1.4: i primi 3 della classifica, anche se il loro ELO non è ancora mostrato."""
        primi = []
        for k, pos, r in c["tiratori"][:3]:
            e = E[k]
            if e["codice"] in MISTE:
                nome = r.get("membri") or r["nome"]          # per le coppie i due tiratori
            else:
                nome = nome_entita(e, persone)
            noc = r["noc"] or e["noc"]
            primi.append([nome, noc, bandiera.get(noc, ""), posto_in_t.get(k, -1)])
        return primi

    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "nuovi": [MOLT_NUOVO, PRIME_GARE], "soglie": [SOGLIA_MOSTRA, SOGLIA_STABILE]},
            "specialita": {c: {"nome": b, "disciplina": d, "mista": c in MISTE,
                               "gruppo": "Tiro a volo" if c[:2] in ("TR", "SK") else "Tiro a segno"}
                           for c, (b, d) in SPECIALITA.items()},
            "gare": {c["id"]: [c["torneo"], c["livello"], c["data"], len(c["tiratori"]), podio(c)]
                     for c in classifiche},                   # 1.4: tutte le gare, con il podio
            "totali": {"entita": len(E), "mostrati": sum(1 for e in E.values() if e["livello"] != "nascosto"),
                       "classifiche": len(classifiche)},
            "t": voci}
    FILE_PAGINA.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(voci)


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Shooting 1.4 · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'} "
        f"· data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        grezze, athletes = raw["righe"], raw["athletes"]
    else:
        grezze = leggi_righe()
        athletes = leggi_athletes()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes}, ensure_ascii=False),
                            encoding="utf-8")
    log(f"Righe lette dal db Agente Shooting: {len(grezze)}")
    log(f"Pagine di Athletes con Sport = Shooting: {len(athletes)}, con ID ISSF già compilato: "
        f"{sum(1 for r in athletes if r['id'])}")

    # 2. classifiche
    righe, scarti = prepara_righe(grezze)
    log(f"Righe usate: {len(righe)}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    classifiche, senza_finale, persone, uniti_pdf = costruisci_gare(righe)
    log(f"Classifiche (gara × specialità): {len(classifiche)} · tiratori in classifica: "
        f"{sum(len(c['tiratori']) for c in classifiche)}")
    if senza_finale:
        log(f"Specialità senza finale (non calcolate, entrano al prossimo lancio): {len(senza_finale)}")
        for s in senza_finale[:20]:
            log(f"  · {s}")
    log(f"Nomi senza ID ISSF (righe da PDF): {len(set(uniti_pdf))} · ID trovato per nome e NOC: "
        f"{len({u for u in uniti_pdf if u[3]})} (dettagli in {CSV_PDF.name})")
    log("\nClassifiche in ordine di calcolo (data della finale · specialità · livello e coefficiente · tiratori):")
    for c in classifiche:
        log(f"  {c['data']} · {SPECIALITA[c['codice']][0]:<20} · {c['livello']} ({COEFF_GARA[c['livello']]}) · "
            f"{len(c['tiratori']):>3} · {c['torneo']}")

    # 3. calcolo
    E, prev = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(e["livello"] for e in E.values())
    log(f"\nEntità con un ELO (tiratore o coppia × specialità): {len(E)} · stabili {livelli['stabile']} · "
        f"provvisorie {livelli['provvisorio']} · non mostrate {livelli['nascosto']}")
    coppie_da = [e for e in E.values() if e["da_coppie"]]
    log(f"Coppie miste partite dall'ELO delle coppie precedenti dei loro tiratori: {len(coppie_da)}")

    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (gare dal {DATA_VERIFICA}, coppie con almeno {SOGLIA_MOSTRA} gare alle spalle)")
    log("=" * 78)
    log(f"  Regole decise (K {K_BASE}, nuovi ×{MOLT_NUOVO} per {PRIME_GARE} gare): {testo_previsioni(prev)}")
    for nome, opz in [("K 48", dict(k_base=48)), ("K 64", dict(k_base=64)), ("K 128", dict(k_base=128)),
                      ("senza moltiplicatore nuovi", dict(molt_nuovo=1.0)),
                      ("senza coefficienti gara", dict(usa_coeff=False))]:
        _, p = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  Variante {nome:<28} {testo_previsioni(p)}")
    log("  (davanti il favorito: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " a caso: 50%, Brier 0,25, log-loss 0,693)")

    # 4. abbinamento con Athletes (solo individuali)
    P = persone_individuali(E, persone)
    esiti = abbina(P, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(P, esiti, per_page, uniti_pdf)
    mostrato = lambda p: P[p]["spec"][P[p]["principale"]]["livello"] != "nascosto"
    log("\n" + "=" * 78)
    log("ABBINAMENTO CON IL DB ATHLETES (solo tiratori individuali, Sport = Shooting)")
    log("=" * 78)
    log(f"Tiratori: {len(P)} · in più specialità: {sum(1 for s in P.values() if len(s['spec']) > 1)}")
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[p]['motivo'] for p in ab))}); con ELO mostrato: "
        f"{sum(1 for p in ab if mostrato(p))}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for p in dc if mostrato(p))}")
    log(f"Incerti: {len(inc)}; con ELO mostrato: {sum(1 for p in inc if mostrato(p))}")
    for p in inc[:60]:
        s = P[p]
        log(f"  · {s['nome']} ({s['noc']}, {SPECIALITA[s['principale']][0]}) → {esiti[p]['motivo']}")
    log("Da creare con ELO mostrato e NOC ITA: " + (", ".join(
        P[p]["nome"] for p in dc if mostrato(p) and P[p]["noc"] == "ITA") or "nessuno"))
    usate = {esiti[p]["page"] for p in ab}
    individuali = [r for r in athletes if not r.get("_solo_squadre")]
    log(f"Pagine individuali di tiro in Athletes: {len(individuali)}, abbinate: {len(usate)}")

    stampa_classifiche(E, persone)
    salva_json(E, P, esiti, classifiche, persone, oggi)
    n_pagina = salva_pagina(E, P, esiti, classifiche, persone, athletes, oggi)
    log(f"{FILE_PAGINA.name}: {n_pagina} voci per la pagina (ELO mostrati + italiani)")
    log(f"\n{FILE_JSON.name}: {len(E)} voci, {len(classifiche)} classifiche")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 5. scrittura (solo Athletes; solo ELO Sho e ID ISSF vuoti; solo abbinati)
    log("\n" + "=" * 78)
    log("SCRITTURA IN ATHLETES")
    log("=" * 78)
    aggiornate = invariate = errori = 0
    for p in ab:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia.")
            return 1
        riga = per_page[esiti[p]["page"]]
        elo = round(P[p]["spec"][P[p]["principale"]]["elo"])
        nuovi = {}
        if riga["elo"] is None or round(riga["elo"]) != elo:
            nuovi["ELO Sho"] = elo
        if not riga["id"] and P[p]["id"]:
            nuovi["ID ISSF"] = P[p]["id"]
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
