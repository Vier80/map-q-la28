#!/usr/bin/env python3
"""ELO Surfing (scheda 76, sessione 3) – repo map-q-la28

Versione 0.3 (16/12/2026). Regole CONFERMATE da Gualtiero il 16/12/2026 con K 8 (scheda 76 §9).
NOVITÀ 0.3: K base 8 (il migliore nelle due prove sui dati veri); in Athletes esistono ora le colonne
«ELO Surf» (numero) e «ID WSL» (testo), quindi il lancio vero (solo_prova = false) le scrive.
NOVITÀ 0.2: la heat si riconosce da Torneo + Gender + Turno + Heat (la 0.1 la ricavava dall'ID univoco
e nel lancio di prova del 16/12/2026 ha unito per errore righe di heat diverse: una "heat" da 12 e una
da 24 surfisti); elenco delle heat con più di 4 surfisti; confronto con K più bassi (8, 12, 16, 20)
perché con i dati veri K 32 prevede peggio del caso; nel rapporto la riga «a caso» e il K migliore.

Che cosa fa
-----------
1. Legge da Notion le righe del db "🏄 Agente Surfing" (scritte da agente-surfing: una riga per
   surfista e per heat; WSL Championship Tour + WSL Finals e ISA World Surfing Games dal 1/1/2025).
   Per il collaudo può leggere invece il CSV dell'agente: --da-csv prova_surfing.csv
2. Riconosce i surfisti: nella WSL c'è il codice atleta (ID WSL), nell'ISA solo nome + NOC.
   Un surfista ISA si unisce a un surfista WSL con stesso genere, NOC e nome normalizzato
   (es. "Kauli VAAST" = "Kauli Vaast"); i casi simili ma non uguali finiscono in un elenco da
   controllare, e si possono unire a mano con il file alias_surfing.txt.
3. Calcola un ELO per surfista (uno per surfista, uomini e donne separati), heat dopo heat.
   Una heat da 3 o 4 surfisti vale come tutti i confronti a coppie: chi arriva prima "batte"
   chi arriva dopo. Per non premiare troppo le heat affollate, il K di ogni confronto è diviso
   per (surfisti nella heat - 1): così una heat pesa come un uno contro uno.
     - probabilità attesa E = 1 / (1 + 10^((Rb - Ra)/400)), partenza 1500 (come gli altri ELO);
     - K = K_BASE × coefficiente del livello × 1,5 nelle prime 8 heat del surfista;
     - si usa la POSIZIONE nella heat (decide il sito anche a parità di punteggio), non il punteggio;
     - fuori dall'ELO: Stato = DNS, WD, Non disputata, righe senza posizione, heat con meno di 2 surfisti validi;
     - inattività: 6 mesi senza effetto, poi -2% al mese verso 1500 (come judo, scherma, taekwondo).
4. Misura quanto bene l'ELO prevede i risultati (uno contro uno, dal DATA_VERIFICA) e confronta
   alcune varianti (K 24/32/40/48, senza coefficienti, senza margine...): servono a scegliere.
5. Abbina i surfisti alle righe di Athletes (Sport = SPORT_ATHLETES) per nome + NOC (+ ID WSL se la
   colonna esiste): ABBINATI · DA CREARE (lo script NON crea righe) · INCERTI (decide Gualtiero).
6. "Solo prova" (DRY_RUN=true, predefinito): NON scrive nulla su Notion; salva rapporto, CSV e
   surfing-performance.json negli Artifacts.
7. Lancio vero: scrive in Athletes SOLO per gli abbinati e SOLO le colonne "ELO Surf" (sempre) e
   "ID WSL" (solo se vuota) — ma SOLO SE queste colonne esistono già in Athletes: non sono ancora
   state create (servono il permesso e i nomi decisi da Gualtiero, scheda 76 §9). Senza le colonne
   lo script avvisa e non scrive niente in Athletes.

REGOLA FONDAMENTALE (README regola 10): nessuna operazione su Athletes elimina dati.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO Surf" e "ID WSL".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true  python elo_surfing.py          solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_surfing.py          lancio vero
  python elo_surfing.py --da-csv prova_surfing.csv [--oggi AAAA-MM-GG]   collaudo senza Notion

Nessuna libreria da installare (solo Python 3.10 o più recente).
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
_righe_log = []

# ====================================================================== IMPOSTAZIONI
NOTION_VERSION = "2025-09-03"   # come gli altri script del repo map-q-la28
DS_SURF = "436f48c9-aad9-81c5-ac29-000ba168bf3b"       # data source del db "🏄 Agente Surfing"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"   # data source del db Athletes
NOMI_DB = {DS_SURF: "🏄 Agente Surfing", DS_ATHLETES: "Athletes"}
LIMITE_NOTION = 10000

# Colonne ESATTE del db 🏄 Agente Surfing (scheda 76 §6)
COL_S = {"uid": "ID univoco", "surfista": "Surfista", "noc": "NOC", "id_wsl": "ID WSL",
         "gender": "Gender", "circuito": "Circuito", "livello": "Livello", "torneo": "Torneo",
         "turno": "Turno", "ordine": "Ordine turno", "heat": "Heat", "n_heat": "Surfisti nella heat",
         "pos": "Posizione", "punti": "Punteggio", "stato": "Stato", "data": "Data"}
# Proprietà di Athletes. "ID WSL" ed "ELO Surf" sono PROPOSTE, NON ancora create [DA DECIDERE].
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina",
         "id_wsl": "ID WSL", "elo": "ELO Surf",
         "won": "WON 🔺", "pass": "🎟️Pass LA28", "dob": "DOB"}      # ultime tre: solo lettura
COLONNE_NUOVE_A = {"ID WSL", "ELO Surf"}
SPORT_ATHLETES = "Surfing"                  # valore di Sport in Athletes (verificato il 16/12/2026; Disciplina: "Men's Surfing", "Women's Surfing")
SCRIVIBILI_SEMPRE = {"ELO Surf"}
SCRIVIBILI_SE_VUOTI = {"ID WSL"}

# --- regole di calcolo (PROPOSTE, scheda 76 §9) ---
ELO_PARTENZA = 1500
K_BASE = 8                                  # deciso il 16/12/2026: il migliore nelle prove (log-loss 0,6822)
COEFF_LIVELLO = {                           # chiave = colonna "Livello"
    "Giochi Olimpici": 1.4,                 # (per il futuro: nessuna gara olimpica nel periodo)
    "WSL Finals": 1.3,
    "Championship Tour": 1.2,
    "ISA World Surfing Games": 1.0,
}
SOGLIA_NUOVO, MOLT_NUOVO = 8, 1.5           # prime 8 heat del surfista: K × 1,5
STATI_ESCLUSI = {"DNS", "WD", "Non disputata"}
USA_INATTIVITA, MESI_SENZA_EFFETTO, CALO_MENSILE = True, 6, 0.02
SOGLIA_MOSTRA, SOGLIA_STABILE, MIN_GARE = 10, 20, 3   # heat (in almeno 3 gare) per mostrare l'ELO
DATA_VERIFICA = "2026-03-01"                # da qui si misura la bontà delle previsioni
GRANDI = []                                 # heat con più di 4 surfisti (per il rapporto)

# ====================================================================== SERVIZIO
def log(testo=""):
    print(testo, flush=True)
    _righe_log.append(str(testo))


def minuti():
    return (time.monotonic() - AVVIO) / 60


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
                                   f'aggiungi la connessione «Agente Squash».')
            raise RuntimeError(f"Notion ha risposto {errore.code}: {testo[:400]}")
        except (urllib.error.URLError, TimeoutError) as errore:
            if tentativo < 5:
                time.sleep(2 ** tentativo)
                continue
            raise RuntimeError(f"Notion non raggiungibile: {errore}")


def valore(p):
    """Valore semplice di una proprietà Notion."""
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


# ====================================================================== LETTURA DELLE HEAT
def numero(v):
    try:
        return float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None


def riga_pulita(d):
    """Uniforma una riga (da Notion o dal CSV) ai nomi interni."""
    r = {k: (d.get(k) if d.get(k) is not None else "") for k in COL_S}
    for k in ("ordine", "heat", "n_heat", "pos", "punti"):
        r[k] = numero(r[k])
    for k in ("uid", "surfista", "noc", "id_wsl", "gender", "circuito", "livello", "torneo",
              "turno", "stato", "data"):
        r[k] = str(r[k] or "").strip()
    r["data"] = r["data"][:10]
    return r


def leggi_da_notion():
    """Righe del db, lette a blocchi Circuito × Gender per il limite delle 10.000 righe."""
    props = chiama("GET", f"data_sources/{DS_SURF}")["properties"]
    mancanti = [c for c in COL_S.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "{NOMI_DB[DS_SURF]}" non trovo le colonne: {", ".join(mancanti)}')
    righe = []
    for circuito in ("WSL", "ISA"):
        for genere in ("Men", "Women"):
            pagine = interroga(DS_SURF, {"and": [
                {"property": COL_S["circuito"], "select": {"equals": circuito}},
                {"property": COL_S["gender"], "select": {"equals": genere}}]})
            if len(pagine) >= LIMITE_NOTION:
                sys.exit(f"ERRORE: {circuito} {genere}: {len(pagine)} righe, limite di Notion.")
            for pg in pagine:
                p = pg["properties"]
                righe.append(riga_pulita({k: valore(p.get(c)) for k, c in COL_S.items()}))
            log(f"  letti {circuito} {genere}: {len(pagine)} righe")
    return righe


def leggi_da_csv(percorso):
    """prova_surfing.csv dell'agente (separatore ;)."""
    with open(percorso, encoding="utf-8-sig", newline="") as f:
        return [riga_pulita({k: d.get(c, "") for k, c in COL_S.items()})
                for d in csv.DictReader(f, delimiter=";")]


