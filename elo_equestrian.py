#!/usr/bin/env python3
"""ELO Equestrian (scheda 72) – repo map-q-la28 · versione 0.3 del 18/12/2026
   0.3: CORREZIONE (18/12/2026). La colonna «Fonte» (tipo url) non veniva letta: la funzione valore()
        non conosceva il tipo url e restituiva sempre vuoto. Le classifiche si riconoscevano quindi solo da
        Tipo + Prova, e due edizioni di una gara con lo stesso nome della prova diventavano UNA classifica
        sola (es. «Defender Burghley CCI5*-L» 2025 e 2026: due vincitori, due secondi…; 13 prove individuali).
        Ora: valore() legge anche gli url e la classifica si riconosce da Torneo + Fonte + Tipo + Prova
        (il Torneo contiene l'anno, quindi basta anche con un equestrian_raw.json vecchio, senza Fonte).
        Effetto: le 13 prove tornano 26, gli ELO cambiano un po' per i cavalieri coinvolti, e nella pagina
        dei risultati il link «Classifica originale» funziona.
   0.2: scelte dalla "Solo prova" con i dati veri (8/12/2026): K 128 (era 96) e proposta b SPENTA
        (le prove di uno stesso torneo pesano ognuna per intero: con i dati veri prevede meglio);
        nomi delle squadre = NOC anche nel rapporto; varianti del rapporto ricentrate sulla nuova scelta;
        per la pagina si legge da Athletes « 🔢 TOT PTS» (punti, con lo spazio iniziale nel nome) al posto
        di «WON 🔺» (richiesta di Gualtiero dell'8/12/2026); nel json la chiave è "pts".
   0.1: prima versione.

Che cosa fa
-----------
1. Legge da Notion le righe del db "🐎 Agente Equestrian" (una riga per binomio e per prova, una riga per
   squadra; le scrive l'agente equestrian dai siti dei cronometristi, scheda 70).
2. Calcola SEI ELO separati, come le 6 prove olimpiche: Dressage, Completo (Eventing) e Salto (Jumping),
   individuale e a squadre. Partenza 1500 per tutti.
     - individuale: l'ELO è del CAVALIERE (non del cavallo), riconosciuto dall'ID FEI o, se manca, dal nome;
     - squadre: l'ELO è della NAZIONE.
3. REGOLE DI GUALTIERO (8/12/2026):
     - ogni prova (classifica) è una gara; conta la POSIZIONE in classifica;
     - eliminati e ritirati (EL, RT, RET, WD; e NC = non classificato senza motivo) sono a PARI MERITO
       dopo l'ultimo classificato; non partiti (DNS) e squalificati (DSQ) sono ESCLUSI;
     - peso della gara: Giochi Olimpici 1,4 · Campionati del Mondo 1,3 · Finale Coppa del Mondo 1,2 ·
       Rolex Grand Slam 1,15 · CCI5*-L 1,1 · Finale Nations Cup 1,1 · Campionati Europei 1,05 ·
       Nations Cup 1 · Coppa del Mondo 1 · Grand Prix 5* 0,95.
4. Formula (come tiro, vela e arrampicata): ogni classifica = confronti a coppie (chi è davanti "batte"
   chi è dietro, pari merito = mezzo punto); variazione = K / (N − 1) × somma di (risultato − atteso);
   tutti i rating della classifica si aggiornano INSIEME, dai valori di prima della prova.
5. PROPOSTE DI CLAUDE (accese di serie; il rapporto le confronta con le regole "pure"):
     a. un cavaliere con PIÙ CAVALLI nella stessa prova conta UNA volta, con il suo risultato migliore
        (altrimenti "gareggerebbe contro sé stesso"); gli altri cavalli restano nelle pagine;
     b. PROVE DELLA STESSA MANIFESTAZIONE (SPENTA dalla 0.2: con i dati veri prevede peggio): le prove di un
        torneo nella stessa disciplina si dividerebbero il peso (K × 1/√n). Si riaccende con RIPARTO = "radice";
     c. nuovi: K × 1,5 nelle prime 3 prove; inattività: 6 mesi senza effetto, poi −2% al mese verso 1500;
     d. FORZA DELLA SQUADRA: le prove a squadre sono poche (4 dal 2025), quindi accanto all'ELO della nazione
        si calcola anche la media dei 3 migliori ELO individuali della nazione nella disciplina.
6. Misura quanto bene l'ELO prevede i risultati (prove dal DATA_VERIFICA) e confronta varianti (K, pesi,
   riparto, cavalli multipli).
7. Abbina i cavalieri a Athletes (Sport = "Equestrian"): ABBINATI / DA CREARE / INCERTI. Non crea pagine.
8. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV, equestrian_raw.json,
   equestrian-dati.json (letto dalle pagine equestrian-performance.html ed equestrian-risultati.html).
9. Nel lancio vero scrive in Athletes, SOLO per gli abbinati e SOLO SE LE PROPRIETÀ ESISTONO:
     - "ELO Dressage", "ELO Eventing", "ELO Jumping" (riscritti a ogni calcolo; create l'8/12/2026);
     - "ID FEI" solo dove è vuoto (creata l'8/12/2026).
   Se in Athletes le proprietà non ci sono, lo script lo dice e non scrive niente in Athletes
   (equestrian-dati.json si salva comunque).

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da quelle ammesse.

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_equestrian.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_equestrian.py      lancio vero
  python elo_equestrian.py --da-raw equestrian_raw.json         collaudo con dati salvati (non tocca Notion)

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
DS_EQUESTRIAN = "42ff48c9-aad9-8117-9df7-000be12ea38b"   # data source del db "🐎 Agente Equestrian"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"     # data source del db Athletes
NOMI_DB = {DS_EQUESTRIAN: "🐎 Agente Equestrian", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Equestrian (scheda 70 §7)
COL_E = {"uid": "ID univoco", "cavaliere": "Cavaliere", "noc": "NOC", "id": "ID FEI", "cavallo": "Cavallo",
         "componenti": "Componenti", "disciplina": "Disciplina", "tipo": "Tipo", "prova": "Prova",
         "torneo": "Torneo", "livello": "Livello", "pos": "Posizione", "stato": "Stato",
         "punteggio": "Punteggio", "data": "Data", "fonte": "Fonte", "crono": "Cronometrista"}
CRONOMETRISTI = ("Longines", "SCG", "WST", "Badminton", "Rechenstelle", "StartBox")
# Nomi ESATTI delle proprietà di Athletes già esistenti
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina"}
SPORT_ATHLETES = "Equestrian"
# Proprietà di Athletes create da Claude l'8/12/2026 su richiesta di Gualtiero (scheda 72)
COL_ID = "ID FEI"                                                          # text, solo se vuota
COL_PTS = " 🔢 TOT PTS"            # punti di Athletes (formula; il nome inizia con uno spazio): solo lettura, per la pagina
COL_ELO = {"Dressage": "ELO Dressage", "Eventing": "ELO Eventing", "Jumping": "ELO Jumping"}  # number
SCRIVIBILI_SEMPRE = set(COL_ELO.values())
SCRIVIBILI_SE_VUOTI = {COL_ID}

DISCIPLINE = ("Dressage", "Eventing", "Jumping")
TIPI = ("Individuale", "Squadra")
# Disciplina di Athletes -> (disciplina, "X"): l'equitazione non ha il genere (uomini e donne insieme)
DISC_ATHLETES = {f"{d} Individual": (d, "X") for d in DISCIPLINE}

# --- regole di calcolo (decise da Gualtiero l'8/12/2026; proposte di Claude segnate con «P») ---
ELO_PARTENZA = 1500
COEFF_GARA = {"Giochi Olimpici": 1.4, "Campionati del Mondo": 1.3, "Finale Coppa del Mondo": 1.2,
              "Rolex Grand Slam": 1.15, "CCI5*-L": 1.1, "Finale Nations Cup": 1.1,
              "Campionati Europei": 1.05, "Nations Cup": 1.0, "Coppa del Mondo": 1.0, "Grand Prix 5*": 0.95}
STATI_ESCLUSI = {"DNS", "DSQ"}                         # non partiti e squalificati: fuori dalla classifica
STATI_IN_FONDO = {"EL", "RT", "RET", "WD", "NC"}       # eliminati e ritirati: a pari merito dopo i classificati
K_BASE = 128                   # scelto con la Solo prova dell'8/12/2026 (K 96: Brier 0,2145; K 128: 0,2131)
MOLT_NUOVO = 1.5               # P: K × 1,5 nelle prime 3 prove
PRIME_PROVE = 3
RIPARTO = "nessuno"            # dalla 0.2 regola pura (ogni prova pesa per intero); "radice" = K × 1/√n, "diviso" = K × 1/n
UNA_PER_CAVALIERE = True       # P: più cavalli nella stessa prova = un solo risultato (il migliore)
SOGLIE = {"Individuale": (3, 6), "Squadra": (1, 3)}    # prove per "provvisorio" e per "stabile"
MESI_SENZA_EFFETTO = 6
CALO = 0.02
DATA_VERIFICA = "2026-01-01"   # da qui si misura la bontà delle previsioni (il 2025 serve a "scaldare" l'ELO)
MESI_FORZA = 18                # P: forza della squadra con i cavalieri che hanno gareggiato negli ultimi 18 mesi

# Codici a 3 lettere ISO che qualche cronometrista usa al posto dei codici CIO (es. Badminton «CHE»)
ISO_CIO = {"CHE": "SUI", "DEU": "GER", "NLD": "NED", "PRT": "POR", "DNK": "DEN", "HRV": "CRO", "GRC": "GRE",
           "LVA": "LAT", "SVN": "SLO", "BGR": "BUL", "IRN": "IRI", "MYS": "MAS", "ZAF": "RSA", "URY": "URU",
           "CHL": "CHI", "PRY": "PAR", "SAU": "KSA", "ARE": "UAE", "KWT": "KUW", "PHL": "PHI", "IDN": "INA",
           "VNM": "VIE", "SGP": "SGP", "TWN": "TPE", "MNG": "MGL", "LBN": "LBN", "GTM": "GUA", "SLV": "ESA"}
TITOLI = {"DR", "JR", "SR", "MR", "MRS", "MS", "SIR", "LADY", "LORD", "HRH", "HH", "SHEIKH"}
TRASCRIZIONI = {"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH"}

PAUSA_NOTION = 0.35
LIMITE_NOTION = 10000
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 165)

FILE_DATI = CARTELLA / "equestrian-dati.json"            # letto dalle due pagine
FILE_RAW = CARTELLA / "equestrian_raw.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_equestrian.txt"
CSV_ABBINATI = CARTELLA / "equestrian_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "equestrian_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "equestrian_elo_incerti.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_equestrian.txt."""
    print(testo, flush=True)
    _righe_log.append(str(testo))


