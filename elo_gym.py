#!/usr/bin/env python3
"""ELO Gym Artistic (ginnastica artistica, scheda 90 §10) – repo map-q-la28 · versione 0.2 del 25/12/2026

Novità della versione 0.2 (dopo la prima Solo prova): in Athletes riconosce anche i nomi scritti attaccati o
staccati («MC CLENAGHAN Rhys» = «Rhys MCLENAGHAN», «HWANG Seohyun» = «HWANG Seo-hyun»), solo con lo stesso NOC; e un nome
di 3 lettere non vale più come inizio di un altro («LIU Yan» non è «LIU Yang»).
Le regole dell'ELO non cambiano.

Che cosa fa
-----------
1. Legge da Notion le righe del db "Agente Gym Artistic" (una riga per ginnasta, o squadra, per prova e gara).
2. Per ogni gara e ogni prova costruisce UNA classifica, nell'ordine della colonna "Posizione".
3. Calcola l'ELO con il metodo del tiro, del trampolino e dei tuffi (schede 60, 81 e 89):
     - un ELO separato per OGNI attrezzo e uno per il concorso generale (AA), uomini e donne;
       a parte, un ELO delle squadre nazionali; partenza 1500;
     - i Junior hanno un ELO tutto loro: i Mondiali Juniores non toccano gli ELO dei Senior;
     - ogni classifica = confronti a coppie: chi è davanti "batte" chi è dietro;
     - variazione = K / (N − 1) × somma di (risultato − atteso) contro gli altri N − 1, con K = K base ×
       peso della gara (vedi COEFF_GARA);
     - tutti i rating di una classifica si aggiornano INSIEME, partendo dai valori di prima della gara;
     - nuovi: K × 1,5 nelle prime 3 gare di quella prova;
     - inattività: 6 mesi interi senza effetto, poi −2% al mese della distanza da 1500.
4. Misura quanto bene l'ELO prevede l'ordine delle classifiche e confronta diversi valori di K e dei pesi.
5. Abbina ogni ginnasta Senior a una pagina di Athletes (Sport = Gym Artistic):
   ABBINATI / DA CREARE / INCERTI. Lo script NON crea pagine.
6. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV e json.
7. Nel lancio vero scrive in Athletes, SOLO per gli abbinati:
     - una colonna ELO per prova (vedi COL_ELO), solo dove l'ELO è mostrato (da 3 gare in quella prova);
     - "ID FIG", solo dove è vuoto;
   e salva gym-elo.json, che servirà alle pagine HTML. Squadre e Junior restano solo nel json.

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da quelle di COL_ELO e da "ID FIG".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_gym.py       Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_gym.py      lancio vero
  python elo_gym.py --da-raw gym_raw.json                collaudo con dati salvati (non tocca Notion)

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
VERSIONE = "0.2"
NOTION_VERSION = "2025-09-03"   # stessa versione degli altri script ELO del repo map-q-la28
DS_GYM = "43ff48c9-aad9-8194-ab74-000bb6b50034"         # data source del db "Agente Gym Artistic"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"    # data source del db Athletes
NOMI_DB = {DS_GYM: "Agente Gym Artistic", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Gym Artistic (scheda 90 §7.1)
COL_T = {"uid": "ID univoco", "nome": "Ginnasta", "noc": "NOC", "id": "ID FIG", "gender": "Gender",
         "fascia": "Fascia", "spec": "Specialità", "pos": "Posizione", "fase": "Fase raggiunta",
         "torneo": "Torneo", "livello": "Livello", "data": "Data"}
# Nomi ESATTI delle proprietà di Athletes che lo script legge
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina", "id": "ID FIG"}
SPORT_ATHLETES = "Gym Artistic"

# Specialità del db (= Disciplina di Athletes) -> (sigla, nome italiano)
PROVE = {
    "Men's All-Around": ("AA", "Concorso generale uomini"), "Men's Floor": ("FX", "Corpo libero uomini"),
    "Men's Pommel Horse": ("PH", "Cavallo con maniglie"), "Men's Still Rings": ("SR", "Anelli"),
    "Men's Vault": ("VT", "Volteggio uomini"), "Men's Parallel Bars": ("PB", "Parallele"),
    "Men's Horizontal Bar": ("HB", "Sbarra"), "MAG Team": ("TEAM", "Squadre uomini"),
    "Women's All-Around": ("AA", "Concorso generale donne"), "Women's Vault": ("VT", "Volteggio donne"),
    "Women's Uneven Bars": ("UB", "Parallele asimmetriche"), "Women's Beam": ("BB", "Trave"),
    "Women's Floor": ("FX", "Corpo libero donne"), "WAG Team": ("TEAM", "Squadre donne"),
}
GENERE_DI = {s: "Men" if s.startswith(("Men", "MAG")) else "Women" for s in PROVE}

# Colonne ELO di Athletes, una per sigla (uomini e donne usano la stessa: una pagina ha un solo genere).
# Create in Athletes il 25/12/2026 con il permesso di Gualtiero. Senza, il lancio vero si ferma.
COL_ELO = {"AA": "ELO Gym AA", "FX": "ELO Gym FX", "PH": "ELO Gym PH", "SR": "ELO Gym SR", "VT": "ELO Gym VT",
           "PB": "ELO Gym PB", "HB": "ELO Gym HB", "UB": "ELO Gym UB", "BB": "ELO Gym BB"}
SCRIVIBILI_SEMPRE = set(COL_ELO.values())    # valori calcolati, appartengono allo script
SCRIVIBILI_SE_VUOTI = {COL_A["id"]}          # solo se la cella è vuota

# --- regole di calcolo (scheda 90 §10) ---
ELO_PARTENZA = 1500
K_BASE = 160                  # scheda 90 §10.2
COEFF_GARA = {"Giochi Olimpici": 1.5, "Campionati del Mondo": 1.25, "Coppa del Mondo": 1.0,
              "World Challenge Cup": 0.8, "Campionati continentali": 0.9, "Giochi multisport": 0.9,
              "Campionati regionali": 0.4, "Mondiali Juniores": 1.0, "Tornei internazionali": 0.6}
# Giochi multisport di una sola area, con pochi ginnasti: si riconoscono dal nome
COEFF_GIOCHI_REGIONALI = 0.4
GIOCHI_REGIONALI = re.compile(r"suramericanos|sudamericanos|south american games|bolivarianos|small states|"
                              r"central american and caribbean|centroamericano", re.I)
MOLT_NUOVO = 1.5              # K × 1,5 ...
PRIME_GARE = 3                # ... nelle prime 3 gare di un ginnasta in quella prova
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

FILE_JSON = CARTELLA / "gym-elo.json"
FILE_RAW = CARTELLA / "gym_raw.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_gym.txt"
CSV_ABBINATI = CARTELLA / "gym_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "gym_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "gym_elo_incerti.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_gym.txt."""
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
    """Righe del db Agente Gym Artistic: una Specialità alla volta (sono più di 10.000 in tutto) e DUE volte in
    due ordini diversi, perché Notion a volte nasconde qualche riga e quali dipende dall'ordine (README, regola 12)."""
    props = schema(DS_GYM)
    mancanti = [c for c in COL_T.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "Agente Gym Artistic" non trovo le colonne: {", ".join(mancanti)}')
    pagine = {}
    for spec in PROVE:
        filtro = {"property": COL_T["spec"], "select": {"equals": spec}}
        for ordine in ({"property": COL_T["uid"], "direction": "ascending"},
                       {"timestamp": "created_time", "direction": "ascending"}):
            for pg in interroga(DS_GYM, filtro, f"Agente Gym Artistic, {spec}", ordine):
                pagine[pg["id"]] = {k: valore(pg["properties"].get(c)) for k, c in COL_T.items()}
    return list(pagine.values())


def leggi_athletes():
    """Pagine dell'artistica del db Athletes. Restituisce (pagine, colonne ELO che mancano)."""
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
                       "id": (valore(p.get(COL_A["id"])) or "").strip(),
                       "elo": {s: valore(p.get(c)) for s, c in COL_ELO.items()},
                       "pass": valore(p.get("🎟️Pass LA28")) or ""})     # solo lettura
    return atleti, [c for c in COL_ELO.values() if props.get(c, {}).get("type") != "number"]


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes rispettando la regola fondamentale.
    Rifiuta qualsiasi colonna non ammessa e salta "ID FIG" quando la cella contiene già qualcosa."""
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


# ====================================================================== NOMI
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
    """'WANG Zongyuan' e 'Zongyuan WANG' -> ('WANG', 'ZONGYUAN'): parole normalizzate in ordine alfabetico."""
    return tuple(sorted(senza_accenti(p) for p in lettere(nome).split()))


def parola_simile(a, b):
    if a == b:
        return True
    corta, lunga = sorted((a, b), key=len)
    if len(corta) >= 4 and lunga.startswith(corta):      # 4 lettere: «YAN» non è «YANG»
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


def nomi_attaccati(nome):
    """Il nome in un pezzo solo, senza lettere doppie, in ogni ordine delle parole che comincia da una parola
    diversa: «MC CLENAGHAN Rhys» -> {MCLENAGHANRHYS, RHYSMCLENAGHAN, ...}. Serve a riconoscere cognomi e nomi
    composti scritti attaccati, staccati o con il trattino."""
    parole = [senza_accenti(p) for p in lettere(nome).split()]
    return {re.sub(r"(.)\1", r"\1", "".join(parole[i:] + parole[:i])) for i in range(len(parole))}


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
        parti = (r.get("uid") or "").split("|")          # FIG | id gara | S o J | M o W | sigla | ginnasta
        if len(parti) != 6 or parti[0] != "FIG":
            scarti["ID univoco illeggibile"] += 1
        elif r["uid"] in visti:
            scarti["ID univoco ripetuto (contato una volta)"] += 1
        elif r.get("spec") not in PROVE:
            scarti[f"Specialità sconosciuta: '{r.get('spec')}'"] += 1
        elif r.get("fascia") not in ("Senior", "Junior"):
            scarti[f"Fascia sconosciuta: '{r.get('fascia')}'"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif not isinstance(r.get("pos"), (int, float)):
            scarti["senza Posizione"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        else:
            visti.add(r["uid"])
            righe.append({**r, "gara": parti[1], "squadra": parti[5], "pos": int(r["pos"]),
                          "gender": GENERE_DI[r["spec"]], "noc": (r.get("noc") or "").strip().upper(),
                          "id": (r.get("id") or "").strip()})
    return righe, scarti


def costruisci_gare(righe):
    """Riconosce le persone e costruisce una classifica per gara e prova.

    Una PERSONA è (Fascia, genere, codice), dove il codice è:
      'ID:<ID FIG>'     se la riga ha il codice FIG;
      'ID:<ID FIG>'     anche per le righe dei libri PDF senza codice, se c'è UN SOLO ginnasta con lo stesso genere,
                        NOC e nome (anche incompleto: i libri usano a volte un cognome in più o in meno);
      'N:<NOC>:<nome>'  se non lo trovo;   'T:<squadra>' per le squadre.
    Restituisce (classifiche, persone, unioni fatte)."""
    indice = defaultdict(set)                          # (genere, NOC) + parole del nome -> codici FIG
    for r in righe:
        if r["id"]:
            indice[(r["gender"], r["noc"], parole_nome(r["nome"]))].add(r["id"])
    per_noc = defaultdict(list)
    for (g, n, p), ids in indice.items():
        per_noc[(g, n)].append((set(p), ids))
    persone, unioni, memoria = {}, set(), {}

    def codice(r):
        if PROVE[r["spec"]][0] == "TEAM":
            return f"T:{r['squadra']}"
        if r["id"]:
            return f"ID:{r['id']}"
        g, noc, parole = r["gender"], r["noc"], parole_nome(r["nome"])
        if (g, noc, parole) not in memoria:
            trovati, come = set(indice.get((g, noc, parole), ())), "stesso nome e NOC"
            if not trovati and len(parole) >= 2:
                come = "nome parziale e stesso NOC (da controllare)"
                for p2, ids in per_noc[(g, noc)]:
                    if len(p2) >= 2 and (set(parole) <= p2 or p2 <= set(parole)):
                        trovati |= ids
            if len(trovati) == 1:
                c = f"ID:{next(iter(trovati))}"
                unioni.add((g, noc, r["nome"], c[3:], come))
            else:
                c = f"N:{noc}:{' '.join(parole)}"
            memoria[(g, noc, parole)] = c
        return memoria[(g, noc, parole)]

    gruppi = defaultdict(list)
    for r in righe:
        gruppi[(r["gara"], r["fascia"], r["spec"])].append(r)
    classifiche = []
    for (gara, fascia, spec), rr in gruppi.items():
        rr.sort(key=lambda r: r["pos"])
        elenco, viste = [], set()
        for r in rr:
            p = (fascia, r["gender"], codice(r))
            if p in viste:
                log(f"ATTENZIONE: {r['nome']} compare due volte in {spec}, {r['torneo']}: tengo la posizione migliore")
                continue
            viste.add(p)
            s = persone.setdefault(p, {"nomi": Counter(), "noc": "", "ultima": ""})
            s["nomi"][r["nome"]] += 1
            if r["data"] >= s["ultima"]:                       # vale il paese dell'ultima gara
                s["noc"], s["ultima"] = r["noc"], r["data"]
            elenco.append((p, r["pos"], r))
        if len(elenco) < 2:
            continue
        torneo, livello = rr[0].get("torneo") or gara, rr[0]["livello"]
        classifiche.append({"id": f"{gara}|{fascia[0]}|{GENERE_DI[spec][0]}|{PROVE[spec][0]}", "gara": gara,
                            "fascia": fascia, "spec": spec, "torneo": torneo, "livello": livello,
                            "coeff": coefficiente(livello, torneo), "data": max(r["data"] for r in rr),
                            "elenco": elenco})
    classifiche.sort(key=lambda c: (c["data"], int(c["gara"]) if c["gara"].isdigit() else 0, c["id"]))
    for s in persone.values():
        s["nome"] = max(s["nomi"], key=lambda n: (s["nomi"][n], len(n)))
    return classifiche, persone, unioni


def possibili_doppi(persone):
    """Ginnasti rimasti separati, nella stessa Fascia, con nome identico (NOC diverso) o molto simile (stesso
    NOC), quando almeno uno dei due è senza codice FIG. Solo un elenco da guardare a occhio."""
    trovati, gruppi = [], defaultdict(list)
    for p, s in persone.items():
        if not p[2].startswith("T:"):
            gruppi[p[:2]].append((p, s, parole_nome(s["nome"])))
    for elenco in gruppi.values():
        senza = [x for x in elenco if x[0][2].startswith("N:")]
        for a in senza:
            for b in elenco:
                if b is a or (b in senza and b[0] <= a[0]):
                    continue
                if a[2] == b[2] or (a[1]["noc"] == b[1]["noc"] and nomi_simili(a[2], b[2])):
                    trovati.append(f"{a[1]['nome']} ({a[1]['noc']}) / {b[1]['nome']} ({b[1]['noc']}, {b[0][2][:12]})")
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


def tipo_prova(spec):
    return {"AA": "concorso", "TEAM": "squadre"}.get(PROVE[spec][0], "attrezzi")


def calcola_elo(classifiche, oggi, k_base=K_BASE, molt_nuovo=MOLT_NUOVO, pesi=None, verifica_da=None):
    """ELO di ogni ginnasta in ogni prova, classifica dopo classifica.
    pesi: funzione classifica -> peso (serve per provare varianti; di norma si usa cl["coeff"]).
    Restituisce (E: (persona, Specialità) -> scheda, statistiche delle previsioni per tipo di prova)."""
    E = {}
    prev = {t: {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0} for t in ("attrezzi", "concorso", "squadre")}
    for cl in classifiche:
        coeff = pesi(cl) if pesi else cl["coeff"]
        schede = []
        for p, pos, r in cl["elenco"]:
            e = E.get((p, cl["spec"]))
            if e is None:
                e = E[(p, cl["spec"])] = {"rating": float(ELO_PARTENZA), "n": 0, "ultima": None, "storico": [],
                                          "max": float(ELO_PARTENZA), "miglior_pos": None, "vittorie": 0,
                                          "podi": 0, "finali": 0}
            e["rating"] = con_inattivita(e["rating"], e["ultima"], cl["data"])
            schede.append((e, pos, r))
        N = len(schede)
        R = [e["rating"] for e, _, _ in schede]               # rating PRIMA della gara
        P = [pos for _, pos, _ in schede]
        esperto = [e["n"] >= SOGLIA_MOSTRA for e, _, _ in schede]
        v = prev[tipo_prova(cl["spec"])] if verifica_da and cl["data"] >= verifica_da else None
        somme = [0.0] * N
        for i in range(N):                                     # ogni coppia una volta sola: i è davanti (o pari) a j
            for j in range(i + 1, N):
                atteso = 1 / (1 + 10 ** ((R[j] - R[i]) / 400))
                pari = P[i] == P[j]
                d = (0.5 if pari else 1.0) - atteso
                somme[i] += d
                somme[j] -= d
                if v and not pari and esperto[i] and esperto[j]:
                    v["n"] += 1
                    v["giuste"] += 1 if atteso > 0.5 else (0.5 if atteso == 0.5 else 0)
                    v["brier"] += (1 - atteso) ** 2
                    v["logloss"] += -math.log(max(atteso, 1e-9))
        for (e, pos, r), r0, somma in zip(schede, R, somme):
            k = k_base * coeff * (molt_nuovo if e["n"] < PRIME_GARE else 1.0)
            e["rating"] = r0 + k / (N - 1) * somma
            e["max"] = max(e["max"], e["rating"])
            e["n"] += 1
            e["ultima"] = cl["data"]
            e["miglior_pos"] = pos if e["miglior_pos"] is None else min(e["miglior_pos"], pos)
            e["vittorie"] += 1 if pos == 1 else 0
            e["podi"] += 1 if pos <= 3 else 0
            e["finali"] += 1 if r.get("fase") == "Finale" else 0
            e["storico"].append([cl["id"], round(e["rating"]), pos])
    for e in E.values():
        e["elo"] = con_inattivita(e["rating"], e["ultima"], oggi.isoformat())
        e["livello"] = livello_elo(e["n"])
    return E, prev


def testo_previsioni(prev):
    return " | ".join(f"{t}: {100 * v['giuste'] / v['n']:.1f}% · {v['brier'] / v['n']:.4f} · {v['logloss'] / v['n']:.4f}"
                      if v["n"] else f"{t}: nessun confronto" for t, v in prev.items())


# ====================================================================== ABBINAMENTO CON ATHLETES
def abbina(persone, athletes):
    """Divide i ginnasti SENIOR in abbinati / da creare / incerti. Una pagina = una persona, con tutti i suoi attrezzi:
      1. pagina con lo stesso ID FIG -> abbinato;
      2. una sola pagina con lo stesso nome (o quasi), lo stesso NOC (o NOC vuoto) e una Disciplina del
         suo genere -> abbinato; con il nome identico basta anche la Disciplina vuota;
      3. più candidati, oppure stesso nome ma NOC diverso -> incerto;  4. nessuna pagina -> da creare.
    Le pagine delle squadre (solo "MAG Team" / "WAG Team") non sono mai candidate."""
    for r in athletes:
        r["_nome"], r["_codice"] = parole_nome(r["nome"]), codice_noc(r["noc"])
        r["_generi"] = {GENERE_DI[d] for d in r["disc"] if d in GENERE_DI}
        r["_squadra"] = bool(r["disc"]) and all(d in ("MAG Team", "WAG Team") for d in r["disc"])
    per_id = defaultdict(list)
    for r in athletes:
        if r["id"]:
            per_id[r["id"]].append(r)
    liberi = [r for r in athletes if not r["id"] and not r["_squadra"]]
    esiti, per_pagina = {}, defaultdict(list)
    for p, s in persone.items():
        fascia, gender, codice = p
        if fascia != "Senior" or codice.startswith("T:"):
            continue
        ident = codice[3:] if codice.startswith("ID:") else ""
        if ident in per_id:
            pagine = per_id[ident]
            esiti[p] = ({"esito": "abbinato", "page": pagine[0]["page"], "motivo": "ID FIG", "candidati": pagine}
                        if len(pagine) == 1 else
                        {"esito": "incerto", "page": None, "candidati": pagine,
                         "motivo": f"ID FIG presente in {len(pagine)} pagine di Athletes"})
            continue
        nomi = [parole_nome(n) for n in s["nomi"]]
        possibili = [r for r in liberi if not r["_generi"] or gender in r["_generi"]]
        esatti = [r for r in possibili if r["_nome"] in nomi]
        simili = [r for r in possibili if r not in esatti and r["_codice"] in ("", s["noc"])
                  and any(nomi_simili(n, r["_nome"]) for n in nomi)]
        buoni = [r for r in esatti if r["_codice"] == s["noc"]] or [r for r in esatti if not r["_codice"]]
        if not esatti and not simili:                          # ultima prova: parole attaccate o staccate, stesso NOC
            pezzi = set().union(*(nomi_attaccati(n) for n in s["nomi"]))
            simili = [r for r in possibili if r["_codice"] == s["noc"] and pezzi & nomi_attaccati(r["nome"])]
        scelta, come = None, ""
        if len(buoni) == 1:
            scelta = buoni[0]
            come = "nome + NOC" if scelta["_codice"] else "nome (NOC vuoto in Athletes)"
        elif not esatti and len(simili) == 1 and simili[0]["_generi"]:
            scelta = simili[0]
            come = "nome quasi uguale + NOC" if scelta["_codice"] else "nome quasi uguale (NOC vuoto in Athletes)"
        if scelta:
            esiti[p] = {"esito": "abbinato", "page": scelta["page"], "motivo": come, "candidati": [scelta]}
            per_pagina[scelta["page"]].append(p)
        elif esatti or simili:
            motivi = [f"stesso nome, NOC {r['_codice'] or 'vuoto'}" for r in esatti[:3]]
            motivi += [f"nome simile: {r['nome']}" for r in simili[:3]]
            esiti[p] = {"esito": "incerto", "page": None, "motivo": "; ".join(motivi), "candidati": esatti + simili}
        else:
            esiti[p] = {"esito": "da creare", "page": None, "motivo": "nessuna pagina somigliante", "candidati": []}
    # due ginnasti sulla STESSA pagina: vince il nome identico se è uno solo, altrimenti nessuno è certo
    for chiavi in per_pagina.values():
        if len(chiavi) > 1:
            identici = [p for p in chiavi if not esiti[p]["motivo"].startswith("nome quasi")]
            for p in chiavi:
                if identici != [p]:
                    esiti[p].update(esito="incerto", page=None, motivo=f"{len(chiavi)} ginnasti per la stessa pagina")
    return esiti


# ====================================================================== USCITE
def nome_athletes(nome):
    """'ESPOSITO Manila' (FIG) -> 'Manila ESPOSITO' (formato di Athletes)."""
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


def stampa_classifiche(E, persone, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICHE ELO SENIOR (primi {quanti} per prova, solo ELO mostrati; più gli italiani mostrati)")
    log("=" * 78)
    for spec, (_, breve) in PROVE.items():
        tutte = [(persone[p], e) for (p, s), e in E.items() if s == spec and p[0] == "Senior"]
        lista = sorted((x for x in tutte if x[1]["livello"] != "nascosto"), key=lambda x: -x[1]["elo"])
        log(f"\n{breve}  ({len(lista)} con ELO mostrato su {len(tutte)})")
        for i, (s, e) in enumerate(lista, 1):
            ita = s["noc"] == "ITA"
            if i <= quanti or ita:
                log(f"  {i:>3}. {s['nome'][:34]:<34} {s['noc']:<4} {e['elo']:5.0f}  {e['n']:>2} gare, "
                    f"migliore {e['miglior_pos']}°{tag(e)}{'  ← Italia' if ita else ''}")


def salva_elenchi(E, persone, esiti, per_page):
    """Tre CSV (abbinati, da creare, incerti), una riga per ginnasta con l'ELO mostrato di ogni prova."""
    sigle, elo = list(COL_ELO), defaultdict(dict)
    for (p, spec), e in E.items():
        elo[p][PROVE[spec][0]] = e

    def mostrati(p):
        return {s: round(e["elo"]) for s, e in elo[p].items() if e["livello"] != "nascosto" and s in COL_ELO}

    def base(p):
        m = mostrati(p)
        return [persone[p]["nome"], persone[p]["noc"], p[2][3:] if p[2].startswith("ID:") else "",
                "Uomini" if p[1] == "Men" else "Donne", max((e["n"] for e in elo[p].values()), default=0)] + \
               [m.get(s, "") for s in sigle]
    intest = ["Nome FIG", "NOC", "ID FIG", "Genere", "Gare (prova più disputata)"] + [f"ELO {s}" for s in sigle]

    def elenco(esito):
        return sorted((p for p, x in esiti.items() if x["esito"] == esito),
                      key=lambda p: (-max(mostrati(p).values(), default=0), persone[p]["nome"]))
    ab, dc, inc = elenco("abbinato"), elenco("da creare"), elenco("incerto")
    scrivi_csv(CSV_ABBINATI, intest + ["Pagina Athletes", "NOC Athletes", "Come", "Link"],
               [base(p) + [per_page[esiti[p]["page"]]["nome"], per_page[esiti[p]["page"]]["noc"],
                           esiti[p]["motivo"], link(esiti[p]["page"])] for p in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes"],
               [base(p) + [nome_athletes(persone[p]["nome"])] for p in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Candidati in Athletes (nome | NOC | link)"],
               [base(p) + [esiti[p]["motivo"], " || ".join(f"{r['nome']} | {r['noc'] or '-'} | {link(r['page'])}"
                                                           for r in esiti[p]["candidati"][:4])] for p in inc])
    return ab, dc, inc, {p: mostrati(p) for p in esiti}


def salva_json(E, persone, esiti, classifiche, athletes, oggi):
    """gym-elo.json: tutte le classifiche (con il podio) e tutti i ginnasti e le squadre, con lo storico.
    storico = [[indice della classifica in "gare", ELO dopo la gara, posizione], ...]"""
    per_page = {r["page"]: r for r in athletes}
    indice = {c["id"]: i for i, c in enumerate(classifiche)}
    schede = defaultdict(dict)
    for (p, spec), e in E.items():
        schede[p][PROVE[spec][0]] = {
            "elo": round(e["elo"]), "max": round(e["max"]), "livello": e["livello"], "gare": e["n"],
            "miglior_pos": e["miglior_pos"], "vittorie": e["vittorie"], "podi": e["podi"], "finali": e["finali"],
            "ultimo": e["ultima"], "storico": [[indice[g], v, pos] for g, v, pos in e["storico"]]}
    ginnasti, squadre = [], []
    for p, prove in sorted(schede.items(), key=lambda x: -max(e["elo"] for e in x[1].values())):
        s = persone[p]
        voce = {"nome": s["nome"], "noc": s["noc"], "gender": p[1], "fascia": p[0]}
        if p[2].startswith("T:"):
            squadre.append({**voce, "prove": prove})
            continue
        pagina = per_page.get((esiti.get(p) or {}).get("page") or "")
        ginnasti.append({**voce, "id_fig": p[2][3:] if p[2].startswith("ID:") else None,
                         "notion": pagina["page"] if pagina else None,
                         "pass": 1 if pagina and pagina["pass"] == "Q" else 0, "prove": prove})
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "coeff_giochi_regionali": COEFF_GIOCHI_REGIONALI,
                       "nuovi": {"moltiplicatore": MOLT_NUOVO, "prime_gare": PRIME_GARE},
                       "inattivita": {"mesi_senza_effetto": MESI_SENZA_EFFETTO, "calo_mensile": CALO},
                       "soglia_provvisorio": SOGLIA_MOSTRA, "soglia_stabile": SOGLIA_STABILE},
            "gare": [{"id": c["id"], "torneo": c["torneo"], "livello": c["livello"], "coeff": c["coeff"],
                      "fascia": c["fascia"], "gender": GENERE_DI[c["spec"]], "prova": PROVE[c["spec"]][0],
                      "data": c["data"], "partenti": len(c["elenco"]),
                      "podio": [[r["nome"], r["noc"], pos] for _, pos, r in c["elenco"] if pos <= 3]}
                     for c in classifiche],
            "ginnasti": ginnasti, "squadre": squadre}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return len(ginnasti), len(squadre)


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Gym Artistic {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'}"
        f" · data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        with open(args.da_raw, encoding="utf-8") as f:
            raw = json.load(f)
        grezze, athletes, mancanti = raw["righe"], raw["athletes"], []
    else:
        athletes, mancanti = leggi_athletes()
        if mancanti and not solo_prova:                        # mi fermo subito, prima della lettura lunga
            sys.exit(f"ERRORE: in Athletes mancano le proprietà (tipo numero): {', '.join(mancanti)}. "
                     "Vanno create prima del lancio vero. Non ho scritto nulla.")
        grezze = leggi_righe()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes}, ensure_ascii=False), encoding="utf-8")
    if mancanti:
        log(f"Avviso: in Athletes mancano {', '.join(mancanti)}. Per la prova non servono.")
    log(f"Righe lette dal db Agente Gym Artistic: {len(grezze)}")
    log(f"Pagine di Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}, con ID FIG già compilato: "
        f"{sum(1 for r in athletes if r['id'])}")

    # 2. persone e classifiche
    righe, scarti = prepara_righe(grezze)
    if not righe:
        sys.exit("ERRORE: nessuna riga utile nel db Agente Gym Artistic: mi fermo senza toccare nulla.")
    log(f"Righe usate: {len(righe)}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    classifiche, persone, unioni = costruisci_gare(righe)
    log(f"Classifiche: {len(classifiche)} · piazzamenti: {sum(len(c['elenco']) for c in classifiche)}")
    parziali = [u for u in sorted(unioni) if "parziale" in u[4]]
    log(f"Ginnasti dei libri PDF senza codice riconosciuti: {len(unioni)}, di cui con nome parziale {len(parziali)}")
    for g, noc, nome, codice, come in parziali:
        log(f"  · {nome} ({noc}) → ID FIG {codice}: {come}")
    doppi = possibili_doppi(persone)
    log(f"Ginnasti senza codice che somigliano a un altro, NON uniti (da guardare a occhio): {len(doppi)}")
    for d in doppi:
        log(f"  · {d}")
    log("\nPesi delle gare:")
    pesi = {}
    for c in classifiche:
        pesi.setdefault((c["data"], c["torneo"]), [c["livello"], c["coeff"], 0])[2] += 1
    for (data, t), (livello, coeff, n) in pesi.items():
        log(f"  {data} · peso {coeff} · {livello} · {n} classifiche · {t}")

    # 3. calcolo
    E, prev = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA)
    for fascia in ("Senior", "Junior"):
        for nome, quali in (("ginnasti × prova", False), ("squadre", True)):
            liv = Counter(e["livello"] for (p, s), e in E.items()
                          if p[0] == fascia and (PROVE[s][0] == "TEAM") == quali)
            log(f"{fascia}, {nome}: {sum(liv.values())} · stabili {liv['stabile']} · provvisori {liv['provvisorio']} · "
                f"non mostrati {liv['nascosto']}")
    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (gare dal {DATA_VERIFICA}, coppie con almeno {SOGLIA_MOSTRA} gare alle spalle)")
    log("=" * 78)
    log("  confronti: " + ", ".join(f"{t} {v['n']}" for t, v in prev.items()))
    log("  ogni prova: favorito davanti · Brier · log-loss")
    log(f"  {f'REGOLE ATTUALI (K {K_BASE})':<28} {testo_previsioni(prev)}")
    varianti = [(f"K {k}", {"k_base": k}) for k in (64, 96, 128, 160, 192, 224, 256, 320) if k != K_BASE]
    varianti += [("senza ×1,5 ai nuovi", {"molt_nuovo": 1.0}), ("tutte le gare con peso 1", {"pesi": lambda c: 1.0})]
    for nome, opz in varianti:
        _, p = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  {nome:<28} {testo_previsioni(p)}")
    log("  (favorito davanti: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " a caso: 50%, 0,25, 0,693)")

    # 4. abbinamento con Athletes
    esiti = abbina(persone, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc, mostrati = salva_elenchi(E, persone, esiti, per_page)
    log("\n" + "=" * 78)
    log(f"ABBINAMENTO CON IL DB ATHLETES (Sport = {SPORT_ATHLETES}, solo Senior)")
    log("=" * 78)
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[p]['motivo'] for p in ab))}); con almeno un ELO mostrato: "
        f"{sum(1 for p in ab if mostrati[p])}")
    for p in ab:
        if "quasi" in esiti[p]["motivo"]:
            log(f"  · quasi uguale: {persone[p]['nome']} ({persone[p]['noc']}) → {per_page[esiti[p]['page']]['nome']}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con almeno un ELO mostrato: {sum(1 for p in dc if mostrati[p])}")
    log(f"Incerti: {len(inc)}")
    for p in inc:
        log(f"  · {persone[p]['nome']} ({persone[p]['noc']}) → {esiti[p]['motivo']}")
    usate = {esiti[p]["page"] for p in ab}
    libere = [r for r in athletes if r["page"] not in usate and not r["_squadra"]]
    log(f"Pagine di squadra (non toccate): {sum(1 for r in athletes if r['_squadra'])}")
    log(f"Pagine di Athletes senza un ginnasta nelle gare dal 2025: {len(libere)}")
    for r in libere:
        log(f"  · {r['nome']} ({r['noc'] or 'NOC vuoto'}, {', '.join(r['disc']) or 'senza Disciplina'})")

    stampa_classifiche(E, persone)
    ng, ns = salva_json(E, persone, esiti, classifiche, athletes, oggi)
    log(f"\n{FILE_JSON.name}: {ng} ginnasti, {ns} squadre, {len(classifiche)} classifiche, "
        f"{FILE_JSON.stat().st_size / 1e6:.1f} MB")

    # che cosa cambierebbe in Athletes
    da_scrivere = []
    for p in ab:
        riga, nuovi = per_page[esiti[p]["page"]], {}
        for s, v in mostrati[p].items():
            if riga["elo"].get(s) != v:
                nuovi[COL_ELO[s]] = v
        if not riga["id"] and p[2].startswith("ID:"):
            nuovi[COL_A["id"]] = p[2][3:]
        if nuovi:
            da_scrivere.append((riga, nuovi))
    log(f"Pagine di Athletes da aggiornare: {len(da_scrivere)} · celle ELO: "
        f"{sum(1 for _, n in da_scrivere for c in n if c in SCRIVIBILI_SEMPRE)} · ID FIG: "
        f"{sum(1 for _, n in da_scrivere if COL_A['id'] in n)}")
    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 5. scrittura (solo Athletes; solo colonne ELO Gym e ID FIG vuoti; solo abbinati)
    aggiornate = errori = 0
    for riga, nuovi in da_scrivere:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia: riprende da dove è arrivato.")
            return 1
        try:
            aggiorna_riga(riga, nuovi)
            aggiornate += 1
            time.sleep(PAUSA_NOTION)
        except RuntimeError as e:
            log(f"  Errore su {riga['nome']}: {e}")
            errori += 1
    log(f"Pagine aggiornate: {aggiornate} · già giuste: {len(ab) - len(da_scrivere)} · errori: {errori} · "
        f"minuti: {minuti():.1f}")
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