def chiave_heat(r):
    """La heat di una riga = Circuito + Torneo + Gender + Turno + numero della heat
    (es. 'WSL|Lexus Pipe Pro 2025|Men|Final|1'). Dalla 0.2 non si usa più l'ID univoco."""
    n = int(r["heat"]) if r["heat"] is not None else 0
    return "|".join([r["circuito"], r["torneo"], r["gender"], r["turno"], str(n)])


# ====================================================================== RICONOSCIMENTO SURFISTI
def senza_accenti(t):
    return "".join(c for c in unicodedata.normalize("NFKD", t or "") if not unicodedata.combining(c))


def pulisci_nome(nome):
    """Toglie da un nome di Athletes le parole fatte di simboli aggiunti a mano: medaglie in apice
    ('ᵒᶜ⁺ʷᶜ', '²ˣʷᶜ'), emoji ('⛔️', '💉'). Una parola resta solo se ha lettere «normali»,
    apostrofi, trattini e punti (gli apici sono lettere di compatibilità e si scartano)."""
    buone = []
    for parola in (nome or "").split():
        if all((unicodedata.category(c).startswith("L") and not unicodedata.decomposition(c).startswith("<"))
               or c in "'-’." for c in parola):
            buone.append(parola)
    return " ".join(buone)


def chiave_nome(nome):
    """'Tatiana Weston-Webb' → 'TATIANA WESTON WEBB'; 'Kauli VAAST' → 'KAULI VAAST'.
    Toglie anche simboli e apici aggiunti ai nomi in Athletes."""
    t = senza_accenti(pulisci_nome(nome)).upper()
    t = re.sub(r"[^A-Z ]+", " ", t.replace("-", " ").replace("'", " "))
    return " ".join(t.split())