def minuti():
    return (time.monotonic() - AVVIO) / 60


# ====================================================================== NOTION (come gli altri script ELO)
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
    if t == "url":                           # es. «Fonte» del db Agente Equestrian (0.3)
        return p["url"] or ""
    if t == "multi_select":
        return [x["name"] for x in p["multi_select"]]
    if t == "date":
        return ((p["date"] or {}).get("start") or "")[:10]
    if t == "formula":                       # es. « 🔢 TOT PTS» di Athletes
        f = p.get("formula") or {}
        return f.get(f.get("type"))
    return None


def numero(x):
    """Una formula di Notion può dare un numero o un testo («12,5»): qui diventa sempre un numero (o None)."""
    if isinstance(x, (int, float)) and not isinstance(x, bool):
        return x
    try:
        return float(str(x).replace(",", ".").strip())
    except (TypeError, ValueError):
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
    """Righe del db Agente Equestrian, lette un Cronometrista e una Disciplina alla volta (limite 10.000)."""
    props = schema(DS_EQUESTRIAN)
    mancanti = [c for c in COL_E.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "🐎 Agente Equestrian" non trovo le colonne: {", ".join(mancanti)}')
    righe, conteggi = [], []
    for crono in CRONOMETRISTI:
        for disc in DISCIPLINE:
            filtro = {"and": [{"property": COL_E["crono"], "select": {"equals": crono}},
                              {"property": COL_E["disciplina"], "select": {"equals": disc}}]}
            pagine = interroga(DS_EQUESTRIAN, filtro, f"{crono} {disc}")
            conteggi.append(len(pagine))
            for pg in pagine:
                p = pg["properties"]
                righe.append({k: valore(p.get(c)) for k, c in COL_E.items()})
    log(f"Lettura del db Agente Equestrian: {sum(conteggi)} righe in {len(conteggi)} ricerche "
        f"(la più grande: {max(conteggi or [0])})")
    return righe


def leggi_athletes():
    """Pagine di equitazione del db Athletes (Sport = Equestrian) e proprietà nuove presenti."""
    props = schema(DS_ATHLETES)
    mancanti = [c for c in COL_A.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db Athletes non trovo le colonne: {", ".join(mancanti)}')
    presenti = [c for c in [COL_ID] + list(COL_ELO.values()) if c in props]
    # bandiere dalle opzioni del select NOC ("🇮🇹ITA" -> {"ITA": "🇮🇹"})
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
                       # solo lettura, per la pagina: punti totali (formula) ed età
                       "pts": numero(valore(p.get(COL_PTS))), "dob": valore(p.get("DOB")) or ""})
    return atleti, presenti, bandiere


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID FEI" quando la cella contiene già qualcosa."""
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


