#!/usr/bin/env python3
"""ELO Taekwondo (scheda 62) – repo map-q-la28

Versione 0.3 (30/11/2026): oltre all'ELO prepara taekwondo-performance.json, il file della pagina
taekwondo-performance.html (ELO, WON del db Athletes, incontri, piazzamenti, testa a testa).
Versione 0.2 (30/11/2026): regole confermate da Gualtiero (K 40, squalifiche 0-0 escluse,
nessun margine di vittoria; proprietà "ELO TKD" e "ID WT" create in Athletes)

Che cosa fa
-----------
1. Legge da Notion gli incontri del db "🦵 Agente Taekwondo" (scritti dall'agente WT, scheda 61).
2. Riconosce gli atleti: lo stesso atleta può comparire con l'ID WT (gare principali) o solo con
   nome + NOC (Open e President's Cup), e può cambiare NOC (es. RUS -> AIN). Lo script unisce
   questi "pezzi" in una sola persona (vedi `riconosci_atleti`).
3. Calcola un rating ELO per ogni atleta (uno solo per atleta, su tutte le categorie di peso),
   incontro dopo incontro, con le regole decise da Gualtiero il 30/11/2026:
     - probabilità attesa E = 1 / (1 + 10^((Rb - Ra)/400)), partenza 1500;
     - K = 40 × coefficiente del livello × 1,5 nei primi 8 incontri dell'atleta;
     - coefficienti: Giochi Olimpici 1,4 · Mondiali 1,3 · GP Final 1,25 · Grand Prix 1,15 ·
       Grand Slam 1,15 · GP Challenge 1,05 · continentali 1,05 · Giochi multisport 1,0 ·
       President's Cup 0,95 · Open 0,85 · Altra riconosciuta 0,85;
     - esclusi i ritiri prima dell'incontro (Decisione = WDR) e le squalifiche DSQ/DQB con 0-0
       (squalifiche al peso: incontro non disputato);
     - nessun margine di vittoria.
4. Misura quanto bene l'ELO prevede i risultati e confronta alcune varianti (K, margine di
   vittoria, esclusione delle squalifiche, inattività): servono a confermare le scelte.
5. Abbina ogni atleta a una riga del db Athletes (Sport = Taekwondo):
     ABBINATI (per ID WT, oppure nome + NOC + genere) · DA CREARE (lo script NON crea righe) ·
     INCERTI (decide Gualtiero).
6. In "Solo prova" (DRY_RUN=true) NON scrive nulla su Notion: stampa elenchi, classifiche e
   statistiche, salva i CSV e taekwondo-performance.json negli Artifacts.
7. Nel lancio vero scrive in Athletes, SOLO per gli abbinati:
     - "ELO TKD" (l'unico campo che viene riscritto);
     - "ID WT" solo dove è vuoto;
   e salva taekwondo-performance.json per la pagina (il workflow lo mette nel repository).
8. Per la pagina legge da Athletes anche "WON 🔺" (formula), "🎟️Pass LA28" e "DOB" (solo lettura).

REGOLA FONDAMENTALE (README regola 10): nessuna operazione su Athletes elimina dati.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO TKD" e "ID WT".
Le proprietà "ELO TKD" (Numero) e "ID WT" (Testo) esistono in Athletes dal 30/11/2026.

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_taekwondo.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_taekwondo.py      lancio vero
  python elo_taekwondo.py --da-raw dati.json                   collaudo con dati salvati (non tocca Notion)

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
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script del repo map-q-la28
DS_TKD = "426f48c9-aad9-8149-9eee-000b90e77ef2"        # data source del db "🦵 Agente Taekwondo"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"   # data source del db Athletes
NOMI_DB = {DS_TKD: "🦵 Agente Taekwondo", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Taekwondo (scheda 61 §6). 1 = vincitore, 2 = sconfitto.
COL_T = {"uid": "ID univoco", "id1": "ID WT 1", "id2": "ID WT 2",
         "p1": "Player 1", "p2": "Player 2", "noc1": "NOC 1", "noc2": "NOC 2",
         "gender": "Gender", "cat": "Categoria", "score": "Score", "dec": "Decisione",
         "turno": "Turno", "data": "Data", "livello": "Livello", "torneo": "Torneo"}
# Proprietà di Athletes (nomi ESATTI). "ID WT" ed "ELO TKD" create il 30/11/2026 (scheda 62).
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "id_wt": "ID WT", "elo": "ELO TKD",
         # solo lettura, per la pagina (0.3): indice WON, qualificazione certa, data di nascita
         "won": "WON 🔺", "pass": "🎟️Pass LA28", "dob": "DOB"}
COLONNE_NUOVE_A = {"ID WT", "ELO TKD"}       # se mancano: in prova solo un avviso, nel lancio vero stop
SPORT_ATHLETES = "Taekwondo"                 # valore di Sport in Athletes [DA VERIFICARE]
SCRIVIBILI_SEMPRE = {"ELO TKD"}              # valore calcolato, appartiene allo script
SCRIVIBILI_SE_VUOTI = {"ID WT"}              # solo se la cella è vuota

# --- regole di calcolo (decise da Gualtiero il 30/11/2026) ---
ELO_PARTENZA = 1500
K_BASE = 40                                  # deciso da Gualtiero il 30/11/2026 (migliore di 32 nel collaudo)
COEFF_LIVELLO = {                            # chiave = valore della colonna "Livello"
    "Giochi Olimpici": 1.4, "Campionati del Mondo": 1.3, "Grand Prix Final": 1.25,
    "Grand Prix": 1.15, "Grand Slam": 1.15, "Grand Prix Challenge": 1.05,
    "Campionati continentali": 1.05, "Giochi multisport": 1.0, "President's Cup": 0.95,
    "Open": 0.85, "Altra riconosciuta": 0.85,
}
SOGLIA_NUOVO = 8                             # nei primi 8 incontri dell'atleta il K si moltiplica per...
MOLT_NUOVO = 1.5                             # ... 1,5, così il rating si assesta prima
DECISIONI_ESCLUSE = {"WDR"}                  # ritiri prima dell'incontro (decisione di Gualtiero)
# Decisione di Gualtiero (30/11/2026): una squalifica (DSQ/DQB) con punteggio 0-0 è quasi sempre una
# squalifica al peso ("Win by DSQ on Weigh In"): l'incontro non si è disputato, come un WDR.
ESCLUDI_SQUALIFICHE_0_0 = True
# Margine di vittoria: SPENTO per decisione di Gualtiero (30/11/2026); resta solo per il confronto nel rapporto
USA_MARGINE = False                          # se True, 2-0 e RSC/PTG/SUP peserebbero un po' di più
MARGINE = {"netto": 1.10, "2-0": 1.05, "2-1": 0.95}   # poi diviso per la media, come nella scherma
DECISIONI_NETTE = {"RSC", "PTG", "SUP"}      # l'arbitro ferma l'incontro, distacco, superiorità
USA_INATTIVITA = True                        # come judo e scherma: 6 mesi senza effetto, poi -2%/mese
MESI_SENZA_EFFETTO = 6
CALO_MENSILE = 0.02
# Soglie per mostrare l'ELO (come la scherma; confermate da Gualtiero il 30/11/2026)
SOGLIA_MOSTRA = 10
SOGLIA_STABILE = 20
MIN_GARE = 3
# Da questa data si misura la bontà delle previsioni (i primi 13 mesi servono ad "assestare" i rating)
DATA_VERIFICA = "2026-03-01"

# Ordine dei turni nella stessa gara (la Data è l'ultimo giorno della gara per tutti gli incontri)
ORDINE_TURNI = {"Tabellone da 128": 0, "Tabellone da 64": 1, "Tabellone da 32": 2,
                "Tabellone da 16": 3, "Quarti di finale": 4, "Semifinale": 5,
                "Finale 3° posto": 6, "Finale": 7}
# Categoria olimpica di riferimento per ogni peso (come il ranking olimpico WT, che somma i punti
# delle due categorie mondiali vicine) [DA VERIFICARE]
CATEGORIA_OLIMPICA = {
    "Men -54kg": "Men -58kg", "Men -58kg": "Men -58kg", "Men -63kg": "Men -68kg", "Men -68kg": "Men -68kg",
    "Men -74kg": "Men -80kg", "Men -80kg": "Men -80kg", "Men -87kg": "Men +80kg", "Men +87kg": "Men +80kg",
    "Men +80kg": "Men +80kg",
    "Women -46kg": "Women -49kg", "Women -49kg": "Women -49kg", "Women -53kg": "Women -57kg",
    "Women -57kg": "Women -57kg", "Women -62kg": "Women -67kg", "Women -67kg": "Women -67kg",
    "Women -73kg": "Women +67kg", "Women +73kg": "Women +67kg", "Women +67kg": "Women +67kg"}
CATEGORIE = ["Men -54kg", "Men -58kg", "Men -63kg", "Men -68kg", "Men -74kg", "Men -80kg",
             "Men -87kg", "Men +80kg", "Men +87kg", "Women -46kg", "Women -49kg", "Women -53kg",
             "Women -57kg", "Women -62kg", "Women -67kg", "Women -73kg", "Women +67kg", "Women +73kg"]
OLIMPICHE = {"Men -58kg", "Men -68kg", "Men -80kg", "Men +80kg",
             "Women -49kg", "Women -57kg", "Women -67kg", "Women +67kg"}

# Codici NOC "neutrali": lo stesso atleta può comparire con il codice neutrale o con quello del suo paese.
# AIN = atleti neutrali individuali (russi e bielorussi); TRT/RTA = squadra dei rifugiati.
NEUTRALI = {"AIN": {"RUS", "BLR"}}
RIFUGIATI = {"TRT", "RTA", "EOR"}

# Disciplina in Athletes: "Men's -58kg", "Women's -57kg TAE", anche senza apostrofo ("Men -55kg")
RE_DISCIPLINA = re.compile(r"^\W*(Men|Women)'?s?\s*([+-]\s*\d+)\s*kg", re.I)

PAUSA_NOTION = 0.35
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 165)
LIMITE_NOTION = 10000   # una ricerca dell'API Notion restituisce al massimo 10.000 righe (README regola 11)

FILE_JSON = CARTELLA / "taekwondo-performance.json"   # il file letto da taekwondo-performance.html
FILE_RAPPORTO = CARTELLA / "rapporto_elo_taekwondo.txt"
CSV_ABBINATI = CARTELLA / "taekwondo_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "taekwondo_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "taekwondo_elo_incerti.csv"
CSV_IDENTITA = CARTELLA / "taekwondo_elo_identita.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_taekwondo.txt."""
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
    if t == "formula":                       # es. "WON 🔺": il risultato può essere numero, testo o data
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
    """Incontri del db Agente Taekwondo, letti per Categoria (18 ricerche da circa 1.500 righe)
    per il limite delle 10.000 righe dell'API Notion. Se una arriva al limite lo script si ferma."""
    props = colonne_db(DS_TKD)
    mancanti = [c for c in COL_T.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "{NOMI_DB[DS_TKD]}" non trovo le colonne: {", ".join(mancanti)}')
    incontri, visti = [], set()
    for cat in CATEGORIE:
        pagine = interroga(DS_TKD, {"property": COL_T["cat"], "select": {"equals": cat}})
        if len(pagine) >= LIMITE_NOTION:
            sys.exit(f"ERRORE: {cat}: {len(pagine)} righe, è il limite di Notion. Va divisa ancora la lettura.")
        for pg in pagine:
            if pg["id"] in visti:
                continue
            visti.add(pg["id"])
            p = pg["properties"]
            incontri.append({k: (valore(p.get(c)) or "") for k, c in COL_T.items()})
        log(f"  letti {cat}: {len(pagine)} incontri")
    return incontri


def leggi_athletes():
    """Atleti del taekwondo in Athletes. Restituisce (righe, colonne nuove mancanti, bandiere).
    bandiere = {"ITA": "🇮🇹", ...}, prese dalle opzioni del select NOC (es. "🇮🇹ITA")."""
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
                       "id_wt": (valore(p.get(COL_A["id_wt"])) or "").strip() if COL_A["id_wt"] in props else "",
                       "elo": valore(p.get(COL_A["elo"])) if COL_A["elo"] in props else None,
                       "won": valore(p.get(COL_A["won"])), "q": valore(p.get(COL_A["pass"])) == "Q",
                       "dob": valore(p.get(COL_A["dob"])) or ""})
    return atleti, nuove_mancanti, bandiere