def chiave_ordinata(nome):
    """Parole in ordine alfabetico: 'COGNOME Nome' e 'Nome COGNOME' diventano uguali."""
    return " ".join(sorted(chiave_nome(nome).split()))


def leggi_alias(percorso="alias_surfing.txt"):
    """Unioni a mano. Righe 'Nome come nel db | NOC => ID WSL', es.
    'Tati Weston Webb | BRA => 4412'. Le righe che iniziano con # sono commenti."""
    alias = {}
    p = Path(percorso)
    if not p.exists():
        return alias
    for riga in p.read_text(encoding="utf-8").splitlines():
        riga = riga.split("#")[0].strip()
        m = re.match(r"(.+?)\|\s*([A-Z]{3})\s*=>\s*(\S+)$", riga)
        if m:
            alias[(chiave_ordinata(m.group(1)), m.group(2))] = m.group(3)
    return alias


def riconosci(righe, alias):
    """Assegna a ogni riga 'pid' (persona). WSL: 'W:<ID WSL>'. ISA: il pid WSL con stesso genere,
    NOC e nome normalizzato (o indicato in alias_surfing.txt); altrimenti 'N:<genere>|<NOC>|<nome>'.
    Restituisce (info per persona, elenco dei casi simili da controllare)."""
    wsl_per_nome = defaultdict(set)          # (genere, NOC, nome ordinato) → pid WSL
    for r in righe:
        if r["id_wsl"]:
            r["pid"] = "W:" + r["id_wsl"]
            wsl_per_nome[(r["gender"], r["noc"], chiave_ordinata(r["surfista"]))].add(r["pid"])
    for r in righe:
        if r["id_wsl"]:
            continue
        k = chiave_ordinata(r["surfista"])
        forzato = alias.get((k, r["noc"]))
        candidati = wsl_per_nome.get((r["gender"], r["noc"], k), set())
        if forzato:
            r["pid"] = "W:" + forzato
        elif len(candidati) == 1:
            r["pid"] = next(iter(candidati))
        else:
            r["pid"] = f"N:{r['gender']}|{r['noc']}|{k}"
    info = defaultdict(lambda: {"nomi": Counter(), "nocs": Counter(), "gender": "", "id_wsl": "",
                                "circuiti": Counter()})
    for r in righe:
        I = info[r["pid"]]
        I["nomi"][r["surfista"]] += 1
        I["nocs"][r["noc"]] += 1
        I["gender"] = r["gender"]
        I["circuiti"][r["circuito"]] += 1
        if r["pid"].startswith("W:"):
            I["id_wsl"] = r["pid"][2:]
    # Casi simili (solo ISA non uniti contro WSL dello stesso genere e NOC): da controllare
    simili = []
    wsl = [(pid, I) for pid, I in info.items() if pid.startswith("W:")]
    for pid, I in info.items():
        if not pid.startswith("N:"):
            continue
        nome = I["nomi"].most_common(1)[0][0]
        migliore = None                       # solo il caso più simile per ogni surfista ISA
        for pw, Iw in wsl:
            if Iw["gender"] != I["gender"] or I["nocs"].most_common(1)[0][0] not in Iw["nocs"]:
                continue
            nome_w = Iw["nomi"].most_common(1)[0][0]
            a, b = chiave_ordinata(nome), chiave_ordinata(nome_w)
            stesso_cognome = chiave_nome(nome).split()[-1:] == chiave_nome(nome_w).split()[-1:]
            sim = difflib.SequenceMatcher(None, a, b).ratio()
            ta, tb = set(a.split()), set(b.split())
            contenuto = len(ta) >= 2 and len(tb) >= 2 and (ta <= tb or tb <= ta)   # 'Ethan Ewing' / 'Ethan Ewing Smith'
            if (sim >= 0.85 or contenuto or (stesso_cognome and chiave_nome(nome)[:1] == chiave_nome(nome_w)[:1])) \
                    and (migliore is None or sim > migliore[4]):
                migliore = (nome, I["nocs"].most_common(1)[0][0], nome_w, pw[2:], round(sim, 2))
        if migliore:
            simili.append(migliore)
    return info, simili