# ====================================================================== NOMI (come tiro, vela, arrampicata)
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


def parole_pulite(nome):
    """Come parole_nome, ma senza titoli («Dr.», «Jr.») e iniziali puntate («Emma T V THOMAS» = «Emma THOMAS»)."""
    return tuple(p for p in parole_nome(nome) if len(p) > 1 and p not in TITOLI) or parole_nome(nome)


def codice_noc(valore_noc):
    """'🇮🇹ITA' -> 'ITA'; codici ISO dei cronometristi -> codici CIO ('CHE' -> 'SUI')."""
    m = re.search(r"([A-Z]{2,3})$", (valore_noc or "").strip().upper())
    codice = m.group(1) if m else ""
    return ISO_CIO.get(codice, codice)


def noc_compatibili(noc_a, noc_b):
    """Stesso NOC, NOC vuoto, oppure cavaliere neutrale (AIN) che in Athletes è RUS o BLR."""
    return (not noc_a or not noc_b or noc_a == noc_b
            or (noc_a == "AIN" and noc_b in ("RUS", "BLR")) or (noc_b == "AIN" and noc_a in ("RUS", "BLR")))


# ====================================================================== DATI
def prepara_righe(grezze):
    """Controlla le righe lette. Restituisce (righe utili, scarti per motivo)."""
    righe, scarti = [], Counter()
    for r in grezze:
        if r.get("disciplina") not in DISCIPLINE or r.get("tipo") not in TIPI:
            scarti["Disciplina o Tipo sconosciuti"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        elif not (r.get("cavaliere") or "").strip():
            scarti["Cavaliere vuoto"] += 1
        else:
            pos = r.get("pos")
            righe.append({**r, "noc": codice_noc(r.get("noc")), "id": (r.get("id") or "").strip(),
                          "cavaliere": " ".join((r.get("cavaliere") or "").split()),
                          "cavallo": " ".join((r.get("cavallo") or "").split()),
                          "stato": (r.get("stato") or "").strip().upper(),
                          "pos": int(pos) if isinstance(pos, (int, float)) else None,
                          # una classifica = stesso Torneo (con l'anno), stessa Fonte, stesso Tipo e stessa Prova (0.3)
                          "chiave_cl": f"{r.get('torneo') or ''}|{r.get('fonte') or ''}|{r['tipo']}|{r.get('prova') or ''}"})
    return righe, scarti


# Nazioni scritte per esteso nelle classifiche a squadre (se manca il NOC)
NAZIONI = {"GERMANY": "GER", "GREAT BRITAIN": "GBR", "UNITED STATES OF AMERICA": "USA", "UNITED STATES": "USA",
           "IRELAND": "IRL", "FRANCE": "FRA", "BELGIUM": "BEL", "NETHERLANDS": "NED", "SWEDEN": "SWE",
           "SWITZERLAND": "SUI", "ITALY": "ITA", "SPAIN": "ESP", "BRAZIL": "BRA", "NEW ZEALAND": "NZL",
           "AUSTRALIA": "AUS", "DENMARK": "DEN", "AUSTRIA": "AUT", "JAPAN": "JPN", "CANADA": "CAN",
           "PORTUGAL": "POR", "POLAND": "POL", "FINLAND": "FIN", "CZECH REPUBLIC": "CZE", "THAILAND": "THA",
           "MEXICO": "MEX", "NORWAY": "NOR", "SAUDI ARABIA": "KSA", "EGYPT": "EGY", "ISRAEL": "ISR"}


def riconosci_persone(righe):
    """Assegna a ogni riga la chiave del concorrente.
      - squadre: 'T:<NOC>' (la nazione);
      - individuale: 'ID:<ID FEI>' se c'è; altrimenti il nome (pulito) + NOC, che diventa l'ID FEI quando
        un solo cavaliere con quell'ID ha lo stesso nome (o quasi) e un NOC compatibile; i nomi quasi uguali
        con lo stesso NOC (es. «Ros CANTER» e «Rosalind Canter») diventano la stessa persona.
    Restituisce il numero di nomi ricondotti a un ID FEI e di nomi uniti tra loro."""
    for r in righe:
        if r["tipo"] == "Squadra":
            nome_sq = senza_accenti(r["cavaliere"]).strip().upper()
            # NOC: dalla colonna; se manca, dal nome della squadra («Great Britain» → GBR; «Gbr» → GBR)
            noc = r["noc"] or NAZIONI.get(nome_sq, "") or (nome_sq if re.fullmatch(r"[A-Z]{3}", nome_sq) else "")
            noc = ISO_CIO.get(noc, noc)
            r["chiave"] = f"T:{noc or r['cavaliere'].upper()}"
            r["noc"] = noc
    individuali = [r for r in righe if r["tipo"] == "Individuale"]
    # 1. cavalieri con ID FEI: nomi conosciuti per ogni ID
    con_id = defaultdict(lambda: {"nomi": set(), "noc": Counter()})
    for r in individuali:
        if r["id"]:
            con_id[r["id"]]["nomi"].add(parole_pulite(r["cavaliere"]))
            con_id[r["id"]]["noc"][r["noc"]] += 1
    per_nome = defaultdict(set)
    for i, x in con_id.items():
        for n in x["nomi"]:
            per_nome[n].add(i)
    # 2. righe senza ID: provo a ricondurle a un ID
    ricondotti, uniti = 0, 0
    senza = defaultdict(list)                    # (NOC, nome pulito) -> righe
    for r in individuali:
        if r["id"]:
            r["chiave"] = f"ID:{r['id']}"
        else:
            senza[(r["noc"], parole_pulite(r["cavaliere"]))].append(r)
    for (noc, nome), rr in senza.items():
        candidati = {i for i in per_nome.get(nome, set()) if noc_compatibili(noc, con_id[i]["noc"].most_common(1)[0][0])}
        if not candidati:
            candidati = {i for i, x in con_id.items()
                         if noc_compatibili(noc, x["noc"].most_common(1)[0][0])
                         and any(nomi_simili(nome, n) for n in x["nomi"])}
        if len(candidati) == 1:
            i = candidati.pop()
            for r in rr:
                r["chiave"] = f"ID:{i}"
            ricondotti += 1
        else:
            for r in rr:
                r["chiave"] = f"N:{noc}:{' '.join(nome)}"
    # 3. nomi senza ID quasi uguali, stesso NOC -> una persona sola (vince la forma più usata)
    per_noc = defaultdict(Counter)
    for r in individuali:
        if r["chiave"].startswith("N:"):
            per_noc[r["noc"]][r["chiave"]] += 1
    mappa = {}
    for noc, chiavi in per_noc.items():
        ordinate = [c for c, _ in chiavi.most_common()]
        for i, c in enumerate(ordinate):
            if c in mappa:
                continue
            nome_c = tuple(c.split(":", 2)[2].split())
            for d in ordinate[i + 1:]:
                if d not in mappa and nomi_simili(nome_c, tuple(d.split(":", 2)[2].split())):
                    mappa[d] = c
                    uniti += 1
    for r in individuali:
        r["chiave"] = mappa.get(r["chiave"], r["chiave"])
    return ricondotti, uniti


def costruisci_classifiche(righe):
    """Una classifica per prova (stesso Torneo, Fonte, Tipo e Prova), con i concorrenti in ordine.
    Ogni voce: chiave, posizione per l'ELO, stato, nome, NOC, ID, cavallo. Dentro una classifica un
    cavaliere con più cavalli resta una voce per cavallo in "tutte" (per le pagine) e una sola voce
    (la migliore) in "elo" (proposta a)."""
    gruppi = defaultdict(list)
    for r in righe:
        gruppi[r["chiave_cl"]].append(r)
    classifiche, scartate = [], Counter()
    for chiave_cl, rr in gruppi.items():
        valide = [r for r in rr if r["stato"] not in STATI_ESCLUSI]
        classificati = [r for r in valide if r["pos"] is not None]
        if len(classificati) < 2:
            scartate["meno di 2 classificati"] += 1
            continue
        fondo = max(r["pos"] for r in classificati) + 1
        voci = []
        for r in valide:
            if r["pos"] is not None:
                p = r["pos"]
            elif r["stato"] in STATI_IN_FONDO or not r["stato"]:
                p = fondo
            else:
                continue
            voci.append({"chiave": r["chiave"], "pos": p, "stato": "" if r["pos"] is not None else r["stato"],
                         "nome": r["cavaliere"], "noc": r["noc"], "id": r["id"], "cavallo": r["cavallo"],
                         "punteggio": r.get("punteggio") or "", "componenti": r.get("componenti") or ""})
        voci.sort(key=lambda v: (v["pos"], v["nome"]))
        migliori = {}
        for v in voci:
            if v["chiave"] not in migliori:
                migliori[v["chiave"]] = v
        r0 = rr[0]
        classifiche.append({"id": chiave_cl, "torneo": r0.get("torneo") or "", "livello": r0["livello"],
                            "disciplina": r0["disciplina"], "tipo": r0["tipo"], "prova": r0.get("prova") or "",
                            "data": max(r["data"] for r in rr), "fonte": r0.get("fonte") or "",
                            "crono": r0.get("crono") or "", "tutte": voci,
                            "elo": list(migliori.values()), "elo_tutti": voci,
                            "esclusi": sum(1 for r in rr if r["stato"] in STATI_ESCLUSI)})
    # ordine: data, torneo, numero della prova ("D1" < "D2" < "D11")
    def ordine(c):
        numeri = [int(x) for x in re.findall(r"\d+", c["prova"].split("·")[0])] or [0]
        return (c["data"], c["torneo"], c["disciplina"], c["tipo"], numeri, c["prova"])
    classifiche.sort(key=ordine)
    # riparto: quante prove ha ogni torneo nella stessa disciplina e tipo
    quante = Counter((c["torneo"], c["disciplina"], c["tipo"]) for c in classifiche)
    for c in classifiche:
        c["n_torneo"] = quante[(c["torneo"], c["disciplina"], c["tipo"])]
    return classifiche, scartate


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


def nuova_scheda(chiave, disciplina, tipo):
    return {"chiave": chiave, "disciplina": disciplina, "tipo": tipo, "rating": float(ELO_PARTENZA),
            "n": 0, "tornei": set(), "ultima": None, "storico": [], "max": float(ELO_PARTENZA),
            "miglior_pos": None, "vittorie": 0, "podi": 0, "nome": "", "noc": "", "id": ""}


def atteso(ra, rb):
    return 1 / (1 + 10 ** ((rb - ra) / 400))


def livello_di(n, tipo):
    s = SOGLIE[tipo]
    return "nascosto" if n < s[0] else "provvisorio" if n < s[1] else "stabile"


def calcola(classifiche, oggi, k_base=K_BASE, usa_coeff=True, molt_nuovo=MOLT_NUOVO, riparto=RIPARTO,
            una_per_cavaliere=UNA_PER_CAVALIERE, verifica_da=None, registra=False):
    """ELO classifica dopo classifica. Con registra=True salva in ogni classifica l'ELO a inizio prova."""
    E = {}
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}
    for cl in classifiche:
        coeff = COEFF_GARA[cl["livello"]] if usa_coeff else 1.0
        fattore = {"nessuno": 1.0, "radice": 1 / math.sqrt(cl["n_torneo"]),
                   "diviso": 1 / cl["n_torneo"]}[riparto]
        voci = cl["elo"] if una_per_cavaliere else cl["elo_tutti"]
        schede = []
        for v in voci:
            k = (cl["disciplina"], cl["tipo"], v["chiave"])
            e = E.setdefault(k, nuova_scheda(k, cl["disciplina"], cl["tipo"]))
            e["rating"] = con_inattivita(e["rating"], e["ultima"], cl["data"])
            schede.append((e, v))
        if registra:
            cl["prima"] = {v["chiave"]: (round(e["rating"]), livello_di(e["n"], cl["tipo"])) for e, v in schede}
        N = len(schede)
        R = [e["rating"] for e, _ in schede]                   # rating PRIMA della prova
        P = [v["pos"] for _, v in schede]
        if verifica_da and cl["data"] >= verifica_da and cl["tipo"] == "Individuale":
            soglia = SOGLIE["Individuale"][0]
            for i in range(N):
                if schede[i][0]["n"] < soglia:
                    continue
                for j in range(i + 1, N):
                    if schede[j][0]["n"] < soglia or P[i] == P[j] or schede[i][0] is schede[j][0]:
                        continue
                    a_, c_ = (i, j) if P[i] < P[j] else (j, i)          # a_ = arrivato davanti
                    p = atteso(R[a_], R[c_])
                    prev["n"] += 1
                    prev["giuste"] += 1 if p > 0.5 else (0.5 if p == 0.5 else 0)
                    prev["brier"] += (1 - p) ** 2
                    prev["logloss"] += -math.log(max(p, 1e-9))
        delta = defaultdict(float)
        for i in range(N):
            somma = 0.0
            for j in range(N):
                if i != j and schede[i][0] is not schede[j][0]:
                    s = 1.0 if P[i] < P[j] else (0.5 if P[i] == P[j] else 0.0)
                    somma += s - atteso(R[i], R[j])
            k = k_base * coeff * fattore * (molt_nuovo if schede[i][0]["n"] < PRIME_PROVE else 1.0)
            delta[id(schede[i][0])] += k / max(N - 1, 1) * somma
        viste = set()
        for e, v in schede:
            if id(e) in viste:
                continue                    # variante "tutti i cavalli": il cavaliere si aggiorna una volta
            viste.add(id(e))
            nuovo = e["rating"] + delta[id(e)]
            e["rating"] = nuovo
            e["max"] = max(e["max"], nuovo)
            e["n"] += 1
            e["tornei"].add(cl["torneo"])
            e["ultima"] = cl["data"]
            pos = min(x["pos"] for x in voci if x["chiave"] == v["chiave"])
            classificato = any(x["chiave"] == v["chiave"] and not x["stato"] for x in voci)
            if classificato:
                e["miglior_pos"] = pos if e["miglior_pos"] is None else min(e["miglior_pos"], pos)
                e["vittorie"] += 1 if pos == 1 else 0
                e["podi"] += 1 if pos <= 3 else 0
            e["nome"], e["noc"], e["id"] = v["nome"], v["noc"] or e["noc"], v["id"] or e["id"]
            if v["chiave"].startswith("T:") and e["noc"]:
                e["nome"] = e["noc"]          # squadra: si chiama col suo NOC (es. «GBR», non «GREAT BRITAIN»)
            e["storico"].append([cl["data"], round(nuovo), cl["id"]])
    for e in E.values():
        e["elo"] = con_inattivita(e["rating"], e["ultima"], oggi.isoformat())
        e["livello"] = livello_di(e["n"], e["tipo"])
    return E, prev


