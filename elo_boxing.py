#!/usr/bin/env python3
"""ELO Boxing (scheda 66) – repo map-q-la28

Versione 0.5 (12/12/2026): livelli nuovi decisi da Gualtiero: «Campionati continentali U23» × 0,6
(Europei U23 2026) e «Tornei internazionali» × 0,5 (Papp Cup 2026, Golden Gong Skopje 2026).
Versione 0.4 (07/12/2026): codici nazione IBP-XXX (IBA President Cup 2026) trattati come IBA-XXX
e IBN-XXX: IBP-RUS = RUS; IBP-NEUTRAL come i codici IBA senza paese.
Versione 0.3 (02/12/2026): legge da Athletes anche "🥊WB" (formula, solo lettura) e lo mette nel
json della pagina (chiave "wb"), per il grafico «ELO e WB a confronto» di boxing-performance.html.
Versione 0.2 (02/12/2026): riconoscimento dei pugili migliorato dopo la prima prova su GitHub
(nomi contenuti risolti in ordine, ENG/SCO/WAL = GBR, lettere con spazi diversi, iniziali).
Versione 0.1 (02/12/2026): regole decise da Gualtiero il 02/12/2026.

Che cosa fa
-----------
1. Legge da Notion gli incontri del db "🥊 Agente Boxing" (scritti dall'agente boxing, scheda 65).
2. Riconosce i pugili. I PDF dei tornei non hanno codici federali, quindi lo stesso pugile si
   riconosce da genere + nome + nazione (vedi `riconosci_atleti`): «HUANG Hsiao Wen» = «HUANG
   Hsiao-wen», «OH Yeonji» = «Yeonji OH», «IBN-IND» = «IND», AIN = RUS o BLR, ENG/SCO/WAL = GBR.
3. Calcola un rating ELO per ogni pugile (uno solo per pugile, su tutte le categorie di peso),
   incontro dopo incontro, con le regole decise da Gualtiero il 02/12/2026:
     - probabilità attesa E = 1 / (1 + 10^((Rb - Ra)/400)), partenza 1500;
     - K = 40 × coefficiente del livello × 0,8 se il torneo è IBA × 1,5 nei primi 8 incontri;
     - coefficienti: Olimpiadi 1,4 · Mondiali 1,3 · Finale di Coppa del Mondo 1,2 ·
       Campionati continentali 1,05 · Coppa del Mondo 1 · Giochi continentali 1 · Altri tornei 0,9 ·
       Campionati continentali U23 0,6 · Tornei internazionali 0,5 (dalla 0.5);
     - esclusi i walkover (WO), i no contest (NC) e gli incontri senza tipo di risultato;
     - nessun margine di vittoria.
4. Misura quanto bene l'ELO prevede i risultati e confronta alcune varianti.
5. Abbina ogni pugile a una riga del db Athletes (Sport = Boxing):
     ABBINATI (nome + NOC + genere) · DA CREARE (lo script NON crea righe) · INCERTI (decide Gualtiero).
6. In "Solo prova" (DRY_RUN=true) NON scrive nulla su Notion: stampa elenchi, classifiche e
   statistiche, salva i CSV e boxing-performance.json negli Artifacts.
7. Nel lancio vero scrive in Athletes SOLO "ELO Box" (e solo per gli abbinati) e salva
   boxing-performance.json per la pagina (il workflow lo mette nel repository).
8. Per la pagina legge da Athletes anche "🥊WB" e "WON 🔺" (formule), "🎟️Pass LA28" e "DOB" (solo lettura).

REGOLA FONDAMENTALE (README regola 10): nessuna operazione su Athletes elimina dati.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO Box".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_boxing.py        Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_boxing.py       lancio vero
  python elo_boxing.py --da-raw dati.json                    collaudo con dati salvati (non tocca Notion)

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
VERSIONE = "0.5"

# ====================================================================== IMPOSTAZIONI
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script del repo map-q-la28
DS_BOX = "42af48c9-aad9-8108-8b2d-000b69a15b00"        # data source del db "🥊 Agente Boxing"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"   # data source del db Athletes
NOMI_DB = {DS_BOX: "🥊 Agente Boxing", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Boxing (scheda 65 §6). 1 = vincitore, 2 = sconfitto.
COL_B = {"uid": "ID univoco", "p1": "Player 1", "p2": "Player 2", "noc1": "NOC 1", "noc2": "NOC 2",
         "gender": "Gender", "cat": "Categoria", "score": "Score", "dec": "Decisione", "round": "Round",
         "turno": "Turno", "data": "Data", "livello": "Livello", "torneo": "Torneo"}
# Proprietà di Athletes (nomi ESATTI). "ELO Box" creata da Claude il 02/12/2026 (scheda 66).
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "elo": "ELO Box",
         # solo lettura, per la pagina: punti World Boxing, indice WON, qualificazione certa, data di nascita
         "wb": "🥊WB", "won": "WON 🔺", "pass": "🎟️Pass LA28", "dob": "DOB"}
COLONNE_NUOVE_A = {"ELO Box"}                # se manca: in prova solo un avviso, nel lancio vero stop
SPORT_ATHLETES = "Boxing"                    # valore di Sport in Athletes (verificato il 02/12/2026: 793 righe)
SCRIVIBILI_SEMPRE = {"ELO Box"}              # valore calcolato, appartiene allo script

# --- regole di calcolo (decise da Gualtiero il 02/12/2026) ---
ELO_PARTENZA = 1500
K_BASE = 40
COEFF_LIVELLO = {                            # chiave = valore della colonna "Livello"
    "Olimpiadi": 1.4, "Mondiali": 1.3, "Finale di Coppa del Mondo": 1.2,
    "Campionati continentali": 1.05, "Coppa del Mondo": 1.0, "Giochi continentali": 1.0,
    "Altri tornei": 0.9,
    # 0.5 (12/12/2026, Gualtiero): tornei giovanili e tornei minori
    "Campionati continentali U23": 0.6, "Tornei internazionali": 0.5,
}
# World Boxing pesa di più (decisione D8/E2): i tornei IBA hanno il K moltiplicato per 0,8.
# Un torneo è IBA se il suo nome contiene "IBA" (es. «Mondiali IBA maschili Dubai 2025»).
FATTORE_IBA = 0.8
SOGLIA_NUOVO = 8                             # nei primi 8 incontri del pugile il K si moltiplica per...
MOLT_NUOVO = 1.5                             # ... 1,5, così il rating si assesta prima
# walkover, no contest e incontri senza tipo di risultato: non combattuti o senza esito (E3)
DECISIONI_ESCLUSE = {"WO", "NC", ""}
USA_MARGINE = False                          # margine di vittoria: non usato (solo variante di confronto)
MARGINE = {"netto": 1.10, "5-0": 1.05, "4-1": 1.0, "stretto": 0.95}   # poi diviso per la media
DECISIONI_NETTE = {"KO", "KO-B", "RSC", "RSC-H", "RSC-I", "ABD", "DSQ", "DQB"}
USA_INATTIVITA = True                        # come judo, scherma, taekwondo: 6 mesi senza effetto, poi -2%/mese
MESI_SENZA_EFFETTO = 6
CALO_MENSILE = 0.02
# Soglie per mostrare l'ELO (E4): provvisorio da 4 incontri in 2 tornei, stabile da 8 in 3
SOGLIA_MOSTRA, MIN_GARE_MOSTRA = 4, 2
SOGLIA_STABILE, MIN_GARE_STABILE = 8, 3
# Da questa data si misura la bontà delle previsioni (i mesi prima servono ad "assestare" i rating)
DATA_VERIFICA = "2026-07-01"

# Ordine dei turni nello stesso giorno
ORDINE_TURNI = {"Preliminari": 0, "Tabellone da 128": 1, "Tabellone da 64": 2, "Tabellone da 32": 3,
                "Tabellone da 16": 4, "Quarti di finale": 5, "Semifinale": 6, "Finale": 7}

# Categorie di LA28 (World Boxing, aprile 2025): uomini 55, 60, 65, 70, 80, 90, +90; donne 51, 54,
# 57, 60, 65, 70, 75. Ogni categoria dei tornei va in quella olimpica più vicina (E5, 75 kg -> 80 kg).
OLIMPICHE = ["Men's 55kg", "Men's 60kg", "Men's 65kg", "Men's 70kg", "Men's 80kg", "Men's 90kg",
             "Men's +90kg", "Women's 51kg", "Women's 54kg", "Women's 57kg", "Women's 60kg",
             "Women's 65kg", "Women's 70kg", "Women's 75kg"]
LIMITI_OLIMPICI = {   # (peso massimo della categoria del torneo, categoria olimpica)
    "Men": [(55, "Men's 55kg"), (60, "Men's 60kg"), (65, "Men's 65kg"), (71, "Men's 70kg"),
            (80, "Men's 80kg"), (92, "Men's 90kg")],
    "Women": [(52, "Women's 51kg"), (54, "Women's 54kg"), (57, "Women's 57kg"), (60, "Women's 60kg"),
              (66, "Women's 65kg"), (70, "Women's 70kg")],
}
PIU_PESANTE = {"Men": "Men's +90kg", "Women": "Women's 75kg"}


def categoria_olimpica(cat):
    """«Men's 63.5kg» -> «Men's 65kg» · «Men's 75kg» -> «Men's 80kg» · «Women's +81kg» -> «Women's 75kg»."""
    m = re.match(r"^(Men|Women)'s (\+?)(\d+(?:\.\d+)?)kg$", cat or "")
    if not m:
        return cat
    gen, piu, peso = m.group(1), m.group(2), float(m.group(3))
    if piu:
        return PIU_PESANTE[gen]
    for limite, olimpica in LIMITI_OLIMPICI[gen]:
        if peso <= limite:
            return olimpica
    return PIU_PESANTE[gen]


def ordine_categoria(cat):
    """Per mettere in ordine le categorie: prima gli uomini, poi per peso, il + dopo."""
    m = re.match(r"^(Men|Women)'s (\+?)(\d+(?:\.\d+)?)kg$", cat or "")
    if not m:
        return (9, 0, 0, cat)
    return (0 if m.group(1) == "Men" else 1, float(m.group(3)), 1 if m.group(2) else 0, cat)


# Codici nazione: lo stesso pugile può comparire con codici diversi.
NEUTRALI = {"AIN": {"RUS", "BLR"}}           # atleti neutrali individuali
RIFUGIATI = {"EOR", "BRT", "RTA", "TRT"}     # squadre dei rifugiati (BRT nel CSV del 02/12/2026)
NAZIONI_BRITANNICHE = {"ENG", "SCO", "WAL", "NIR", "GGY", "JEY", "IOM", "GIB"}   # Giochi del Commonwealth

# Disciplina in Athletes: "Men's 55kg", "🔴Men's 50kg", "🔴Women's 48kg BOX"
RE_DISCIPLINA = re.compile(r"^\W*(Men|Women)'?s?\s*\+?\s*\d+", re.I)

PAUSA_NOTION = 0.35
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 165)
LIMITE_NOTION = 10000   # una ricerca dell'API Notion restituisce al massimo 10.000 righe (README regola 11)

FILE_JSON = CARTELLA / "boxing-performance.json"     # il file letto da boxing-performance.html
FILE_RAPPORTO = CARTELLA / "rapporto_elo_boxing.txt"
CSV_ABBINATI = CARTELLA / "boxing_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "boxing_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "boxing_elo_incerti.csv"
CSV_IDENTITA = CARTELLA / "boxing_elo_identita.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_boxing.txt."""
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
    """Incontri del db Agente Boxing, letti una Categoria alla volta (limite delle 10.000 righe).
    Le categorie sono le opzioni del select Categoria (filtrare su un'opzione che non esiste dà
    errore 400, scheda 65 §5 punto 10); in fondo si leggono anche le righe senza Categoria."""
    props = colonne_db(DS_BOX)
    mancanti = [c for c in COL_B.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "{NOMI_DB[DS_BOX]}" non trovo le colonne: {", ".join(mancanti)}')
    opzioni = [o["name"] for o in props[COL_B["cat"]].get("select", {}).get("options", [])]
    filtri = [(c, {"property": COL_B["cat"], "select": {"equals": c}}) for c in opzioni]
    filtri.append(("(senza categoria)", {"property": COL_B["cat"], "select": {"is_empty": True}}))
    incontri, visti = [], set()
    for nome, filtro in filtri:
        pagine = interroga(DS_BOX, filtro)
        if len(pagine) >= LIMITE_NOTION:
            sys.exit(f"ERRORE: {nome}: {len(pagine)} righe, è il limite di Notion. Va divisa ancora la lettura.")
        for pg in pagine:
            if pg["id"] in visti:
                continue
            visti.add(pg["id"])
            p = pg["properties"]
            incontri.append({k: (valore(p.get(c)) or "") for k, c in COL_B.items()})
        if pagine:
            log(f"  letti {nome}: {len(pagine)} incontri")
    return incontri


def leggi_athletes():
    """Pugili in Athletes. Restituisce (righe, colonne nuove mancanti, bandiere {"ITA": "🇮🇹"})."""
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
                       "elo": valore(p.get(COL_A["elo"])) if COL_A["elo"] in props else None,
                       "wb": valore(p.get(COL_A["wb"])), "won": valore(p.get(COL_A["won"])), "q": valore(p.get(COL_A["pass"])) == "Q",
                       "dob": valore(p.get(COL_A["dob"])) or ""})
    return atleti, nuove_mancanti, bandiere