# ====================================================================== CALCOLO ELO
def con_inattivita(rating, ultima, giorno):
    if not USA_INATTIVITA or not ultima:
        return rating
    d1, d2 = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi_fermo = (d2.year - d1.year) * 12 + (d2.month - d1.month) - (1 if d2.day < d1.day else 0)
    mesi_calo = mesi_fermo - MESI_SENZA_EFFETTO
    if mesi_calo <= 0:
        return rating
    return ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO_MENSILE) ** mesi_calo


def prepara_heat(righe):
    """Raggruppa le righe per heat, tiene quelle valide per l'ELO e le mette in ordine.
    Restituisce (heat valide in ordine, tutte le heat in ordine, scarti per motivo)."""
    gruppi = defaultdict(list)
    for r in righe:
        gruppi[chiave_heat(r)].append(r)
    tutte, valide, scarti = [], [], Counter()
    for k, rr in gruppi.items():
        r0 = rr[0]
        heat = {"chiave": k, "data": r0["data"], "torneo": r0["torneo"], "livello": r0["livello"],
                "circuito": r0["circuito"], "gender": r0["gender"], "turno": r0["turno"],
                "ordine": r0["ordine"] or 0, "n": r0["heat"] or 0, "righe": rr}
        tutte.append(heat)
        buone = []
        for r in rr:
            if r["stato"] in STATI_ESCLUSI:
                scarti[f"surfista con Stato {r['stato']}"] += 1
            elif r["pos"] is None:
                scarti["surfista senza posizione"] += 1
            else:
                buone.append(r)
        if len(buone) < 2:
            scarti["heat con meno di 2 surfisti validi"] += 1
            continue
        if len(buone) > 4:                    # nel surf una heat ha al massimo 4 surfisti
            scarti["heat con più di 4 surfisti (dati da controllare)"] += 1
            GRANDI.append((k, len(buone), sorted({r["uid"].rsplit("|", 1)[0] for r in rr})[:6]))
            continue
        if r0["livello"] not in COEFF_LIVELLO:
            scarti[f"livello sconosciuto: {r0['livello']}"] += 1
            continue
        valide.append({**heat, "buone": buone})
    ordina = lambda h: (h["data"], h["torneo"], h["ordine"], h["n"], h["chiave"])
    return sorted(valide, key=ordina), sorted(tutte, key=ordina), scarti


def livello_elo(n, gare):
    if n < SOGLIA_MOSTRA or gare < MIN_GARE:
        return "nascosto"
    return "provvisorio" if n < SOGLIA_STABILE else "stabile"