def aggiorna_riga(atleta, nuovi):
    """Scrive in una riga ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID WT" quando la cella contiene già qualcosa."""
    props = {}
    for col, val in nuovi.items():
        if col in SCRIVIBILI_SEMPRE:
            props[col] = {"number": val}
        elif col in SCRIVIBILI_SE_VUOTI:
            if atleta["id_wt"]:
                continue                     # la cella è già compilata: non la tocco
            props[col] = {"rich_text": [{"text": {"content": str(val)}}]}
        else:
            raise RuntimeError(f"tentativo di scrivere la colonna non ammessa '{col}': bloccato")
    if props:
        chiama("PATCH", f"pages/{atleta['page']}", {"properties": props})
    return bool(props)


# ====================================================================== NOMI
def senza_accenti(testo):
    t = unicodedata.normalize("NFKD", testo or "")
    return "".join(c for c in t if not unicodedata.combining(c))


def pulisci_nome(nome):
    """Toglie da un nome di Athletes i simboli aggiunti a mano: medaglie in apice ('ᵒᶜ⁺ʷᶜ', '²ˣʷᶜ'),
    emoji ('⛔️', '💉') e tabulazioni. Una parola resta solo se è fatta di lettere, apostrofi e trattini."""
    buone = []
    for parola in (nome or "").split():
        if all(unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo") or c in "'-’." for c in parola):
            buone.append(parola)
    return " ".join(buone)


def chiave_nome(nome):
    """Nome normalizzato per confronti: maiuscole, niente accenti, punteggiatura, spazi doppi.
    'SOUZA João Victor' e 'SOUZA Joao victor' diventano uguali."""
    t = senza_accenti(pulisci_nome(nome)).upper()
    t = re.sub(r"[^A-Z ]+", " ", t)
    return " ".join(t.split())


def parti_nome(nome):
    """(COGNOME, Nome, parole in ordine alfabetico), già normalizzati. Il cognome si riconosce
    dalle MAIUSCOLE: vale per 'COGNOME Nome' (WT) e per 'Nome COGNOME' (Athletes)."""
    parole = [p for p in re.sub(r"[^\w' -]+", " ", pulisci_nome(nome)).split() if p]
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    if not cognome or not altri:
        cognome, altri = parole, []
    c = chiave_nome("".join(cognome))
    n = chiave_nome("".join(altri))
    insieme = "".join(sorted(chiave_nome(p) for p in parole))
    return c.replace(" ", ""), n.replace(" ", ""), insieme.replace(" ", "")


def codice_noc(valore_noc):
    """'🇮🇹ITA' -> 'ITA' (ultime tre lettere maiuscole)."""
    m = re.search(r"([A-Z]{3})\s*$", valore_noc or "")
    return m.group(1) if m else ""


def simile(x, y):
    return difflib.SequenceMatcher(None, x, y).ratio() if x and y else 0.0


# ====================================================================== RICONOSCIMENTO ATLETI
class Gruppi:
    """Union-find: unisce i "pezzi" (genere, nome, NOC) che appartengono alla stessa persona."""

    def __init__(self):
        self.padre = {}

    def trova(self, x):
        self.padre.setdefault(x, x)
        while self.padre[x] != x:
            self.padre[x] = self.padre[self.padre[x]]
            x = self.padre[x]
        return x

    def unisci(self, a, b):
        ra, rb = self.trova(a), self.trova(b)
        if ra != rb:
            self.padre[rb] = ra


def riconosci_atleti(incontri):
    """Assegna a ogni lato di ogni incontro l'identificativo della persona.

    Un "pezzo" è (genere, nome normalizzato, NOC). Si uniscono:
      1. i pezzi che hanno lo stesso ID WT (es. 'SOUZA João Victor' e 'SOUZA DINIZ Joao victor');
      2. lo stesso nome con NOC neutrale e NOC del paese (AIN con RUS o BLR);
      3. lo stesso nome con la squadra dei rifugiati (TRT/RTA/EOR) e UN SOLO altro NOC.
    Due persone diverse con lo stesso nome e lo stesso NOC restano unite (non distinguibili senza
    ID WT negli Open): le identità con più ID WT finiscono nel rapporto [DA VERIFICARE].
    Restituisce (id_persona per (genere, nome, NOC), info per persona).
    """
    g = Gruppi()
    ids_di_pezzo = defaultdict(Counter)
    nomi_di_pezzo = defaultdict(Counter)
    pezzi_per_id = defaultdict(set)
    nocs_per_nome = defaultdict(set)
    for m in incontri:
        for lato in ("1", "2"):
            pezzo = (m["gender"], chiave_nome(m["p" + lato]), m["noc" + lato])
            g.trova(pezzo)
            nomi_di_pezzo[pezzo][m["p" + lato]] += 1
            nocs_per_nome[(pezzo[0], pezzo[1])].add(pezzo[2])
            idwt = m["id" + lato]
            if idwt:
                ids_di_pezzo[pezzo][idwt] += 1
                pezzi_per_id[idwt].add(pezzo)
    for pezzi in pezzi_per_id.values():                      # regola 1
        pezzi = sorted(pezzi)
        for p in pezzi[1:]:
            g.unisci(pezzi[0], p)
    for (gen, nome), nocs in nocs_per_nome.items():          # regole 2 e 3
        for neutro, paesi in NEUTRALI.items():
            if neutro in nocs:
                for paese in nocs & paesi:
                    g.unisci((gen, nome, paese), (gen, nome, neutro))
        rif = nocs & RIFUGIATI
        altri = nocs - RIFUGIATI - set(NEUTRALI)
        if rif and len(altri) == 1:
            for r in rif:
                g.unisci((gen, nome, next(iter(altri))), (gen, nome, r))

    persone = defaultdict(lambda: {"pezzi": set(), "ids": Counter(), "nomi": Counter()})
    for pezzo in list(g.padre):
        radice = g.trova(pezzo)
        P = persone[radice]
        P["pezzi"].add(pezzo)
        P["ids"].update(ids_di_pezzo[pezzo])
        P["nomi"].update(nomi_di_pezzo[pezzo])
    chiave_persona, info = {}, {}
    for radice, P in persone.items():
        # identificativo: l'ID WT più usato; senza ID WT "N:genere|nome|NOC"
        pid = P["ids"].most_common(1)[0][0] if P["ids"] else "N:" + "|".join(radice)
        info[pid] = {"id_wt": P["ids"].most_common(1)[0][0] if P["ids"] else "",
                     "tutti_id": sorted(P["ids"]), "nomi": [n for n, _ in P["nomi"].most_common()],
                     "nocs": sorted({p[2] for p in P["pezzi"]}), "gender": radice[0]}
        for pezzo in P["pezzi"]:
            chiave_persona[pezzo] = pid
    return chiave_persona, info


# ====================================================================== CALCOLO ELO
def con_inattivita(rating, ultima, giorno):
    """Calo per inattività (come judo e scherma) tra la data `ultima` e la data `giorno`."""
    if not USA_INATTIVITA or not ultima:
        return rating
    d1, d2 = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi_fermo = (d2.year - d1.year) * 12 + (d2.month - d1.month) - (1 if d2.day < d1.day else 0)
    mesi_calo = mesi_fermo - MESI_SENZA_EFFETTO
    if mesi_calo <= 0:
        return rating
    return ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO_MENSILE) ** mesi_calo