def aggiorna_riga(atleta, nuovi):
    """Scrive in una riga ESISTENTE di Athletes rispettando la regola fondamentale:
    rifiuta qualsiasi colonna diversa da "ELO Box"."""
    props = {}
    for col, val in nuovi.items():
        if col in SCRIVIBILI_SEMPRE:
            props[col] = {"number": val}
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
    """Toglie da un nome di Athletes i simboli aggiunti a mano: medaglie in apice ('ᵒᶜ⁺³ˣʷᶜ', '²ˣʷᶜ'),
    emoji e tabulazioni. Una parola resta solo se è fatta di lettere, apostrofi, trattini e punti."""
    buone = []
    for parola in (nome or "").split():
        if all(unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo") or c in "'-’.`" for c in parola):
            buone.append(parola)
    return " ".join(buone)


def parole_nome(nome):
    """'HUANG Hsiao-wen' -> ['HSIAO', 'HUANG', 'WEN'] (maiuscole, senza accenti, in ordine alfabetico).
    L'ordine non conta: 'OH Yeonji' e 'Yeonji OH' danno le stesse parole. Gli apostrofi si tolgono
    ('O'ROURKE' -> 'OROURKE'), i trattini separano le parole."""
    t = senza_accenti(pulisci_nome(nome)).upper()
    t = re.sub(r"['`’]", "", t)              # O'ROURKE, O`ROURKE e OROURKE diventano uguali
    return sorted(re.findall(r"[A-Z]+", t))


def chiave_nome(nome):
    """Chiave di confronto: le parole del nome in ordine alfabetico ('HSIAO HUANG WEN')."""
    return " ".join(parole_nome(nome))


def parti_nome(nome):
    """(COGNOME, Nome, tutte le parole) normalizzati. Il cognome si riconosce dalle MAIUSCOLE:
    vale per 'COGNOME Nome' (PDF) e per 'Nome COGNOME' (Athletes). Se è tutto maiuscolo
    ('JOSH OFORI') il cognome non si sa: resta solo l'insieme delle parole."""
    parole = [p for p in re.sub(r"[^\w' -]+", " ", pulisci_nome(nome)).split() if p]
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    if not cognome or not altri:
        cognome, altri = parole, []
    c = "".join(parole_nome(" ".join(cognome)))
    n = "".join(parole_nome(" ".join(altri)))
    return c, n, chiave_nome(nome).replace(" ", "")


def codice_noc(valore_noc):
    """'🇮🇹ITA' -> 'ITA' (ultime tre lettere maiuscole)."""
    m = re.search(r"([A-Z]{3})\s*$", valore_noc or "")
    return m.group(1) if m else ""


def nazione_base(noc):
    """Nazione «di confronto»: IBN-IND -> IND, ENG/SCO/WAL/NIR/GGY… -> GBR, il resto com'è."""
    p = paese_iba(noc)
    if p:
        return p
    return "GBR" if noc in NAZIONI_BRITANNICHE else noc


def lettere(chiave):
    """'CHOL MI PANG' e 'CHOLMI PANG' -> stesse lettere (in ordine alfabetico, senza spazi)."""
    return "".join(sorted(chiave.replace(" ", "")))


def paese_iba(noc):
    """Squadre neutrali IBA: 'IBN-IND' -> 'IND', 'IBA-MGL' -> 'MGL'. Per i codici senza paese
    ('IBA-PRO', 'IBA-PRO-2') o tagliati nel PDF ('IBA-M', 'IBN-I') restituisce None."""
    m = re.fullmatch(r"(?:IBA|IBN|IBP)-([A-Z]{3})", noc or "")      # IBP dalla 0.4
    return m.group(1) if m and m.group(1) != "PRO" else None


def simile(x, y):
    return difflib.SequenceMatcher(None, x, y).ratio() if x and y else 0.0


def contenuto(corte, lunghe):
    """Tutte le parole del nome più corto (almeno 2) stanno in quello più lungo; l'ultima può essere
    troncata ('ANDR' dentro 'ANDRES'). Es. 'ROSENOV Radoslav' dentro 'ROSENOV Radoslav Simeonov'."""
    if len(corte) < 2 or len(corte) > len(lunghe) or corte == lunghe:
        return False
    # ogni parola del nome corto: uguale, inizio di una parola lunga (almeno 4 lettere, 'SEWON' in
    # 'SEWONRETS'), oppure un'iniziale ('Q' per 'QUINCY'); due parole non possono usare la stessa
    usate = set()
    for x in sorted(corte, key=len, reverse=True):
        trovata = next((j for j, y in enumerate(lunghe) if j not in usate and
                        (x == y or (len(x) >= 4 and y.startswith(x)) or (len(x) == 1 and y.startswith(x)))), None)
        if trovata is None:
            return False
        usate.add(trovata)
    return any(len(x) > 1 for x in corte)


# ====================================================================== RICONOSCIMENTO PUGILI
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

    Un "pezzo" è (genere, chiave del nome, NOC). Si uniscono, con lo STESSO nome:
      1. le squadre neutrali IBA e il loro paese (IBN-IND con IND);
      2. AIN con RUS o BLR;
      3. i rifugiati (EOR, BRT…), le nazioni britanniche (ENG, SCO, WAL, NIR…) e i codici IBA
         senza paese (IBA-PRO, IBA-M…) con l'UNICO altro NOC di quel nome;
    e, con la STESSA nazione:
      4. le stesse lettere con spazi diversi ('PANG Chol Mi' / 'PANG Cholmi');
      5. il nome più corto (almeno 2 parole) contenuto nel più lungo ('ROSENOV Radoslav' dentro
         'ROSENOV Radoslav Simeonov', 'OKAZAWA Sewonrets Q. M.' dentro 'OKAZAWA Sewonrets Quincy
         Mensah'), se quel nome corto ha una sola possibilità.
    Per le regole 4 e 5 la nazione si confronta «di base»: IBN-IND = IND, ENG/SCO/WAL/NIR = GBR.
    Tutti gli altri cambi di NOC restano separati (cambi di nazionalità o omonimi) e finiscono nel
    rapporto. Restituisce (persona per pezzo, info per persona).
    """
    g = Gruppi()
    nomi_di_pezzo = defaultdict(Counter)
    nocs_per_nome = defaultdict(set)
    for m in incontri:
        for lato in ("1", "2"):
            pezzo = (m["gender"], chiave_nome(m["p" + lato]), m["noc" + lato])
            g.trova(pezzo)
            nomi_di_pezzo[pezzo][m["p" + lato]] += 1
            nocs_per_nome[(pezzo[0], pezzo[1])].add(pezzo[2])

    for (gen, nome), nocs in nocs_per_nome.items():
        for noc in nocs:                                   # regola 1
            paese = paese_iba(noc)
            if paese and paese in nocs:
                g.unisci((gen, nome, paese), (gen, nome, noc))
        for neutro, paesi in NEUTRALI.items():             # regola 2
            if neutro in nocs:
                for paese in nocs & paesi:
                    g.unisci((gen, nome, paese), (gen, nome, neutro))
        speciali = {n for n in nocs if n in RIFUGIATI or n in NAZIONI_BRITANNICHE
                    or (n[:4] in ("IBA-", "IBN-", "IBP-") and not paese_iba(n))}
        altri = {n for n in nocs - speciali - set(NEUTRALI) if not paese_iba(n)}
        if speciali and len(altri) == 1:                   # regola 3
            for s in speciali:
                g.unisci((gen, nome, next(iter(altri))), (gen, nome, s))

    # regole 4 e 5, nella stessa nazione «di confronto» (IBN-IND = IND, ENG/SCO/WAL = GBR):
    #   4. stesse lettere con spazi diversi ('PANG Chol Mi' / 'PANG Cholmi'), almeno 8 lettere;
    #   5. nome contenuto nel più lungo, se c'è UNA sola persona possibile. Si parte dai nomi più
    #      lunghi e si ripete finché si trova qualcosa: così prima si uniscono tra loro le scritture
    #      lunghe ('DELGADO Scarlett Savannah' e '... Savannah Rene') e poi quella corta
    #      ('SCARLETT DELGADO').
    per_nazione = defaultdict(list)
    for pezzo in list(g.padre):
        gen, nome, noc = pezzo
        per_nazione[(gen, nazione_base(noc))].append(pezzo)
    for pezzi in per_nazione.values():
        per_lettere = defaultdict(list)
        for p in pezzi:
            if len(p[1].replace(" ", "")) >= 8:
                per_lettere[lettere(p[1])].append(p)
        for gruppo in per_lettere.values():
            for p in gruppo[1:]:
                g.unisci(gruppo[0], p)
        pezzi.sort(key=lambda p: (-len(p[1].split()), p))
        cambiato = True
        while cambiato:
            cambiato = False
            for corto in pezzi:
                pc = corto[1].split()
                lunghi = {g.trova(p) for p in pezzi if g.trova(p) != g.trova(corto) and contenuto(pc, p[1].split())}
                if len(lunghi) == 1:
                    g.unisci(next(iter(lunghi)), corto)
                    cambiato = True

    persone = defaultdict(lambda: {"pezzi": set(), "nomi": Counter()})
    for pezzo in list(g.padre):
        P = persone[g.trova(pezzo)]
        P["pezzi"].add(pezzo)
        P["nomi"].update(nomi_di_pezzo[pezzo])
    chiave_persona, info = {}, {}
    for radice, P in persone.items():
        pid = "N:" + "|".join(radice)
        nomi = [n for n, _ in P["nomi"].most_common()]
        info[pid] = {"nomi": nomi, "nome": forma_preferita(nomi),
                     "nocs": sorted({p[2] for p in P["pezzi"]}), "gender": radice[0],
                     "chiavi": sorted({p[1] for p in P["pezzi"]})}
        for pezzo in P["pezzi"]:
            chiave_persona[pezzo] = pid
    return chiave_persona, info


def forma_preferita(nomi):
    """Tra le scritture dello stesso pugile sceglie «COGNOME Nome» (prima parola tutta maiuscola,
    non tutto il nome); a parità la più frequente (l'elenco arriva già in ordine di frequenza)."""
    def punteggio(i_n):
        i, n = i_n
        p = n.split()
        return (len(p) > 1 and p[0].isupper() and not n.isupper(), -i)
    return max(enumerate(nomi), key=punteggio)[1]


def persona(chiave_persona, m, lato):
    return chiave_persona[(m["gender"], chiave_nome(m["p" + lato]), m["noc" + lato])]


# ====================================================================== CALCOLO ELO
def con_inattivita(rating, ultima, giorno):
    """Calo per inattività (come judo, scherma, taekwondo) tra la data `ultima` e la data `giorno`."""
    if not USA_INATTIVITA or not ultima:
        return rating
    d1, d2 = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi_fermo = (d2.year - d1.year) * 12 + (d2.month - d1.month) - (1 if d2.day < d1.day else 0)
    mesi_calo = mesi_fermo - MESI_SENZA_EFFETTO
    if mesi_calo <= 0:
        return rating
    return ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO_MENSILE) ** mesi_calo


def e_iba(torneo):
    return "IBA" in (torneo or "").upper().split()


def tipo_margine(m):
    """'netto' (KO, RSC, ABD, squalifiche), '5-0', '4-1' o 'stretto' (3-2, 4-3...)."""
    if m["dec"] in DECISIONI_NETTE:
        return "netto"
    s = (m["score"] or "").strip()
    if s in ("5-0", "4-1"):
        return s
    return "stretto"


def filtra(incontri, chiave_persona, escluse=None):
    """Tiene gli incontri utilizzabili; restituisce (validi ordinati, scarti per motivo)."""
    escluse = DECISIONI_ESCLUSE if escluse is None else escluse
    scarti, validi = Counter(), []
    for m in incontri:
        if m["dec"] in escluse:
            scarti[f"decisione '{m['dec'] or 'vuota'}' (esclusa)"] += 1
        elif m["livello"] not in COEFF_LIVELLO:
            scarti[f"Livello sconosciuto: '{m['livello']}'"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["data"] or ""):
            scarti["data mancante"] += 1
        elif not re.match(r"^(Men|Women)'s ", m["cat"] or ""):
            scarti[f"categoria non riconosciuta: '{m['cat']}'"] += 1
        else:
            a, b = persona(chiave_persona, m, "1"), persona(chiave_persona, m, "2")
            if a == b:
                scarti["stesso pugile nei due angoli"] += 1
                continue
            if m["turno"] not in ORDINE_TURNI:
                scarti[f"turno non previsto (messo prima dei quarti): '{m['turno']}'"] += 1
            validi.append(dict(m, a=a, b=b, margine=tipo_margine(m)))
    validi.sort(key=lambda m: (m["data"], m["torneo"], ORDINE_TURNI.get(m["turno"], 4.5), m["uid"]))
    return validi, scarti


def calcola_elo(validi, oggi, k_base=K_BASE, usa_margine=None, verifica_da=None, coeff=None,
                fattore_iba=None, nomi=None):
    """Calcola l'ELO di tutti i pugili (uno per pugile, su tutte le categorie).

    Restituisce (dizionario persona -> scheda, statistiche delle previsioni). Le previsioni si
    misurano dagli incontri a partire da `verifica_da`, solo quando entrambi i pugili avevano già
    almeno SOGLIA_MOSTRA incontri: un modello che "indovina" di più è un modello migliore.
    """
    usa_margine = USA_MARGINE if usa_margine is None else usa_margine
    nomi = nomi or {}
    coeff = coeff or COEFF_LIVELLO
    fattore_iba = FATTORE_IBA if fattore_iba is None else fattore_iba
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
        a["noc"] = noc or a["noc"]                                  # tengo il NOC più recente
        return a

    for m in validi:
        # nome mostrato: la forma «COGNOME Nome» scelta in riconosci_atleti (se c'è)
        w = scheda(m["a"], nomi.get(m["a"], m["p1"]), m["noc1"], m["gender"])       # vincitore
        l = scheda(m["b"], nomi.get(m["b"], m["p2"]), m["noc2"], m["gender"])       # sconfitto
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
        fed = fattore_iba if e_iba(m["torneo"]) else 1.0
        for x, r_io, r_avv, s in ((w, rw, rl, 1), (l, rl, rw, 0)):
            atteso = 1 / (1 + 10 ** ((r_avv - r_io) / 400))
            k = k_base * coeff[m["livello"]] * fed * marg * (MOLT_NUOVO if x["n"] < SOGLIA_NUOVO else 1)
            x["rating"] = r_io + k * (s - atteso)
            x["n"] += 1
            x["v"] += s
            x["ultima"] = m["data"]
            x["max"] = max(x["max"], x["rating"])
            x["categorie"][m["cat"]] += 1
            if m["torneo"] not in x["gare"]:
                x["gare"].append(m["torneo"])
            # storico: un punto per torneo (il valore dopo l'ultimo incontro di quel torneo)
            if x["storico"] and x["storico"][-1][2] == m["torneo"]:
                x["storico"][-1] = [m["data"], round(x["rating"]), m["torneo"]]
            else:
                x["storico"].append([m["data"], round(x["rating"]), m["torneo"]])

    for a in A.values():
        a["elo"] = con_inattivita(a["rating"], a["ultima"], oggi.isoformat())
        a["n_gare"] = len(a["gare"])
        a["livello"] = livello_elo(a["n"], a["n_gare"])
        a["categoria"] = a["categorie"].most_common(1)[0][0]       # categoria con più incontri
        olimp = Counter()
        for c, n in a["categorie"].items():
            olimp[categoria_olimpica(c)] += n
        a["olimpica"] = olimp.most_common(1)[0][0]
    return A, prev


def livello_elo(n, gare, soglie=None):
    """'nascosto' / 'provvisorio' / 'stabile' secondo le soglie (incontri, tornei)."""
    (mostra, min_m), (stabile, min_s) = soglie or ((SOGLIA_MOSTRA, MIN_GARE_MOSTRA),
                                                   (SOGLIA_STABILE, MIN_GARE_STABILE))
    if n >= stabile and gare >= min_s:
        return "stabile"
    if n >= mostra and gare >= min_m:
        return "provvisorio"
    return "nascosto"


def testo_previsioni(prev):
    if not prev["n"]:
        return "nessun incontro da valutare"
    return (f"{prev['n']} incontri · favorito vincente {100 * prev['giuste'] / prev['n']:.1f}% · "
            f"Brier {prev['brier'] / prev['n']:.4f} · log-loss {prev['logloss'] / prev['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def genere_athletes(disc):
    """Discipline di una riga di Athletes -> insieme dei generi ('Men'/'Women')."""
    out = set()
    for d in disc:
        m = RE_DISCIPLINA.match((d or "").strip())
        if m:
            out.add("Men" if m.group(1).lower() == "men" else "Women")
    return out


def nocs_compatibili(nocs):
    """I NOC di un pugile, più quelli con cui può comparire in Athletes (IBN-IND -> IND, AIN -> RUS,
    ENG/SCO/WAL/NIR -> GBR)."""
    out = set(nocs)
    for n in nocs:
        if paese_iba(n):
            out.add(paese_iba(n))
        if n in NEUTRALI:
            out |= NEUTRALI[n]
        if n in NAZIONI_BRITANNICHE:
            out.add("GBR")
        if n == "NIR":
            out.add("IRL")
    return out


def abbina(A, info, athletes):
    """Divide i pugili in abbinati / da creare / incerti.
    Restituisce  persona -> {"esito", "page", "motivo", "candidati"}."""
    for r in athletes:
        r["_gen"] = genere_athletes(r["disc"])
        r["_c"], r["_n"], r["_ins"] = parti_nome(r["nome"])
        r["_codice"] = codice_noc(r["noc"])
    esiti, certi_per_riga = {}, defaultdict(list)
    for pid, a in A.items():
        I = info[pid]
        nocs = nocs_compatibili(I["nocs"])
        esatti, simili = [], []
        for nome in I["nomi"][:4]:
            c, n, ins = parti_nome(nome)
            for r in athletes:
                if r in esatti or r in simili:
                    continue
                if ins and ins == r["_ins"]:                              # stesse parole
                    esatti.append(r)
                elif (c and c == r["_c"] and n and r["_n"]
                      and (n.startswith(r["_n"]) or r["_n"].startswith(n) or simile(n, r["_n"]) >= 0.75)):
                    simili.append(r)
                elif simile(ins, r["_ins"]) >= 0.85:
                    simili.append(r)
        buoni = [r for r in esatti if (r["_codice"] in nocs or not r["_codice"])
                 and (not r["_gen"] or a["gender"] in r["_gen"])]
        contenuti = []
        if not esatti:
            # nome di Athletes più corto o più lungo di quello dei PDF, stessa nazione
            # ('Ayoub GHADFA DRISSI' / 'GHADFA DRISSI EL AISSAOUI Ayoub', 'Omailyn C ALCALA CEGOVIA' /
            # 'ALCALA Omailyn'): vale solo con lo STESSO NOC e un solo candidato
            for nome in I["nomi"][:4]:
                pa = parole_nome(nome)
                for r in athletes:
                    pr = parole_nome(r["nome"])
                    if (r not in contenuti and r["_codice"] in nocs and (not r["_gen"] or a["gender"] in r["_gen"])
                            and (contenuto(pa, pr) or contenuto(pr, pa))):
                        contenuti.append(r)
        if len(contenuti) == 1:
            esiti[pid] = {"esito": "abbinato", "page": contenuti[0]["page"], "motivo": "nome contenuto + NOC",
                          "candidati": contenuti}
            certi_per_riga[contenuti[0]["page"]].append(pid)
        elif contenuti:
            esiti[pid] = {"esito": "incerto", "page": None, "candidati": contenuti,
                          "motivo": f"{len(contenuti)} righe con il nome contenuto: "
                                    + ", ".join(r["nome"] for r in contenuti[:3])}
        elif len(buoni) == 1 and len(esatti) == 1:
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
    for page, pids in certi_per_riga.items():          # due pugili sulla stessa riga: nessuno è certo
        if len(pids) > 1:
            for pid in pids:
                esiti[pid].update(esito="incerto", page=None,
                                  motivo=f"{len(pids)} pugili con lo stesso nome sulla stessa riga")
    prese = {e["page"] for e in esiti.values() if e["esito"] == "abbinato"}
    for e in esiti.values():                            # una riga già presa non è più candidata
        if e["esito"] != "incerto":
            continue
        rimasti = [r for r in e["candidati"] if r["page"] not in prese]
        if not rimasti:
            e.update(esito="da creare", motivo="l'unica riga somigliante è già abbinata a un altro pugile",
                     candidati=[])
        else:
            e["candidati"] = rimasti
    return esiti


# ====================================================================== USCITE
def tag(a):
    return {"stabile": "", "provvisorio": " (provvisorio)", "nascosto": " [non mostrato]"}[a["livello"]]


def stampa_classifiche(A, quanti=8):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO DI PROVA (primi {quanti} per categoria olimpica LA28; pesi vicini riuniti)")
    log("=" * 78)
    for cat in OLIMPICHE:
        lista = sorted((a for a in A.values() if a["olimpica"] == cat and a["livello"] != "nascosto"),
                       key=lambda a: -a["elo"])
        log(f"\n{cat}  ({len(lista)} con ELO mostrato)")
        for i, a in enumerate(lista, 1):
            if i <= quanti or a["noc"] == "ITA":
                segno = "  ← Italia" if a["noc"] == "ITA" and i > quanti else ""
                log(f"  {i:>3}. {a['nome'][:30]:<30} {a['noc']:<7} {a['elo']:7.0f}  {a['categoria'][-7:]:>7} "
                    f"{a['n']:>3} inc. {a['n_gare']:>2} tornei{tag(a)}{segno}")


def stampa_soglie(A):
    log("\n" + "=" * 78)
    log("SCELTA DELLE SOGLIE: pugili con ELO mostrato (provvisorio + stabile) / stabili")
    log("=" * 78)
    for soglie in [((3, 2), (6, 3)), ((4, 2), (8, 3)), ((5, 2), (10, 3)), ((6, 3), (12, 4))]:
        lv = [livello_elo(a["n"], a["n_gare"], soglie) for a in A.values()]
        segno = "  ← attuali" if soglie == ((SOGLIA_MOSTRA, MIN_GARE_MOSTRA),
                                            (SOGLIA_STABILE, MIN_GARE_STABILE)) else ""
        log(f"  provvisorio {soglie[0][0]} inc./{soglie[0][1]} tornei · stabile {soglie[1][0]}/{soglie[1][1]}: "
            f"{len(lv) - lv.count('nascosto'):>5} mostrati, {lv.count('stabile'):>5} stabili{segno}")


def scrivi_csv(percorso, intestazione, righe):
    """CSV con il punto e virgola: si apre bene con Excel in italiano."""
    with open(percorso, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def link(page_id):
    return f"https://app.notion.com/p/{(page_id or '').replace('-', '')}" if page_id else ""


def nome_athletes(nome):
    """'MUYDINKHUJAEV Asadkhuja' (PDF) -> 'Asadkhuja MUYDINKHUJAEV' (formato di Athletes)."""
    parole = nome.split()
    cognome = [p for p in parole if len(p) > 1 and p == p.upper() and p != p.lower()]
    altri = [p for p in parole if p not in cognome]
    return " ".join(altri + cognome) if cognome and altri else nome


def salva_elenchi(A, info, esiti, per_page):
    def base(pid):
        a = A[pid]
        return [a["nome"], "/".join(info[pid]["nocs"]), a["categoria"], a["olimpica"], round(a["elo"]),
                a["n"], a["n_gare"], a["livello"]]
    intest = ["Nome nei PDF", "NOC", "Categoria principale", "Categoria LA28", "ELO", "Incontri", "Tornei",
              "Livello"]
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
    """boxing-performance.json: tutto ciò che servirà a boxing-performance.html.

    Per stare leggero il file usa elenchi di numeri invece di nomi ripetuti:
      gare[i]     = [nome del torneo, livello, prima data, ultima data, 1 se IBA]
      turni, categorie, decisioni = elenchi di testi; negli incontri c'è la posizione nell'elenco
      atleti[k]   = oggetto con chiavi corte (come il taekwondo, scheda 62 §10.1)
      incontri[j] = [gara, data, turno, categoria, vincitore, sconfitto, Score, decisione, Round]
    Gli incontri sono TUTTI, anche i walkover (servono ai piazzamenti: una finale vinta per WO
    vale comunque l'oro); la pagina sa che quelli non contano nell'ELO.
    """
    tenuti = [m for m in incontri if m["livello"] in COEFF_LIVELLO
              and re.fullmatch(r"\d{4}-\d{2}-\d{2}", m["data"] or "") and re.match(r"^(Men|Women)'s ", m["cat"])]
    turni = list(ORDINE_TURNI)
    for m in tenuti:
        if m["turno"] not in turni:
            turni.append(m["turno"])
    tenuti.sort(key=lambda m: (m["data"], m["torneo"], turni.index(m["turno"]), m["uid"]))
    gare = {}
    for m in tenuti:
        g = gare.setdefault(m["torneo"], [m["torneo"], m["livello"], m["data"], m["data"], int(e_iba(m["torneo"]))])
        g[2], g[3] = min(g[2], m["data"]), max(g[3], m["data"])
    elenco_gare = sorted(gare.values(), key=lambda g: (g[3], g[0]))
    ig = {g[0]: i for i, g in enumerate(elenco_gare)}
    categorie = sorted({m["cat"] for m in tenuti}, key=ordine_categoria)
    decisioni = sorted({m["dec"] for m in tenuti})
    ordine_pid, ip = [], {}

    def indice(pid):
        if pid not in ip:
            ip[pid] = len(ordine_pid)
            ordine_pid.append(pid)
        return ip[pid]
    righe = []
    for m in tenuti:
        righe.append([ig[m["torneo"]], m["data"], turni.index(m["turno"]), categorie.index(m["cat"]),
                      indice(persona(chiave_persona, m, "1")), indice(persona(chiave_persona, m, "2")),
                      (m["score"] or "").strip(), decisioni.index(m["dec"]), (m["round"] or "").strip()])
    cat_di = defaultdict(Counter)
    for r in righe:
        cat_di[r[4]][r[3]] += 1
        cat_di[r[5]][r[3]] += 1
    lettera = {"stabile": "s", "provvisorio": "p", "nascosto": "h"}
    atleti = []
    for k, pid in enumerate(ordine_pid):
        I = info[pid]
        x = {"n": I["nome"], "c": I["nocs"][-1], "g": "U" if I["gender"] == "Men" else "D"}
        a = A.get(pid)
        if a:
            x.update(n=a["nome"], c=a["noc"], k=categorie.index(a["categoria"]), o=OLIMPICHE.index(a["olimpica"]),
                     v=round(a["elo"]), l=lettera[a["livello"]], x=round(a["max"]), i=a["n"], w=a["v"],
                     ng=a["n_gare"], u=a["ultima"])
            if a["livello"] != "nascosto":            # storico solo per chi ha l'ELO mostrato
                x["st"] = [[ig[s[2]], s[1]] for s in a["storico"] if s[2] in ig]
        else:                                         # nessun incontro valido per l'ELO (solo walkover)
            c = cat_di[k].most_common(1)[0][0]
            olimp = Counter()
            for ci, n in cat_di[k].items():
                olimp[OLIMPICHE.index(categoria_olimpica(categorie[ci]))] += n
            x.update(k=c, o=olimp.most_common(1)[0][0], v=None, l="-", i=0, w=0)
        e = esiti.get(pid)
        if e and e["esito"] == "abbinato":            # dati del db Athletes (solo per gli abbinati)
            riga = per_page[e["page"]]
            if isinstance(riga.get("won"), (int, float)):
                x["won"] = round(riga["won"], 2)
            if isinstance(riga.get("wb"), (int, float)):   # 0.3: punti World Boxing (formula 🥊WB)
                x["wb"] = round(riga["wb"], 2)
            if riga.get("q"):
                x["q"] = 1
            anni = eta(riga.get("dob"), oggi)
            if anni:
                x["e"] = anni
        atleti.append(x)
    usati = {codice_noc(x["c"]) or x["c"] for x in atleti} | {paese_iba(x["c"]) for x in atleti}
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "nuovo_atleta": [SOGLIA_NUOVO, MOLT_NUOVO],
                       "coefficienti": COEFF_LIVELLO, "fattore_iba": FATTORE_IBA,
                       "esclusi": sorted(d for d in DECISIONI_ESCLUSE if d), "inattivita": USA_INATTIVITA,
                       "soglia_provvisorio": [SOGLIA_MOSTRA, MIN_GARE_MOSTRA],
                       "soglia_stabile": [SOGLIA_STABILE, MIN_GARE_STABILE]},
            "categorie": categorie, "olimpiche": OLIMPICHE, "turni": turni, "decisioni": decisioni,
            "gare": elenco_gare, "bandiere": {c: f for c, f in bandiere.items() if c in usati},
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
    log(f"ELO Boxing {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'} "
        f"· data del calcolo {oggi.isoformat()}")

    # 1. lettura
    nuove_mancanti = []
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        incontri, athletes, bandiere = raw["incontri"], raw.get("athletes", []), raw.get("bandiere", {})
    else:
        incontri = leggi_incontri()
        athletes, nuove_mancanti, bandiere = leggi_athletes()
    log(f"Incontri letti dal db Agente Boxing: {len(incontri)}")
    log(f"Righe di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}")
    if nuove_mancanti:
        avviso = f"In Athletes manca la proprietà {', '.join(nuove_mancanti)} (Numero): va creata prima del lancio vero."
        if not solo_prova:
            sys.exit("ERRORE: " + avviso)
        log("AVVISO: " + avviso)

    # 2. riconoscimento dei pugili
    chiave_persona, info = riconosci_atleti(incontri)
    log("\n" + "=" * 78)
    log("RICONOSCIMENTO DEI PUGILI")
    log("=" * 78)
    pezzi = len(chiave_persona)
    log(f"Scritture diverse (genere + nome + NOC): {pezzi} · pugili riconosciuti: {len(info)}")
    piu_noc = [i for i in info.values() if len(i["nocs"]) > 1]
    piu_nomi = [i for i in info.values() if len(i["chiavi"]) > 1]
    log(f"Pugili con più NOC uniti (IBA neutrali, AIN, rifugiati, nazioni britanniche): {len(piu_noc)} · es. "
        + "; ".join(f"{i['nomi'][0]} [{'/'.join(i['nocs'])}]" for i in piu_noc[:8]))
    log(f"Pugili con il nome scritto in più modi, uniti: {len(piu_nomi)} · es. "
        + "; ".join(" = ".join(i["nomi"][:2]) for i in piu_nomi[:8]))
    nomi_multi = defaultdict(set)                      # stesso nome con NOC diversi, NON uniti
    for i in info.values():
        for ch in i["chiavi"]:
            nomi_multi[(i["gender"], ch)].add("/".join(i["nocs"]))
    separati = [(k, v) for k, v in nomi_multi.items() if len(v) > 1]
    log(f"Stesso nome con NOC diversi, tenuti SEPARATI (cambi di nazionalità o omonimi) [DA VERIFICARE]: "
        f"{len(separati)} · " + "; ".join(f"{k[1]} [{', '.join(sorted(v))}]" for k, v in separati[:12]))
    scrivi_csv(CSV_IDENTITA, ["Identificativo", "Nomi", "NOC", "Genere"],
               [[pid, " / ".join(i["nomi"][:4]), "/".join(i["nocs"]), i["gender"]]
                for pid, i in info.items() if len(i["nocs"]) > 1 or len(i["chiavi"]) > 1])

    # 3. calcolo
    validi, scarti = filtra(incontri, chiave_persona)
    log("\n" + "=" * 78)
    log("CALCOLO")
    log("=" * 78)
    log(f"Incontri usati nell'ELO: {len(validi)} (di cui nei tornei IBA, K × {FATTORE_IBA}: "
        f"{sum(1 for m in validi if e_iba(m['torneo']))})")
    for motivo, n in scarti.most_common():
        log(f"  esclusi {n}: {motivo}")
    log("Decisioni negli incontri usati: " + ", ".join(f"{k} {v}" for k, v in Counter(m["dec"] for m in validi).most_common()))
    A, prev = calcola_elo(validi, oggi, verifica_da=DATA_VERIFICA,
                          nomi={pid: i["nome"] for pid, i in info.items()})
    livelli = Counter(a["livello"] for a in A.values())
    log(f"Pugili con ELO: {len(A)} · stabili {livelli['stabile']} · provvisori {livelli['provvisorio']} · "
        f"non mostrati {livelli['nascosto']}")

    # 4. bontà delle previsioni e varianti
    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (incontri dal {DATA_VERIFICA}, entrambi con almeno {SOGLIA_MOSTRA} incontri prima)")
    log("=" * 78)
    log(f"  Regole di Gualtiero (K {K_BASE}):          {testo_previsioni(prev)}")
    varianti = [("K 32", dict(k_base=32)), ("K 48", dict(k_base=48)), ("K 60", dict(k_base=60)),
                ("tornei IBA come World Boxing (× 1)", dict(fattore_iba=1.0)),
                ("con margine di vittoria", dict(usa_margine=True)),
                ("livelli tutti 1 (senza coefficienti)", dict(coeff={k: 1.0 for k in COEFF_LIVELLO}))]
    for nome, opz in varianti:
        _, p = calcola_elo(validi, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  Variante {nome:<34} {testo_previsioni(p)}")
    validi_wo, _ = filtra(incontri, chiave_persona, escluse={"NC", ""})
    _, p = calcola_elo(validi_wo, oggi, verifica_da=DATA_VERIFICA)
    log(f"  Variante {'walkover compresi':<34} {testo_previsioni(p)}")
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
    log(f"Righe di Athletes: {len(athletes)}, abbinate: {len(usate)}, senza incontri riconosciuti: "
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
    n_at, n_inc, n_gare = salva_performance(A, info, esiti, incontri, chiave_persona, per_page, bandiere, oggi)
    log(f"\n{FILE_JSON.name}: {n_at} pugili, {n_inc} incontri, {n_gare} tornei, "
        f"{FILE_JSON.stat().st_size / 1e6:.1f} MB")

    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 6. scrittura su Notion (solo Athletes; solo ELO Box; solo abbinati)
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
        if riga["elo"] is not None and round(riga["elo"]) == elo:
            invariate += 1
            continue
        try:
            aggiorna_riga(riga, {"ELO Box": elo})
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