def calcola_elo(heat_valide, oggi, k_base=K_BASE, coeff=None, molt_nuovo=MOLT_NUOVO, dividi=True,
                verifica_da=None):
    """ELO di tutti i surfisti. Restituisce (schede, statistiche delle previsioni).
    Le previsioni si misurano sui confronti uno contro uno dal `verifica_da`, solo tra surfisti che
    avevano già almeno SOGLIA_MOSTRA heat."""
    coeff = coeff or COEFF_LIVELLO
    A = {}
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0}

    def scheda(r):
        a = A.get(r["pid"])
        if a is None:
            a = A[r["pid"]] = {"pid": r["pid"], "rating": float(ELO_PARTENZA), "n": 0, "vinte": 0,
                               "confronti": 0, "battuti": 0.0, "ultima": None, "gare": [],
                               "storico": [], "max": float(ELO_PARTENZA)}
        return a

    for h in heat_valide:
        surf = [(r, scheda(r)) for r in h["buone"]]
        for _, a in surf:
            a["rating"] = con_inattivita(a["rating"], a["ultima"], h["data"])
        prima = {a["pid"]: a["rating"] for _, a in surf}          # rating PRIMA della heat
        n = len(surf)
        if verifica_da and n == 2 and h["data"] >= verifica_da and all(a["n"] >= SOGLIA_MOSTRA for _, a in surf):
            (r1, a1), (r2, a2) = surf
            if r1["pos"] != r2["pos"]:
                vinc, perd = (a1, a2) if r1["pos"] < r2["pos"] else (a2, a1)
                p = 1 / (1 + 10 ** ((prima[perd["pid"]] - prima[vinc["pid"]]) / 400))
                prev["n"] += 1
                prev["giuste"] += 1 if p > 0.5 else (0.5 if p == 0.5 else 0)
                prev["brier"] += (1 - p) ** 2
                prev["logloss"] += -math.log(max(p, 1e-9))
        for ri, a in surf:
            k = k_base * coeff[h["livello"]] * (molt_nuovo if a["n"] < SOGLIA_NUOVO else 1)
            if dividi:
                k /= (n - 1)
            delta = 0.0
            for rj, b in surf:
                if b is a:
                    continue
                s = 1.0 if ri["pos"] < rj["pos"] else (0.5 if ri["pos"] == rj["pos"] else 0.0)
                atteso = 1 / (1 + 10 ** ((prima[b["pid"]] - prima[a["pid"]]) / 400))
                delta += k * (s - atteso)
                a["confronti"] += 1
                a["battuti"] += s
            a["rating"] = prima[a["pid"]] + delta
            a["n"] += 1
            a["vinte"] += 1 if ri["pos"] == 1 else 0
            a["ultima"] = h["data"]
            a["max"] = max(a["max"], a["rating"])
            if h["torneo"] not in a["gare"]:
                a["gare"].append(h["torneo"])
            if a["storico"] and a["storico"][-1][2] == h["torneo"]:
                a["storico"][-1] = [h["data"], round(a["rating"]), h["torneo"]]
            else:
                a["storico"].append([h["data"], round(a["rating"]), h["torneo"]])
    for a in A.values():
        a["elo"] = con_inattivita(a["rating"], a["ultima"], oggi.isoformat())
        a["n_gare"] = len(a["gare"])
        a["livello"] = livello_elo(a["n"], a["n_gare"])
    return A, prev


def testo_prev(prev):
    if not prev["n"]:
        return "nessun confronto da misurare"
    n = prev["n"]
    return (f"{n} confronti · favorito vincente {100 * prev['giuste'] / n:.1f}% · "
            f"Brier {prev['brier'] / n:.4f} · log-loss {prev['logloss'] / n:.4f}")


# ====================================================================== ATHLETES
def codice_noc(v):
    m = re.search(r"([A-Z]{3})\s*$", v or "")
    return m.group(1) if m else ""


def leggi_athletes():
    props = chiama("GET", f"data_sources/{DS_ATHLETES}")["properties"]
    mancanti_base = [COL_A[k] for k in ("nome", "sport", "noc") if COL_A[k] not in props]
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
                       "noc": codice_noc(valore(p.get(COL_A["noc"])) or ""),
                       "disc": valore(p.get(COL_A["disc"])) or [],
                       "id_wsl": (valore(p.get(COL_A["id_wsl"])) or "").strip() if COL_A["id_wsl"] in props else "",
                       "won": valore(p.get(COL_A["won"])), "q": valore(p.get(COL_A["pass"])) == "Q",
                       "dob": valore(p.get(COL_A["dob"])) or ""})
    return atleti, nuove_mancanti, bandiere


def genere_athletes(disc):
    testo = " ".join(disc or []).lower()
    if "women" in testo:
        return "Women"
    if "men" in testo:
        return "Men"
    return ""