def gara_di(uid):
    """'roma-2026-world-taekwondo-grand-prix|f1ad...' -> 'roma-2026-world-taekwondo-grand-prix'."""
    return uid.split("|")[0]


def tipo_margine(m):
    """'netto' (RSC, PTG, SUP), '2-0' o '2-1' (round vinti)."""
    if m["dec"] in DECISIONI_NETTE:
        return "netto"
    return "2-1" if (m["score"] or "").strip().startswith("2-1") else "2-0"


def filtra(incontri, chiave_persona, escluse=None):
    """Tiene gli incontri utilizzabili; restituisce (validi ordinati, scarti per motivo)."""
    escluse = DECISIONI_ESCLUSE if escluse is None else escluse
    scarti, validi = Counter(), []
    for m in incontri:
        if m["dec"] in escluse:
            scarti[f"decisione {m['dec']} (esclusa)"] += 1
        elif (ESCLUDI_SQUALIFICHE_0_0 and m["dec"] in ("DSQ", "DQB")
              and (m["score"] or "").strip().startswith("0-0")):
            scarti[f"{m['dec']} con 0-0 (squalifica prima dell'incontro)"] += 1
        elif m["livello"] not in COEFF_LIVELLO:
            scarti[f"Livello sconosciuto: '{m['livello']}'"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["data"] or ""):
            scarti["data mancante"] += 1
        elif m["cat"] not in CATEGORIE:
            scarti[f"categoria non senior: '{m['cat']}'"] += 1
        else:
            a = chiave_persona[(m["gender"], chiave_nome(m["p1"]), m["noc1"])]
            b = chiave_persona[(m["gender"], chiave_nome(m["p2"]), m["noc2"])]
            if a == b:
                scarti["stesso atleta nei due lati"] += 1
                continue
            if m["turno"] not in ORDINE_TURNI:
                scarti[f"turno non previsto (messo prima dei quarti): '{m['turno']}'"] += 1
            validi.append(dict(m, a=a, b=b, gara=gara_di(m["uid"]), margine=tipo_margine(m)))
    validi.sort(key=lambda m: (m["data"], m["gara"], ORDINE_TURNI.get(m["turno"], 3.5), m["uid"]))
    return validi, scarti