def testo_previsioni(prev):
    if not prev["n"]:
        return "nessun confronto da valutare"
    return (f"{prev['n']} confronti · vince il favorito {100 * prev['giuste'] / prev['n']:.1f}% · "
            f"Brier {prev['brier'] / prev['n']:.4f} · log-loss {prev['logloss'] / prev['n']:.4f}")


def forza_squadre(E, oggi):
    """P: forza della squadra = media dei 3 migliori ELO individuali MOSTRATI della nazione nella disciplina,
    tra i cavalieri che hanno gareggiato negli ultimi MESI_FORZA mesi."""
    limite = (oggi - dt.timedelta(days=round(MESI_FORZA * 30.44))).isoformat()
    per = defaultdict(list)
    for (disc, tipo, _), e in E.items():
        if tipo == "Individuale" and e["livello"] != "nascosto" and e["noc"] and (e["ultima"] or "") >= limite:
            per[(disc, e["noc"])].append(e)
    forza = {}
    for (disc, noc), lista in per.items():
        lista.sort(key=lambda e: -e["elo"])
        if len(lista) >= 3:
            forza[(disc, noc)] = (sum(e["elo"] for e in lista[:3]) / 3, [e["chiave"] for e in lista[:3]])
    return forza


# ====================================================================== ABBINAMENTO CON ATHLETES
def persone_da_elo(E):
    """Una voce per cavaliere (solo individuale), con le sue discipline."""
    P = {}
    for (disc, tipo, chiave), e in E.items():
        if tipo != "Individuale":
            continue
        s = P.setdefault(chiave, {"chiave": chiave, "disc": {}, "genere": "X", "nomi": Counter(),
                                  "noc": e["noc"], "id": ""})
        s["disc"][disc] = e
        s["nomi"][e["nome"]] += e["n"]
        s["id"] = s["id"] or e["id"]
        if (e["ultima"] or "") >= max((x["ultima"] or "") for x in s["disc"].values()):
            s["noc"] = e["noc"] or s["noc"]
    for c, s in P.items():
        s["nome"] = s["nomi"].most_common(1)[0][0]
        if c.startswith("T:") and s["noc"]:      # squadra: si chiama col suo NOC (es. «GBR», non «Gbr»)
            s["nome"] = s["noc"]
    return P