def abbina(A, info, athletes):
    """Per ogni surfista con ELO cerca la riga di Athletes. Restituisce {pid: (esito, riga, nota)}."""
    per_id = {a["id_wsl"]: a for a in athletes if a["id_wsl"]}
    per_nome = defaultdict(list)
    for a in athletes:
        per_nome[(chiave_ordinata(a["nome"]), a["noc"])].append(a)
    esiti = {}
    for pid, s in A.items():
        I = info[pid]
        nome = I["nomi"].most_common(1)[0][0]
        noc = I["nocs"].most_common(1)[0][0]
        if I["id_wsl"] and I["id_wsl"] in per_id:
            esiti[pid] = ("abbinato", per_id[I["id_wsl"]], "per ID WSL")
            continue
        trovati = [a for a in per_nome.get((chiave_ordinata(nome), noc), [])
                   if genere_athletes(a["disc"]) in ("", I["gender"])]
        if len(trovati) == 1:
            esiti[pid] = ("abbinato", trovati[0], "nome + NOC")
        elif len(trovati) > 1:
            esiti[pid] = ("incerto", trovati[0], f"{len(trovati)} righe con lo stesso nome e NOC")
        else:
            simili = [a for a in athletes if a["noc"] == noc and
                      difflib.SequenceMatcher(None, chiave_ordinata(a["nome"]), chiave_ordinata(nome)).ratio() >= 0.85]
            if simili:
                esiti[pid] = ("incerto", simili[0], "nome simile, stesso NOC")
            else:
                esiti[pid] = ("da creare", None, "")
    return esiti


def aggiorna_riga(atleta, nuovi):
    """Scrive in una riga ESISTENTE di Athletes solo "ELO Surf" e (se vuota) "ID WSL"."""
    props = {}
    for col, val in nuovi.items():
        if col in SCRIVIBILI_SEMPRE:
            props[col] = {"number": val}
        elif col in SCRIVIBILI_SE_VUOTI:
            if not atleta.get("id_wsl") and val:
                props[col] = {"rich_text": [{"text": {"content": str(val)}}]}
        else:
            raise RuntimeError(f"colonna non ammessa: {col}")
    if props:
        chiama("PATCH", f"pages/{atleta['page']}", {"properties": props})


# ====================================================================== USCITE
def scrivi_csv(percorso, intestazione, righe):
    with open(percorso, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def eta(dob, oggi):
    try:
        d = dt.date.fromisoformat(dob[:10])
    except ValueError:
        return None
    return oggi.year - d.year - ((oggi.month, oggi.day) < (d.month, d.day))


def salva_performance(A, info, esiti, tutte, oggi, bandiere):
    """surfing-performance.json per le pagine surfing-risultati.html e surfing-performance.html
    (sessione successiva). Chiavi brevi per tenere il file piccolo."""
    gare, turni = [], []
    idx_gara, idx_turno = {}, {}
    for h in tutte:
        if h["torneo"] not in idx_gara:
            idx_gara[h["torneo"]] = len(gare)
            gare.append([h["torneo"], h["livello"], h["circuito"], h["data"]])
        else:
            gare[idx_gara[h["torneo"]]][3] = max(gare[idx_gara[h["torneo"]]][3], h["data"])
        if h["turno"] not in idx_turno:
            idx_turno[h["turno"]] = len(turni)
            turni.append(h["turno"])
    atleti, idx_pid = [], {}
    pids = sorted(info, key=lambda p: (-(A[p]["elo"] if p in A else 0), p))
    for pid in pids:
        I, a = info[pid], A.get(pid)
        e = esiti.get(pid, ("", None, ""))
        riga = e[1] if e[0] == "abbinato" else None
        idx_pid[pid] = len(atleti)
        lv = a["livello"] if a else "-"
        atleti.append({
            "n": I["nomi"].most_common(1)[0][0], "c": I["nocs"].most_common(1)[0][0],
            "g": "U" if I["gender"] == "Men" else "D", "w": I["id_wsl"],
            "v": round(a["elo"]) if a else None,
            "l": {"stabile": "s", "provvisorio": "p", "nascosto": "h"}.get(lv, "-"),
            "x": round(a["max"]) if a else None, "h": a["n"] if a else 0,
            "hv": a["vinte"] if a else 0, "ng": a["n_gare"] if a else 0,
            "u": a["ultima"] if a else None,
            "st": [[idx_gara[t], v] for _, v, t in a["storico"]] if a and lv in ("stabile", "provvisorio") else [],
            "won": riga["won"] if riga else None, "q": bool(riga and riga["q"]),
            "e": eta(riga["dob"], oggi) if riga and riga["dob"] else None,
        })
    heat = []
    for h in tutte:
        heat.append([idx_gara[h["torneo"]], idx_turno[h["turno"]], int(h["n"]), h["data"],
                     [[idx_pid[r["pid"]], int(r["pos"]) if r["pos"] is not None else None,
                       r["punti"], r["stato"]] for r in sorted(h["righe"], key=lambda r: r["pos"] or 99)]])
    dati = {"aggiornato": oggi.isoformat(), "versione": VERSIONE,
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff": COEFF_LIVELLO,
                       "nuovo": [SOGLIA_NUOVO, MOLT_NUOVO], "esclusi": sorted(STATI_ESCLUSI),
                       "inattivita": [MESI_SENZA_EFFETTO, CALO_MENSILE] if USA_INATTIVITA else None,
                       "soglie": [SOGLIA_MOSTRA, SOGLIA_STABILE, MIN_GARE], "heat_multiple": "coppie, K/(n-1)"},
            "gare": gare, "turni": turni, "bandiere": bandiere, "atleti": atleti, "heat": heat}
    with open("surfing-performance.json", "w", encoding="utf-8") as f:
        json.dump(dati, f, ensure_ascii=False, separators=(",", ":"))
    return len(atleti), len(heat)