def calcola_elo(validi, oggi, k_base=K_BASE, usa_margine=None, verifica_da=None, coeff=None):
    """Calcola l'ELO di tutti gli atleti (uno per atleta, su tutte le categorie).

    Restituisce (dizionario persona -> scheda, statistiche delle previsioni). Le previsioni si
    misurano dagli incontri a partire da `verifica_da`, solo quando entrambi gli atleti avevano già
    almeno SOGLIA_MOSTRA incontri: un modello che "indovina" di più è un modello migliore.
    """
    usa_margine = USA_MARGINE if usa_margine is None else usa_margine
    coeff = coeff or COEFF_LIVELLO
    media_marg = 1.0
    if usa_margine and validi:
        media_marg = sum(MARGINE[m["margine"]] for m in validi) / len(validi)
    A = {}
    prev = {"n": 0, "giuste": 0, "brier": 0.0, "logloss": 0.0}

    def scheda(pid, nome, noc, gender):
        a = A.get(pid)
        if a is None:
            a = A[pid] = {"id": pid, "nome": nome, "noc": noc, "gender": gender, "rating": float(ELO_PARTENZA),
                          "n": 0, "v": 0, "ultima": None, "gare": [], "storico": [], "max": float(ELO_PARTENZA),
                          "categorie": Counter()}
        a["nome"], a["noc"] = nome or a["nome"], noc or a["noc"]     # tengo i dati più recenti
        return a

    for m in validi:
        w = scheda(m["a"], m["p1"], m["noc1"], m["gender"])       # vincitore
        l = scheda(m["b"], m["p2"], m["noc2"], m["gender"])       # sconfitto
        for x in (w, l):
            x["rating"] = con_inattivita(x["rating"], x["ultima"], m["data"])
        rw, rl = w["rating"], l["rating"]                         # rating PRIMA dell'incontro
        atteso_w = 1 / (1 + 10 ** ((rl - rw) / 400))             # probabilità che vinca chi ha vinto
        if verifica_da and m["data"] >= verifica_da and w["n"] >= SOGLIA_MOSTRA and l["n"] >= SOGLIA_MOSTRA:
            prev["n"] += 1
            prev["giuste"] += 1 if atteso_w > 0.5 else (0.5 if atteso_w == 0.5 else 0)
            prev["brier"] += (1 - atteso_w) ** 2
            prev["logloss"] += -math.log(max(atteso_w, 1e-9))
        marg = MARGINE[m["margine"]] / media_marg if usa_margine else 1.0
        for x, r_io, r_avv, s in ((w, rw, rl, 1), (l, rl, rw, 0)):
            atteso = 1 / (1 + 10 ** ((r_avv - r_io) / 400))
            k = k_base * coeff[m["livello"]] * marg * (MOLT_NUOVO if x["n"] < SOGLIA_NUOVO else 1)
            x["rating"] = r_io + k * (s - atteso)
            x["n"] += 1
            x["v"] += s
            x["ultima"] = m["data"]
            x["max"] = max(x["max"], x["rating"])
            x["categorie"][m["cat"]] += 1
            if m["gara"] not in x["gare"]:
                x["gare"].append(m["gara"])
            # storico: un punto per gara (il valore dopo l'ultimo incontro di quella gara)
            if x["storico"] and x["storico"][-1][2] == m["gara"]:
                x["storico"][-1] = [m["data"], round(x["rating"]), m["gara"]]
            else:
                x["storico"].append([m["data"], round(x["rating"]), m["gara"]])

    for a in A.values():
        a["elo"] = con_inattivita(a["rating"], a["ultima"], oggi.isoformat())
        a["n_gare"] = len(a["gare"])
        a["livello"] = livello_elo(a["n"], a["n_gare"])
        # categoria principale = quella con più incontri; a parità, la più recente in ordine alfabetico
        a["categoria"] = a["categorie"].most_common(1)[0][0]
        # categoria olimpica = quella che raccoglie più incontri dopo aver "riunito" i pesi vicini
        olimp = Counter()
        for c, n in a["categorie"].items():
            olimp[CATEGORIA_OLIMPICA[c]] += n
        a["olimpica"] = olimp.most_common(1)[0][0]
    return A, prev