def abbina(P, athletes):
    """Divide gli atleti in abbinati / da creare / incerti (regole di tiro, taekwondo e arrampicata):
      1. pagina con lo stesso ID FEI -> abbinato;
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
            esiti[chiave] = ({"esito": "abbinato", "page": righe[0]["page"], "motivo": "ID FEI", "candidati": righe}
                             if len(righe) == 1 else
                             {"esito": "incerto", "page": None, "candidati": righe,
                              "motivo": f"ID FEI presente in {len(righe)} pagine di Athletes"})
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
                                motivo=f"{len(chiavi)} atleti FEI abbinati alla stessa pagina")
    prese = {e["page"] for e in esiti.values() if e["esito"] == "abbinato"}
    for e in esiti.values():
        if e["esito"] == "incerto" and not e["motivo"].startswith("ID FEI"):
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


def stampa_classifiche(E, forza, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICA ELO DI PROVA (primi {quanti} per disciplina, solo ELO mostrati; più gli italiani)")
    log("=" * 78)
    for disc in DISCIPLINE:
        for tipo in TIPI:
            tutte = [e for e in E.values() if e["disciplina"] == disc and e["tipo"] == tipo]
            if not tutte:
                continue
            lista = sorted((e for e in tutte if e["livello"] != "nascosto"), key=lambda e: -e["elo"])
            log(f"\n{disc} · {tipo}  ({len(lista)} con ELO mostrato su {len(tutte)})")
            for i, e in enumerate(lista, 1):
                ita = e["noc"] == "ITA"
                if i <= quanti or ita:
                    segno = "  ← Italia" if ita and i > quanti else ""
                    log(f"  {i:>3}. {e['nome'][:38]:<38} {e['noc']:<4} {e['elo']:7.0f}  {e['n']:>3} prove, "
                        f"migliore {e['miglior_pos'] or '-'}°, vittorie {e['vittorie']}, podi {e['podi']}{tag(e)}{segno}")
        lista = sorted(((noc, v[0]) for (d, noc), v in forza.items() if d == disc), key=lambda x: -x[1])
        if lista:
            log(f"\n{disc} · forza della squadra (media dei 3 migliori ELO individuali): "
                + " · ".join(f"{i}. {noc} {v:.0f}" for i, (noc, v) in enumerate(lista[:8], 1))
                + next((f" · … {i}. ITA {v:.0f}" for i, (noc, v) in enumerate(lista, 1) if noc == "ITA" and i > 8), ""))


def salva_elenchi(P, esiti, per_page):
    def base(c):
        s = P[c]
        elo = " · ".join(f"{d} {round(e['elo'])} ({e['n']}, {e['livello']})" for d, e in sorted(s["disc"].items()))
        return [s["nome"], s["noc"], s["id"], elo]
    intest = ["Nome nel db", "NOC", "ID FEI", "ELO (prove, livello)"]
    peso = lambda c: (-sum(e["n"] for e in P[c]["disc"].values()), P[c]["nome"])
    ab = sorted((c for c, e in esiti.items() if e["esito"] == "abbinato"), key=peso)
    dc = sorted((c for c, e in esiti.items() if e["esito"] == "da creare"), key=peso)
    inc = sorted((c for c, e in esiti.items() if e["esito"] == "incerto"), key=peso)
    scrivi_csv(CSV_ABBINATI, intest + ["Pagina Athletes", "NOC Athletes", "Come", "Link"],
               [base(c) + [per_page[esiti[c]["page"]]["nome"], per_page[esiti[c]["page"]]["noc"],
                           esiti[c]["motivo"], link(esiti[c]["page"])] for c in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes", "Disciplina da scegliere"],
               [base(c) + [nome_athletes(P[c]["nome"]), ", ".join(f"{d} Individual" for d in P[c]["disc"])]
                for c in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | disciplina | link)"],
               [base(c) + [esiti[c]["motivo"],
                           " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {'/'.join(r['disc']) or '-'} | "
                                       f"{link(r['page'])}" for r in esiti[c]["candidati"][:4])] for c in inc])
    return ab, dc, inc


def salva_dati(classifiche, E, forza, esiti, athletes, bandiere, oggi):
    """equestrian-dati.json: il file COMPATTO letto da equestrian-performance.html ed equestrian-risultati.html.

    Chiavi corte per tenerlo leggero sul telefono:
      tornei[t]  = [nome, livello, data]                                   (in ordine di data)
      prove[p]   = [torneo t, disciplina "D"/"E"/"J", tipo "I"/"S", nome della prova, data, N in classifica,
                    fonte (link), cronometrista, livello della prova]
      cavalli[h] = nome del cavallo
      atleti[a]  = {n nome, c NOC, t "I" (cavaliere) / "S" (nazione), id ID FEI,
                    d {"D"/"E"/"J": {v ELO, x massimo, l "s"/"p"/"h", n prove, nt tornei, w vittorie, pd podi,
                                     mp miglior posizione, u ultima prova, st [[prova, ELO dopo la prova], ...]}},
                    f {"D"/"E"/"J": forza della squadra} (solo nazioni), pts (« 🔢 TOT PTS» di Athletes), q (1 = Q LA28), e età}
      pz[j]      = [atleta a, prova p, posizione (null = non classificato), stato, cavallo h (-1 = nessuno),
                    punteggio, ELO a inizio prova (null se non mostrato), "s"/"p"/"h", componenti (squadre)]
    """
    codice = {"Dressage": "D", "Eventing": "E", "Jumping": "J"}
    # --- tornei
    info = {}
    for c in classifiche:
        t = info.setdefault(c["torneo"], [c["torneo"], c["livello"], c["data"]])
        t[2] = max(t[2], c["data"])
        if COEFF_GARA[c["livello"]] > COEFF_GARA[t[1]]:
            t[1] = c["livello"]                  # livello più alto del torneo
    ordine_t = sorted(info, key=lambda t: (info[t][2], t))
    idx_t = {t: i for i, t in enumerate(ordine_t)}
    idx_p = {c["id"]: i for i, c in enumerate(classifiche)}
    prove = [[idx_t[c["torneo"]], codice[c["disciplina"]], c["tipo"][0], c["prova"], c["data"], len(c["elo"]),
              c["fonte"], c["crono"], c["livello"]] for c in classifiche]
    # --- concorrenti (tutti quelli presenti, anche senza ELO)
    persone = {}
    for c in classifiche:
        for v in c["tutte"]:
            p = persone.setdefault(v["chiave"], {"nomi": Counter(), "noc": v["noc"], "ultima": "", "id": "",
                                                 "t": "S" if c["tipo"] == "Squadra" else "I"})
            p["nomi"][v["nome"]] += 1
            p["id"] = p["id"] or v["id"]
            if c["data"] >= p["ultima"]:
                p["ultima"], p["noc"] = c["data"], v["noc"] or p["noc"]
    chiavi = sorted(persone)
    idx_a = {k: i for i, k in enumerate(chiavi)}
    # --- cavalli
    cavalli = sorted({v["cavallo"] for c in classifiche for v in c["tutte"] if v["cavallo"]})
    idx_h = {h: i for i, h in enumerate(cavalli)}
    livelli = {"stabile": "s", "provvisorio": "p", "nascosto": "h"}
    # --- piazzamenti (tutte le righe, anche i cavalli in più)
    pz = []
    for c in classifiche:
        for v in c["tutte"]:
            prima = c.get("prima", {}).get(v["chiave"])
            riga = [idx_a[v["chiave"]], idx_p[c["id"]], None if v["stato"] else v["pos"], v["stato"],
                    idx_h.get(v["cavallo"], -1), v["punteggio"][:40],
                    prima[0] if prima and prima[1] != "nascosto" else None, livelli[prima[1]] if prima else "h"]
            if c["tipo"] == "Squadra" and v["componenti"]:
                riga.append(v["componenti"][:400])
            pz.append(riga)
    # --- dati di Athletes (solo per gli abbinati)
    per_page = {a["page"]: a for a in athletes}

    def eta(dob):
        try:
            d = dt.date.fromisoformat(dob[:10])
        except (TypeError, ValueError):
            return None
        return oggi.year - d.year - ((oggi.month, oggi.day) < (d.month, d.day))
    voci = []
    for k in chiavi:
        p = persone[k]
        v = {"n": p["noc"] if p["t"] == "S" and p["noc"] else p["nomi"].most_common(1)[0][0],   # squadra = NOC
             "c": p["noc"], "t": p["t"], "d": {}}
        if p["id"]:
            v["id"] = p["id"]
        for disc in DISCIPLINE:
            e = E.get((disc, "Squadra" if p["t"] == "S" else "Individuale", k))
            if not e:
                continue
            v["d"][codice[disc]] = {"v": round(e["elo"]), "x": round(e["max"]), "l": livelli[e["livello"]],
                                    "n": e["n"], "nt": len(e["tornei"]), "w": e["vittorie"], "pd": e["podi"],
                                    "mp": e["miglior_pos"], "u": e["ultima"],
                                    "st": [[idx_p[s[2]], s[1]] for s in e["storico"]]}
        if p["t"] == "S":
            noc = p["noc"]
            f = {codice[d]: round(forza[(d, noc)][0]) for d in DISCIPLINE if (d, noc) in forza}
            if f:
                v["f"] = f
        pagina = per_page.get(esiti.get(k, {}).get("page") or "")
        if pagina:
            if isinstance(pagina.get("pts"), (int, float)):
                v["pts"] = round(pagina["pts"], 2)
            if pagina.get("pass") == "Q":
                v["q"] = 1
            if eta(pagina.get("dob")) is not None:
                v["e"] = eta(pagina.get("dob"))
        voci.append(v)
    # nazioni senza prove a squadre ma con una forza calcolata: le aggiungo, così la pagina le mostra
    nazioni = {persone[k]["noc"] for k in chiavi if persone[k]["t"] == "S"}
    for noc in sorted({noc for (_, noc) in forza} - nazioni):
        voci.append({"n": noc, "c": noc, "t": "S", "d": {},
                     "f": {codice[d]: round(forza[(d, noc)][0]) for d in DISCIPLINE if (d, noc) in forza}})
    dati = {"aggiornato": oggi.isoformat(), "versione": VERSIONE,
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "nuovi": [MOLT_NUOVO, PRIME_PROVE], "soglie": SOGLIE, "riparto": RIPARTO,
                       "una_per_cavaliere": UNA_PER_CAVALIERE, "esclusi": sorted(STATI_ESCLUSI),
                       "in_fondo": sorted(STATI_IN_FONDO), "inattivita": [MESI_SENZA_EFFETTO, CALO],
                       "forza": [3, MESI_FORZA]},
            "bandiere": bandiere, "tornei": [info[t] for t in ordine_t], "prove": prove,
            "cavalli": cavalli, "atleti": voci, "pz": pz}
    testo = json.dumps(dati, ensure_ascii=False, separators=(",", ":"))
    FILE_DATI.write_text(testo, encoding="utf-8")
    return len(voci), round(len(testo.encode("utf-8")) / 1024)


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes, presenti, bandiere}: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Equestrian {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'}"
        f" · data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        grezze, athletes = raw["righe"], raw.get("athletes", [])
        presenti, bandiere = raw.get("presenti", []), raw.get("bandiere", {})
    else:
        grezze = leggi_righe()
        athletes, presenti, bandiere = leggi_athletes()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes, "presenti": presenti,
                                        "bandiere": bandiere}, ensure_ascii=False), encoding="utf-8")
    log(f"Righe lette dal db Agente Equestrian: {len(grezze)}")
    log(f"Pagine di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}")
    nuove = [COL_ID] + list(COL_ELO.values())
    mancano = [c for c in nuove if c not in presenti]
    log("Proprietà nuove in Athletes: " + ("tutte presenti" if not mancano else
        f"mancano {', '.join(mancano)} → nel lancio vero non scrivo in Athletes finché non vengono create"))

    # 2. persone e classifiche
    righe, scarti = prepara_righe(grezze)
    log(f"Righe usate: {len(righe)} · senza Fonte: {sum(1 for r in righe if not r.get('fonte'))}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    ricondotti, uniti = riconosci_persone(righe)
    log(f"Cavalieri senza ID FEI ricondotti a un ID FEI: {ricondotti} · nomi quasi uguali uniti: {uniti}")
    classifiche, scartate = costruisci_classifiche(righe)
    log(f"\nClassifiche (prove): {len(classifiche)} · per disciplina e tipo: "
        + ", ".join(f"{d} {t} {n}" for (d, t), n in sorted(Counter((c['disciplina'], c['tipo']) for c in classifiche).items())))
    for motivo, n in scartate.most_common():
        log(f"  non usate {n}: {motivo}")
    log(f"Righe escluse dall'ELO (DNS, DSQ): {sum(c['esclusi'] for c in classifiche)} · "
        f"cavalieri con più cavalli nella stessa prova: {sum(len(c['tutte']) - len(c['elo']) for c in classifiche)} righe in più")
    piu = [c for c in classifiche if c["n_torneo"] > 1]
    if RIPARTO == "nessuno":
        log(f"Prove di tornei con più prove nella stessa disciplina (ognuna pesa per intero): {len(piu)}")
    else:
        log(f"Prove che dividono il peso con altre prove dello stesso torneo (riparto «{RIPARTO}»): {len(piu)}")

    # 3. calcolo
    E, prev = calcola(classifiche, oggi, verifica_da=DATA_VERIFICA, registra=True)
    livelli = Counter((e["disciplina"], e["tipo"], e["livello"]) for e in E.values())
    for d in DISCIPLINE:
        for t in TIPI:
            tot = sum(v for (x, y, _), v in livelli.items() if x == d and y == t)
            if tot:
                log(f"{d} {t}: con ELO {tot} · stabili {livelli[(d, t, 'stabile')]} · provvisori "
                    f"{livelli[(d, t, 'provvisorio')]} · non mostrati {livelli[(d, t, 'nascosto')]}")

    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (prove individuali dal {DATA_VERIFICA}, cavalieri con almeno "
        f"{SOGLIE['Individuale'][0]} prove alle spalle)")
    log("=" * 78)
    log(f"  scelta (K {K_BASE}, pesi di Gualtiero, riparto {RIPARTO}, un risultato per cavaliere): {testo_previsioni(prev)}")
    # varianti messe a confronto con la scelta (dalla 0.2: K 128, nessun riparto)
    varianti = [("K 64", dict(k_base=64)), ("K 96", dict(k_base=96)), ("K 160", dict(k_base=160)),
                ("K 200", dict(k_base=200)), ("senza pesi gara", dict(usa_coeff=False)),
                ("riparto radice (proposta b, era la 0.1)", dict(riparto="radice")),
                ("senza moltiplicatore nuovi", dict(molt_nuovo=1.0)),
                ("REGOLE PURE (anche tutti i cavalli)", dict(una_per_cavaliere=False))]
    for nome, opz in varianti:
        _, p = calcola(classifiche, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"    variante {nome:<38} {testo_previsioni(p)}")
    log("  (vince il favorito: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " a caso: 50%, Brier 0,25, log-loss 0,693)")

    forza = forza_squadre(E, oggi)
    stampa_classifiche(E, forza)

    # 4. abbinamento con Athletes
    P = persone_da_elo(E)
    esiti = abbina(P, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(P, esiti, per_page)
    mostrato = lambda c: any(e["livello"] != "nascosto" for e in P[c]["disc"].values())
    log("\n" + "=" * 78)
    log(f"ABBINAMENTO CON IL DB ATHLETES (Sport = {SPORT_ATHLETES})")
    log("=" * 78)
    log(f"Cavalieri: {len(P)} · in più discipline: {sum(1 for s in P.values() if len(s['disc']) > 1)}")
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[c]['motivo'] for c in ab))}); con ELO mostrato: "
        f"{sum(1 for c in ab if mostrato(c))}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for c in dc if mostrato(c))}")
    log(f"Incerti (da controllare a mano): {len(inc)}")
    ita_dc = [c for c in dc if P[c]["noc"] == "ITA" and mostrato(c)]
    if ita_dc:
        log("Italiani con ELO mostrato senza riga in Athletes: " + ", ".join(P[c]["nome"] for c in ita_dc[:30]))

    # 5. dati delle pagine
    n_voci, kb = salva_dati(classifiche, E, forza, esiti, athletes, bandiere, oggi)
    log(f"\nequestrian-dati.json: {n_voci} concorrenti, {kb} KB")

    # 6. scrittura in Athletes (solo lancio vero e solo se le proprietà esistono)
    if solo_prova:
        log("\nSOLO PROVA: nessuna scrittura in Athletes.")
    elif mancano:
        log(f"\nIn Athletes mancano {', '.join(mancano)}: non scrivo nulla in Athletes (le pagine si aggiornano lo stesso).")
    else:
        scritte, errori = 0, 0
        for c in ab:
            if minuti() > TEMPO_MAX_MINUTI:
                log("Tempo quasi finito: mi fermo (il prossimo lancio completa).")
                break
            pagina = per_page[esiti[c]["page"]]
            nuovi = {COL_ELO[d]: round(e["elo"]) for d, e in P[c]["disc"].items()
                     if e["livello"] != "nascosto" and pagina["elo"].get(d) != round(e["elo"])}
            if P[c]["id"] and not pagina["id"]:
                nuovi[COL_ID] = P[c]["id"]
            if not nuovi:
                continue
            try:
                if aggiorna_riga(pagina, nuovi):
                    scritte += 1
                    time.sleep(PAUSA_NOTION)
            except RuntimeError as errore:
                errori += 1
                log(f"  ERRORE su {pagina['nome']}: {errore}")
        log(f"\nAthletes: pagine aggiornate {scritte}, errori {errori}")

    log(f"\nFatto in {minuti():.1f} minuti.")
    FILE_RAPPORTO.write_text("\n".join(_righe_log) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