# ====================================================================== PROGRAMMA
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-csv", help="prova_surfing.csv dell'agente (collaudo senza Notion)")
    ap.add_argument("--oggi", help="data di calcolo AAAA-MM-GG (collaudo)")
    args = ap.parse_args()
    dry = os.environ.get("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_csv)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO SURFING {VERSIONE} · {dt.datetime.now():%d/%m/%Y %H:%M} · "
        f"{'SOLO PROVA' if dry else 'LANCIO VERO'} · calcolo al {oggi}")

    righe = leggi_da_csv(args.da_csv) if args.da_csv else leggi_da_notion()
    log(f"Righe lette: {len(righe)}")
    alias = leggi_alias()
    info, simili = riconosci(righe, alias)
    valide, tutte, scarti = prepara_heat(righe)
    log(f"Heat: {len(tutte)} · valide per l'ELO {len(valide)} · alias a mano {len(alias)}")
    for motivo, n in scarti.most_common():
        log(f"  scartati: {motivo}: {n}")
    for k, n, uids in GRANDI:
        log(f"  ! heat con {n} surfisti: {k} · ID: {', '.join(uids)}")
    per_n = Counter(len(h["buone"]) for h in valide)
    log("Heat valide per numero di surfisti: " + ", ".join(f"{k}: {v}" for k, v in sorted(per_n.items())))

    A, prev = calcola_elo(valide, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(a["livello"] for a in A.values())
    log(f"Surfisti con ELO: {len(A)} · stabili {livelli['stabile']} · provvisori {livelli['provvisorio']} · "
        f"non mostrati {livelli['nascosto']}")
    unite = sum(1 for p, I in info.items() if p.startswith("W:") and I["circuiti"]["ISA"])
    log(f"Surfisti WSL ritrovati anche ai World Surfing Games ISA: {unite} · "
        f"casi simili da controllare: {len(simili)}")

    # --- confronto delle varianti
    log("")
    log(f"BONTÀ DELLE PREVISIONI (uno contro uno dal {DATA_VERIFICA}, surfisti con almeno {SOGLIA_MOSTRA} heat)")
    log("  a caso (riferimento): favorito vincente 50% · Brier 0.2500 · log-loss 0.6931")
    log(f"  regole scelte (K {K_BASE}): {testo_prev(prev)}")
    senza_c = {k: 1.0 for k in COEFF_LIVELLO}
    varianti = [(f"K {k}", {"k_base": k}) for k in (4, 6, 12, 16, 32)]
    varianti += [(f"K {k} senza coefficienti del livello", {"k_base": k, "coeff": senza_c}) for k in (12, 16, 32)]
    varianti += [("K 16 senza ×1,5 nelle prime 8 heat", {"k_base": 16, "molt_nuovo": 1.0}),
                 ("K 16 heat multiple senza dividere il K", {"k_base": 16, "dividi": False})]
    risultati = [(f"K {K_BASE} (regole scelte)", prev)]
    for nome, kw in varianti:
        _, pv = calcola_elo(valide, oggi, verifica_da=DATA_VERIFICA, **kw)
        risultati.append((nome, pv))
        log(f"  {nome}: {testo_prev(pv)}")
    validi_r = [(n, p) for n, p in risultati if p["n"]]
    if validi_r:
        nome_m, pm = min(validi_r, key=lambda x: x[1]["logloss"] / x[1]["n"])
        log(f"  → MIGLIORE per log-loss: {nome_m}"
            + ("  (meglio del caso)" if pm["logloss"] / pm["n"] < 0.6931 else "  (NON meglio del caso)"))

    # --- classifiche
    log("")
    for g in ("Men", "Women"):
        lista = sorted((a for p, a in A.items() if info[p]["gender"] == g and a["livello"] != "nascosto"),
                       key=lambda a: -a["elo"])
        log(f"PRIMI 15 · {'UOMINI' if g == 'Men' else 'DONNE'} ({len(lista)} con ELO mostrato)")
        for i, a in enumerate(lista[:15], 1):
            I = info[a["pid"]]
            log(f"  {i:2}. {I['nomi'].most_common(1)[0][0]:28} {I['nocs'].most_common(1)[0][0]}  "
                f"{a['elo']:6.0f}  heat {a['n']:3}  vinte {a['vinte']:3}  gare {a['n_gare']:2}"
                f"{'  (provv.)' if a['livello'] == 'provvisorio' else ''}")
        ita = [a for a in lista if info[a["pid"]]["nocs"].most_common(1)[0][0] == "ITA"]
        for a in ita[:3]:
            log(f"  🇮🇹 {info[a['pid']]['nomi'].most_common(1)[0][0]}: {a['elo']:.0f} "
                f"({lista.index(a) + 1}°)")
        log("")

    # --- Athletes
    esiti, bandiere = {}, {}
    if not args.da_csv:
        athletes, nuove_mancanti, bandiere = leggi_athletes()
        log(f"Athletes con Sport = {SPORT_ATHLETES}: {len(athletes)}"
            + (" ← nessuna riga: controllare il valore di Sport [DA VERIFICARE]" if not athletes else ""))
        esiti = abbina({p: a for p, a in A.items() if a["livello"] != "nascosto"}, info, athletes)
        conta = Counter(e[0] for e in esiti.values())
        log(f"Abbinamento (solo ELO mostrati): abbinati {conta['abbinato']} · incerti {conta['incerto']} · "
            f"da creare {conta['da creare']}")
        if nuove_mancanti:
            log(f"Colonne non ancora presenti in Athletes: {', '.join(nuove_mancanti)} "
                f"→ nessuna scrittura in Athletes (servono il permesso e i nomi di Gualtiero)")
        if not dry and not nuove_mancanti:
            scritte = errori = 0
            for pid, (esito, riga, _) in esiti.items():
                if esito != "abbinato":
                    continue
                try:
                    aggiorna_riga(riga, {"ELO Surf": round(A[pid]["elo"]), "ID WSL": info[pid]["id_wsl"]})
                    scritte += 1
                except RuntimeError as e:
                    errori += 1
                    log(f"  ! {riga['nome']}: {e}")
                time.sleep(0.35)
            log(f"Righe di Athletes aggiornate: {scritte} · errori {errori}")
    else:
        log("Collaudo da CSV: Athletes non letto.")

    # --- file
    scrivi_csv("surfing_elo_classifica.csv",
               ["Genere", "Surfista", "NOC", "ID WSL", "ELO", "Livello", "Massimo", "Heat", "Heat vinte",
                "Confronti", "Confronti vinti", "Gare", "Ultima heat", "Athletes"],
               [[info[p]["gender"], info[p]["nomi"].most_common(1)[0][0], info[p]["nocs"].most_common(1)[0][0],
                 info[p]["id_wsl"], round(a["elo"]), a["livello"], round(a["max"]), a["n"], a["vinte"],
                 a["confronti"], a["battuti"], a["n_gare"], a["ultima"], esiti.get(p, ("",))[0]]
                for p, a in sorted(A.items(), key=lambda x: (info[x[0]]["gender"], -x[1]["elo"]))])
    scrivi_csv("surfing_elo_simili.csv", ["Nome ISA", "NOC", "Nome WSL", "ID WSL", "Somiglianza"], simili)
    for esito, nome_f in (("abbinato", "abbinati"), ("incerto", "incerti"), ("da creare", "da_creare")):
        scrivi_csv(f"surfing_elo_{nome_f}.csv", ["Surfista", "NOC", "Genere", "ELO", "Riga Athletes", "Nota"],
                   [[info[p]["nomi"].most_common(1)[0][0], info[p]["nocs"].most_common(1)[0][0],
                     info[p]["gender"], round(A[p]["elo"]), (e[1] or {}).get("nome", ""), e[2]]
                    for p, e in esiti.items() if e[0] == esito])
    n_at, n_h = salva_performance(A, info, esiti, tutte, oggi, bandiere)
    log(f"surfing-performance.json: {n_at} surfisti, {n_h} heat, "
        f"{os.path.getsize('surfing-performance.json') // 1024} KB")
    log(f"Durata: {minuti():.1f} minuti")
    Path("rapporto_elo_surfing.txt").write_text("\n".join(_righe_log) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