def livello_elo(n, gare, mostra=None, stabile=None, min_gare=None):
    """'nascosto' / 'provvisorio' / 'stabile' secondo le soglie."""
    mostra = SOGLIA_MOSTRA if mostra is None else mostra
    stabile = SOGLIA_STABILE if stabile is None else stabile
    min_gare = MIN_GARE if min_gare is None else min_gare
    if n < mostra or gare < min_gare:
        return "nascosto"
    return "provvisorio" if n < stabile else "stabile"


def testo_previsioni(prev):
    if not prev["n"]:
        return "nessun incontro da valutare"
    return (f"{prev['n']} incontri · favorito vincente {100 * prev['giuste'] / prev['n']:.1f}% · "
            f"Brier {prev['brier'] / prev['n']:.4f} · log-loss {prev['logloss'] / prev['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def genere_athletes(disc):
    """Discipline di una riga di Athletes -> insieme dei generi ('Men'/'Women') del taekwondo."""
    out = set()
    for d in disc:
        m = RE_DISCIPLINA.match((d or "").strip())
        if m:
            out.add("Men" if m.group(1).lower() == "men" else "Women")
    return out


def abbina(A, info, athletes):
    """Divide gli atleti in abbinati / da creare / incerti.
    Restituisce  persona -> {"esito", "page", "motivo", "candidati"}."""
    per_id = defaultdict(list)
    for r in athletes:
        if r["id_wt"]:
            per_id[r["id_wt"]].append(r)
    liberi = []
    for r in athletes:
        if r["id_wt"]:
            continue
        r["_gen"] = genere_athletes(r["disc"])
        r["_c"], r["_n"], r["_ins"] = parti_nome(r["nome"])
        r["_codice"] = codice_noc(r["noc"])
        liberi.append(r)

    esiti, certi_per_riga = {}, defaultdict(list)
    for pid, a in A.items():
        I = info[pid]
        righe_id = [r for i in I["tutti_id"] for r in per_id.get(i, [])]
        if righe_id:
            pagine = {r["page"] for r in righe_id}
            esiti[pid] = ({"esito": "abbinato", "page": righe_id[0]["page"], "motivo": "ID WT", "candidati": righe_id}
                          if len(pagine) == 1 else
                          {"esito": "incerto", "page": None, "candidati": righe_id,
                           "motivo": f"ID WT presente in {len(pagine)} righe di Athletes"})
            continue
        nocs = set(I["nocs"])
        for neutro, paesi in NEUTRALI.items():          # un AIN può stare in Athletes come 🇷🇺RUS
            if neutro in nocs:
                nocs |= paesi
        esatti, simili = [], []
        for nome in I["nomi"][:3]:
            c, n, ins = parti_nome(nome)
            for r in liberi:
                if r in esatti or r in simili:
                    continue
                if (c == r["_c"] and n == r["_n"]) or (ins and ins == r["_ins"]):
                    esatti.append(r)
                elif c == r["_c"] and (not n or not r["_n"] or n.startswith(r["_n"]) or r["_n"].startswith(n)
                                        or simile(n, r["_n"]) >= 0.75):
                    simili.append(r)
                elif simile(c + n, r["_c"] + r["_n"]) >= 0.9:
                    simili.append(r)
        buoni = [r for r in esatti if (r["_codice"] in nocs or not r["_codice"])
                 and (not r["_gen"] or a["gender"] in r["_gen"])]
        if len(buoni) == 1 and len(esatti) == 1:
            come = "nome + NOC" if buoni[0]["_codice"] else "nome (NOC vuoto in Athletes)"
            esiti[pid] = {"esito": "abbinato", "page": buoni[0]["page"], "motivo": come, "candidati": buoni}
            certi_per_riga[buoni[0]["page"]].append(pid)
        elif esatti or simili:
            motivi = []
            for r in esatti:
                diff = []
                if r["_codice"] and r["_codice"] not in nocs:
                    diff.append(f"NOC {r['_codice']}")
                if r["_gen"] and a["gender"] not in r["_gen"]:
                    diff.append("genere diverso")
                motivi.append("stesso nome" + (", ma " + " e ".join(diff) if diff else ""))
            if len(esatti) > 1:
                motivi.insert(0, f"{len(esatti)} righe con lo stesso nome")
            if simili:
                motivi.append("nome simile: " + ", ".join(r["nome"] for r in simili[:3]))
            esiti[pid] = {"esito": "incerto", "page": None, "motivo": "; ".join(motivi),
                          "candidati": esatti + simili}
        else:
            esiti[pid] = {"esito": "da creare", "page": None, "motivo": "nessuna riga somigliante",
                          "candidati": []}
    for page, pids in certi_per_riga.items():          # due atleti sulla stessa riga: nessuno è certo
        if len(pids) > 1:
            for pid in pids:
                esiti[pid].update(esito="incerto", page=None,
                                  motivo=f"{len(pids)} atleti WT con lo stesso nome sulla stessa riga")
    prese = {e["page"] for e in esiti.values() if e["esito"] == "abbinato"}
    for e in esiti.values():                            # una riga già presa non è più candidata
        if e["esito"] != "incerto" or e["motivo"].startswith("ID WT"):
            continue
        rimasti = [r for r in e["candidati"] if r["page"] not in prese]
        if not rimasti:
            e.update(esito="da creare", motivo="l'unica riga somigliante è già abbinata a un altro atleta",
                     candidati=[])
        else:
            e["candidati"] = rimasti
    return esiti


# ====================================================================== USCITE
def tag(a):
    return {"stabile": "", "provvisorio": " (provvisorio)", "nascosto": " [non mostrato]"}[a["livello"]]


def stampa_classifiche(A, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO DI PROVA (primi {quanti} per categoria olimpica; pesi vicini riuniti)")
    log("=" * 78)
    for cat in [c for c in CATEGORIE if c in OLIMPICHE]:
        lista = sorted((a for a in A.values() if a["olimpica"] == cat and a["livello"] != "nascosto"),
                       key=lambda a: -a["elo"])
        log(f"\n{cat}  ({len(lista)} con ELO mostrato)")
        for i, a in enumerate(lista, 1):
            if i <= quanti or a["noc"] == "ITA":
                segno = "  ← Italia" if a["noc"] == "ITA" and i > quanti else ""
                log(f"  {i:>3}. {a['nome'][:30]:<30} {a['noc']:<4} {a['elo']:7.0f}  {a['categoria'][-6:]:>6} "
                    f"{a['n']:>3} inc. {a['n_gare']:>2} gare{tag(a)}{segno}")


def stampa_soglie(A):
    log("\n" + "=" * 78)
    log("SCELTA DELLE SOGLIE: atleti con ELO mostrato (provvisorio + stabile) / stabili")
    log("=" * 78)
    for mostra, stabile, min_gare in [(8, 15, 2), (10, 20, 3), (12, 25, 3), (15, 30, 4)]:
        lv = [livello_elo(a["n"], a["n_gare"], mostra, stabile, min_gare) for a in A.values()]
        ol = [livello_elo(a["n"], a["n_gare"], mostra, stabile, min_gare) for a in A.values()
              if a["olimpica"] in OLIMPICHE]
        segno = "  ← attuali" if (mostra, stabile, min_gare) == (SOGLIA_MOSTRA, SOGLIA_STABILE, MIN_GARE) else ""
        log(f"  {mostra:>2} / {stabile:>2} / {min_gare}   tutti: {len(lv) - lv.count('nascosto'):>5} mostrati, "
            f"{lv.count('stabile'):>5} stabili · categorie olimpiche: {len(ol) - ol.count('nascosto'):>5} / "
            f"{ol.count('stabile'):>5}{segno}")


def scrivi_csv(percorso, intestazione, righe):
    """CSV con il punto e virgola: si apre bene con Excel in italiano."""
    with open(percorso, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def link(page_id):
    return f"https://app.notion.com/p/{(page_id or '').replace('-', '')}" if page_id else ""


def nome_athletes(nome_wt):
    """'DELL'AQUILA Vito' (WT) -> 'Vito DELL'AQUILA' (formato di Athletes)."""
    parole = nome_wt.split()
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    return " ".join(altri + cognome) if cognome and altri else nome_wt


def salva_elenchi(A, info, esiti, per_page):
    def base(pid):
        a = A[pid]
        return [info[pid]["id_wt"], a["nome"], "/".join(info[pid]["nocs"]), a["categoria"], round(a["elo"]),
                a["n"], a["n_gare"], a["livello"]]
    intest = ["ID WT", "Nome WT", "NOC WT", "Categoria principale", "ELO", "Incontri", "Gare", "Livello"]  # noqa
    ordina = lambda pid: (-A[pid]["n"], A[pid]["nome"])
    ab = sorted((p for p, e in esiti.items() if e["esito"] == "abbinato"), key=ordina)
    dc = sorted((p for p, e in esiti.items() if e["esito"] == "da creare"), key=ordina)
    inc = sorted((p for p, e in esiti.items() if e["esito"] == "incerto"), key=ordina)
    scrivi_csv(CSV_ABBINATI, intest + ["Riga Athletes", "NOC Athletes", "Come", "Link"],
               [base(p) + [per_page[esiti[p]["page"]]["nome"], per_page[esiti[p]["page"]]["noc"],
                           esiti[p]["motivo"], link(esiti[p]["page"])] for p in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes"],
               [base(p) + [nome_athletes(A[p]["nome"])] for p in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | disciplina | link)"],
               [base(p) + [esiti[p]["motivo"],
                           " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {'/'.join(r['disc']) or '-'} | "
                                       f"{link(r['page'])}" for r in esiti[p]["candidati"][:4])] for p in inc])
    return ab, dc, inc


def eta(dob, oggi):
    """Età in anni compiuti dalla data di nascita 'AAAA-MM-GG' (None se manca)."""
    try:
        d = dt.date.fromisoformat(dob[:10])
    except (TypeError, ValueError):
        return None
    return oggi.year - d.year - ((oggi.month, oggi.day) < (d.month, d.day))


def salva_performance(A, info, esiti, incontri, chiave_persona, per_page, bandiere, oggi):
    """taekwondo-performance.json: tutto ciò che serve a taekwondo-performance.html.

    Per stare leggero il file usa elenchi di numeri invece di nomi ripetuti:
      gare[i]     = [slug, nome del torneo, livello, data (ultimo giorno)]
      turni, categorie, decisioni = elenchi di testi; negli incontri c'è la posizione nell'elenco
      atleti[k]   = oggetto con chiavi corte (spiegate qui sotto)
      incontri[j] = [gara, turno, categoria, vincitore, sconfitto, Score, decisione]
    Gli incontri sono TUTTI quelli delle 18 categorie senior, anche i WDR e le squalifiche con 0-0
    (servono per i piazzamenti: una finale vinta per ritiro vale comunque l'oro); la pagina sa
    che quelli non contano nell'ELO.
    """
    tenuti = [m for m in incontri if m["cat"] in CATEGORIE and m["livello"] in COEFF_LIVELLO
              and re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["data"] or "")]
    turni = list(ORDINE_TURNI)
    for m in tenuti:                                   # un turno nuovo va in fondo all'elenco
        if m["turno"] not in turni:
            turni.append(m["turno"])
    tenuti.sort(key=lambda m: (m["data"], gara_di(m["uid"]), turni.index(m["turno"]), m["uid"]))
    # gare in ordine di data
    gare = {}
    for m in tenuti:
        g = gare.setdefault(gara_di(m["uid"]), [gara_di(m["uid"]), m["torneo"], m["livello"], m["data"]])
        g[3] = max(g[3], m["data"])
    elenco_gare = sorted(gare.values(), key=lambda g: (g[3], g[0]))
    ig = {g[0]: i for i, g in enumerate(elenco_gare)}
    decisioni = sorted({m["dec"] for m in tenuti})
    # persone presenti negli incontri, numerate
    ordine_pid, ip = [], {}
    def indice(pid):
        if pid not in ip:
            ip[pid] = len(ordine_pid)
            ordine_pid.append(pid)
        return ip[pid]
    righe = []
    for m in tenuti:
        a = chiave_persona[(m["gender"], chiave_nome(m["p1"]), m["noc1"])]
        b = chiave_persona[(m["gender"], chiave_nome(m["p2"]), m["noc2"])]
        righe.append([ig[gara_di(m["uid"])], turni.index(m["turno"]), CATEGORIE.index(m["cat"]),
                      indice(a), indice(b), (m["score"] or "").strip(), decisioni.index(m["dec"])])
    # categorie di chi non ha l'ELO (solo incontri non disputati): contate dagli incontri
    cat_di = defaultdict(Counter)
    for r in righe:
        cat_di[r[3]][r[2]] += 1
        cat_di[r[4]][r[2]] += 1
    lettera = {"stabile": "s", "provvisorio": "p", "nascosto": "h"}
    atleti = []
    for k, pid in enumerate(ordine_pid):
        I = info[pid]
        x = {"n": I["nomi"][0], "c": I["nocs"][-1], "g": "U" if I["gender"] == "Men" else "D", "id": I["id_wt"]}
        a = A.get(pid)
        if a:
            x.update(n=a["nome"], c=a["noc"], k=CATEGORIE.index(a["categoria"]), o=CATEGORIE.index(a["olimpica"]),
                     v=round(a["elo"]), l=lettera[a["livello"]], x=round(a["max"]), i=a["n"], w=a["v"],
                     ng=a["n_gare"], u=a["ultima"])
            if a["livello"] != "nascosto":            # storico solo per chi ha l'ELO mostrato: [gara, ELO dopo la gara]
                x["st"] = [[ig[s[2]], s[1]] for s in a["storico"] if s[2] in ig]
        else:                                         # nessun incontro valido per l'ELO
            c = cat_di[k].most_common(1)[0][0]
            olimp = Counter()
            for ci, n in cat_di[k].items():
                olimp[CATEGORIE.index(CATEGORIA_OLIMPICA[CATEGORIE[ci]])] += n
            x.update(k=c, o=olimp.most_common(1)[0][0], v=None, l="-", i=0, w=0)
        e = esiti.get(pid)
        if e and e["esito"] == "abbinato":            # dati del db Athletes (solo per gli abbinati)
            riga = per_page[e["page"]]
            if isinstance(riga.get("won"), (int, float)):
                x["won"] = round(riga["won"], 2)
            if riga.get("q"):
                x["q"] = 1
            anni = eta(riga.get("dob"), oggi)
            if anni:
                x["e"] = anni
        atleti.append(x)
    usati = {x["c"] for x in atleti}
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "nuovo_atleta": [SOGLIA_NUOVO, MOLT_NUOVO],
                       "coefficienti": COEFF_LIVELLO, "esclusi": sorted(DECISIONI_ESCLUSE),
                       "esclusi_squalifiche_0_0": ESCLUDI_SQUALIFICHE_0_0, "inattivita": USA_INATTIVITA,
                       "soglia_provvisorio": SOGLIA_MOSTRA, "soglia_stabile": SOGLIA_STABILE, "min_gare": MIN_GARE},
            "categorie": CATEGORIE, "olimpiche": [c for c in CATEGORIE if c in OLIMPICHE],
            "turni": turni, "decisioni": decisioni, "gare": elenco_gare,
            "bandiere": {c: f for c, f in bandiere.items() if c in usati},
            "atleti": atleti, "incontri": righe}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(atleti), len(righe), len(elenco_gare)


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {incontri, athletes} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Taekwondo 0.3 · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'} "
        f"· data del calcolo {oggi.isoformat()}")

    # 1. lettura
    nuove_mancanti = []
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        incontri, athletes, bandiere = raw["incontri"], raw.get("athletes", []), raw.get("bandiere", {})
    else:
        incontri = leggi_incontri()
        athletes, nuove_mancanti, bandiere = leggi_athletes()
    log(f"Incontri letti dal db Agente Taekwondo: {len(incontri)}")
    log(f"Righe di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}, con ID WT già compilato: "
        f"{sum(1 for r in athletes if r['id_wt'])}")
    if nuove_mancanti:
        avviso = (f"In Athletes mancano le proprietà {', '.join(nuove_mancanti)}: vanno create "
                  "(ID WT = Testo, ELO TKD = Numero) prima del lancio vero.")
        if not solo_prova:
            sys.exit("ERRORE: " + avviso)
        log("AVVISO: " + avviso)

    # 2. riconoscimento degli atleti
    chiave_persona, info = riconosci_atleti(incontri)
    con_id = sum(1 for i in info.values() if i["id_wt"])
    log("\n" + "=" * 78)
    log("RICONOSCIMENTO DEGLI ATLETI")
    log("=" * 78)
    log(f"Atleti riconosciuti: {len(info)} · con ID WT: {con_id} · solo nome + NOC: {len(info) - con_id}")
    piu_id = [i for i in info.values() if len(i["tutti_id"]) > 1]
    piu_noc = [i for i in info.values() if len(i["nocs"]) > 1]
    piu_nomi = [i for i in info.values() if len({chiave_nome(n) for n in i["nomi"]}) > 1]
    log(f"Atleti con più NOC uniti (AIN/RUS/BLR, rifugiati, o ID WT): {len(piu_noc)}")
    log(f"Atleti con più grafie del nome unite grazie all'ID WT: {len(piu_nomi)} · es. "
        + "; ".join(" = ".join(i["nomi"][:2]) for i in piu_nomi[:5]))
    log(f"[DA VERIFICARE] Atleti con più ID WT (stesso nome e NOC, probabili profili doppi su WT): {len(piu_id)} · "
        + "; ".join(f"{i['nomi'][0]} {'/'.join(i['nocs'])}" for i in piu_id[:12]))
    nomi_multi = defaultdict(set)                      # stesso nome con NOC diversi, NON uniti
    for i in info.values():
        nomi_multi[(i["gender"], chiave_nome(i["nomi"][0]))].add("/".join(i["nocs"]))
    separati = [(k, v) for k, v in nomi_multi.items() if len(v) > 1]
    log(f"Stesso nome con NOC diversi, tenuti SEPARATI (cambi di nazionalità o omonimi): {len(separati)} · es. "
        + "; ".join(f"{k[1]} [{', '.join(sorted(v))}]" for k, v in separati[:10]))
    scrivi_csv(CSV_IDENTITA, ["Identificativo", "ID WT", "Altri ID WT", "Nomi", "NOC", "Genere"],
               [[pid, i["id_wt"], " / ".join(i["tutti_id"][1:]), " / ".join(i["nomi"][:4]), "/".join(i["nocs"]),
                 i["gender"]] for pid, i in info.items() if len(i["tutti_id"]) > 1 or len(i["nocs"]) > 1])

    # 3. calcolo
    validi, scarti = filtra(incontri, chiave_persona)
    log("\n" + "=" * 78)
    log("CALCOLO")
    log("=" * 78)
    log(f"Incontri usati nell'ELO: {len(validi)}")
    for motivo, n in scarti.most_common():
        log(f"  esclusi {n}: {motivo}")
    log("Decisioni negli incontri usati: " + ", ".join(f"{k} {v}" for k, v in Counter(m["dec"] for m in validi).most_common()))
    log(f"Incontri usati con punteggio 0-0 (probabilmente non disputati): "
        f"{sum(1 for m in validi if (m['score'] or '').startswith('0-0'))} · per decisione: "
        + ", ".join(f"{k} {v}" for k, v in Counter(m["dec"] for m in validi if (m["score"] or "").startswith("0-0")).most_common()))
    A, prev = calcola_elo(validi, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(a["livello"] for a in A.values())
    log(f"Atleti con ELO: {len(A)} · stabili {livelli['stabile']} · provvisori {livelli['provvisorio']} · "
        f"non mostrati {livelli['nascosto']}")

    # 4. bontà delle previsioni e varianti
    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (incontri dal {DATA_VERIFICA}, entrambi con almeno {SOGLIA_MOSTRA} incontri prima)")
    log("=" * 78)
    log(f"  Regole di Gualtiero (K {K_BASE}):          {testo_previsioni(prev)}")
    varianti = [("K 32", dict(k_base=32)), ("K 48", dict(k_base=48)),
                ("con margine di vittoria", dict(usa_margine=True)),
                ("livelli tutti 1 (senza coefficienti)", dict(coeff={k: 1.0 for k in COEFF_LIVELLO}))]
    for nome, opz in varianti:
        _, p = calcola_elo(validi, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  Variante {nome:<34} {testo_previsioni(p)}")
    validi_dsq, _ = filtra(incontri, chiave_persona, escluse=DECISIONI_ESCLUSE | {"DSQ", "DQB"})
    _, p = calcola_elo(validi_dsq, oggi, verifica_da=DATA_VERIFICA)
    log(f"  Variante {'esclusi anche DSQ e DQB':<34} {testo_previsioni(p)}")
    global USA_INATTIVITA
    USA_INATTIVITA, salva = False, USA_INATTIVITA
    _, p = calcola_elo(validi, oggi, verifica_da=DATA_VERIFICA)
    USA_INATTIVITA = salva
    log(f"  Variante {'senza calo per inattività':<34} {testo_previsioni(p)}")
    log("  (favorito vincente: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " un modello a caso darebbe 50%, Brier 0,25, log-loss 0,693)")

    # 5. abbinamento con Athletes
    esiti = abbina(A, info, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(A, info, esiti, per_page)
    mostrato = lambda pid: A[pid]["livello"] != "nascosto"
    log("\n" + "=" * 78)
    log("ABBINAMENTO CON IL DB ATHLETES")
    log("=" * 78)
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[p]['motivo'] for p in ab))}); con ELO mostrato: "
        f"{sum(1 for p in ab if mostrato(p))}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for p in dc if mostrato(p))}")
    log(f"Incerti: {len(inc)}; con ELO mostrato: {sum(1 for p in inc if mostrato(p))}")
    usate = {esiti[p]["page"] for p in ab}
    log(f"Righe di Athletes: {len(athletes)}, abbinate: {len(usate)}, senza incontri WT riconosciuti: "
        f"{len(athletes) - len(usate)}")
    log("\nIncerti con ELO mostrato (i più importanti da controllare):")
    for p in [p for p in inc if mostrato(p)][:60]:
        a = A[p]
        log(f"  · {a['nome']} ({'/'.join(info[p]['nocs'])}, {a['categoria']}, {a['n']} inc., ELO {a['elo']:.0f})"
            f" → {esiti[p]['motivo']}")
    log("\nDa creare con ELO mostrato e NOC ITA: " + (", ".join(
        A[p]["nome"] for p in dc if mostrato(p) and "ITA" in info[p]["nocs"]) or "nessuno"))
    righe_no = [r for r in athletes if r["page"] not in usate]
    log(f"\nRighe di Athletes NON abbinate (prime 40 su {len(righe_no)}): "
        + "; ".join(f"{r['nome']} ({codice_noc(r['noc']) or '-'})" for r in righe_no[:40]))

    stampa_soglie(A)
    stampa_classifiche(A)
    n_at, n_inc, n_gare = salva_performance(A, info, esiti, incontri, chiave_persona,
                                            {r["page"]: r for r in athletes}, bandiere, oggi)
    log(f"\n{FILE_JSON.name}: {n_at} atleti, {n_inc} incontri, {n_gare} gare, "
        f"{FILE_JSON.stat().st_size / 1e6:.1f} MB")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 6. scrittura su Notion (solo Athletes; solo ELO TKD e ID WT vuoti; solo abbinati)
    log("\n" + "=" * 78)
    log("SCRITTURA IN ATHLETES")
    log("=" * 78)
    aggiornate = invariate = errori = 0
    for p in ab:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia.")
            return 1
        riga = per_page[esiti[p]["page"]]
        elo = round(A[p]["elo"])
        nuovi = {}
        if riga["elo"] is None or round(riga["elo"]) != elo:
            nuovi["ELO TKD"] = elo
        if not riga["id_wt"] and info[p]["id_wt"]:
            nuovi["ID WT"] = info[p]["id_wt"]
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
    except Exception:                    # qualsiasi errore: lo scrivo nel rapporto
        import traceback
        log(traceback.format_exc())
    finally:
        FILE_RAPPORTO.write_text("\n".join(_righe_log) + "\n", encoding="utf-8")
    sys.exit(codice)
