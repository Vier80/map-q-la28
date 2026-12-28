#!/usr/bin/env python3
"""ELO Skateboarding (Park e Street, scheda 92 §10) – repo map-q-la28 · versione 0.1 del 28/12/2026

Che cosa fa
-----------
1. Legge da Notion le righe del db "Agente Skateboarding" (una riga per skater e per gara).
2. Per ogni gara, specialità e genere costruisce UNA classifica, nell'ordine della colonna "Posizione".
   Chi non ha la Posizione (non partito) non conta. Chi si è qualificato a un turno e poi non è partito ha
   Stato DNS ma anche la Posizione: conta, perché il posto in classifica se l'è guadagnato.
   I punteggi NON si usano: la scala della Street League è diversa da quella di World Skate.
3. Calcola l'ELO con il metodo del tiro, del trampolino e dei tuffi (schede 60, 81 e 89):
     - 4 ELO separati: Park e Street, uomini e donne; partenza 1500;
     - ogni classifica = confronti a coppie: chi è davanti "batte" chi è dietro, a pari posto è un pareggio;
     - variazione = K / (N − 1) × somma di (risultato − atteso) contro gli altri N − 1, con K = K base ×
       peso della gara (vedi COEFF_GARA e COEFF_SPECIALI);
     - tutti i rating di una classifica si aggiornano INSIEME, partendo dai valori di prima della gara;
     - nuovi: K × 1,5 nelle prime 3 gare;
     - inattività: 6 mesi interi senza effetto, poi −2% al mese della distanza da 1500.
4. Riconosce la stessa persona anche se il nome è scritto in modi diversi: i PDF non hanno un codice atleta
   (vedi "riconosci_persone"). Tutte le unioni fatte sono elencate nel rapporto.
5. Misura quanto bene l'ELO prevede l'ordine delle classifiche e confronta diversi valori di K.
6. Abbina ogni skater a una pagina di Athletes (Sport = Skateboarding) CON LA STESSA DISCIPLINA:
   ABBINATI / DA CREARE / INCERTI. Lo script NON crea pagine.
7. In "Solo prova" (DRY_RUN=true) non scrive nulla su Notion: rapporto, elenchi CSV e json.
8. Nel lancio vero scrive in Athletes, SOLO per gli abbinati, la proprietà "ELO Skate": è l'ELO della
   disciplina di quella pagina, solo se mostrato (da 3 gare). Salva anche skateboarding-elo.json per le
   pagine HTML (skateboarding.json, della simulazione dei qualificati, NON viene toccato).

REGOLA FONDAMENTALE: nessuna operazione su Athletes elimina o sovrascrive dati già inseriti.
La funzione `aggiorna_riga` blocca qualsiasi colonna diversa da "ELO Skate".

Uso
---
  NOTION_TOKEN=... DRY_RUN=true python elo_skateboarding.py          Solo prova
  NOTION_TOKEN=... DRY_RUN=false python elo_skateboarding.py         lancio vero
  python elo_skateboarding.py --da-raw skateboarding_raw.json        collaudo con dati salvati (non tocca Notion)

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
DS_SKATE = "443f48c9-aad9-8107-99fa-000b7623fb45"       # data source del db "Agente Skateboarding"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"    # data source del db Athletes
NOMI_DB = {DS_SKATE: "Agente Skateboarding", DS_ATHLETES: "Athletes"}

# Nomi ESATTI delle colonne del db Agente Skateboarding (scheda 92 §7.1)
COL_T = {"uid": "ID univoco", "nome": "Skater", "noc": "NOC", "gender": "Gender", "spec": "Specialità",
         "pos": "Posizione", "stato": "Stato", "fase": "Fase raggiunta", "torneo": "Torneo",
         "livello": "Livello", "data": "Data"}
# Nomi ESATTI delle proprietà di Athletes
COL_A = {"nome": "Cognome e Nome", "sport": "Sport", "noc": "NOC", "disc": "Disciplina"}
COL_ELO = "ELO Skate"                # proprietà nuova: in "Solo prova" può ancora mancare
SCRIVIBILI = {COL_ELO}               # valore calcolato, appartiene allo script

# (Specialità, Gender) del db -> (nome italiano, Disciplina di Athletes)
PROVE = {
    ("Park", "Men"): ("Park uomini", "Men's Park"),
    ("Park", "Women"): ("Park donne", "Women's Park"),
    ("Street", "Men"): ("Street uomini", "Men's Street"),
    ("Street", "Women"): ("Street donne", "Women's Street"),
}
SIGLA_PROVA = {"Park": "PARK", "Street": "STREET"}

# --- regole di calcolo (scheda 92 §10) ---
ELO_PARTENZA = 1500
K_BASE = 192                  # scelto dopo la prova sui dati veri (scheda 92 §10.2)
COEFF_GARA = {"Giochi Olimpici": 1.5, "Campionati del Mondo": 1.25, "Olympic Qualifier Series": 1.25,
              "Coppa del Mondo": 1.0, "Street League": 1.0, "Campionati continentali": 0.9, "Giochi multisport": 0.9}
# Gare che pesano in modo diverso dal loro Livello: si riconoscono dalla sigla nell'ID univoco (senza l'anno)
COEFF_SPECIALI = {"CAC": 0.6, "SAG": 0.6, "MED": 0.6,    # Centroamericani, Sudamericani, Mediterraneo: peso basso (D4)
                  "YOG": 0.6}                            # Olimpiadi giovanili: 12 skater per gara, un solo turno d'età
MOLT_NUOVO = 1.5              # K × 1,5 ...
PRIME_GARE = 3                # ... nelle prime 3 gare di uno skater
MESI_SENZA_EFFETTO = 6        # inattività: 6 mesi interi senza effetto...
CALO = 0.02                   # ... poi -2% al mese della distanza da 1500
SOGLIA_MOSTRA = 3             # da 3 gare l'ELO è "provvisorio"
SOGLIA_STABILE = 6            # da 6 gare è "stabile"
DATA_VERIFICA = "2026-03-01"  # da qui si misura la bontà delle previsioni (le gare prima servono da rodaggio)

# Stessa persona con due grafie che le regole automatiche non uniscono: (Gender, NOC, grafia, grafia)
STESSA_PERSONA = [
    ("Men", "USA", "JEANGAGLIARDI Julian", "AGLIARDI Julian"),          # cognome completo: Jeang-Agliardi (oro a Dakar 2026)
    ("Men", "COL", "GONZALEZ ORTIZ JC", "GONZALEZ Jhancarlos"),
    ("Men", "COL", "GONZALEZ ORTIZ JC", "GONZALEZ Jhanka"),              # soprannome di Jhancarlos
    ("Men", "COL", "GONZALEZ Jhancarlos", "GONZALEZ Jhanka"),
    ("Men", "PER", "TUESTA MOTA Deivid", "TUESTA Deyvid"),
    ("Men", "PUR", "LAVALLEE Gabriel", "LAVALLEE Gabi"),
    ("Men", "SWE", "KROON Kristoffer", "KROON Koffe"),
    ("Men", "ARG", "MATEOS Juan Pablo", "MATEOS Juampi"),
    ("Men", "GRE", "CHOULIARAS Athanasios", "CHOULIARAS Thanos"),
    ("Men", "MEX", "RUIZ Daniel", "RUIZ Danny"),
    ("Men", "NZL", "TEMARA Gabriel", "TEMARA Gabby"),
    ("Men", "TPE", "YU Yi Che", "YU YiChe"),
    ("Men", "ALG", "CRAMER LAROUSSI Deniel", "LAROUSSI Deniel Paul"),
    ("Women", "BRA", "MAZETTO Gabriela", "MAZETTO Gabi"),
    ("Women", "BRA", "SOUZA Maria Eduarda", "RIBEIRO Duda"),              # Maria Eduarda «Duda» Ribeiro
    ("Women", "BRA", "RIBEIRO M. Eduarda", "RIBEIRO Duda"),
    ("Women", "BRA", "SOUZA Maria Eduarda", "RIBEIRO M. Eduarda"),
    ("Women", "MEX", "CABRERA ORNELAS Maria Jose", "CABRERA Majo"),
    ("Women", "HKG", "WONG Yi Huen", "WONG Yihuen"),
    ("Women", "POR", "OLIVEIRA MAMODEIRO RIBEIR Matilde", "RIBEIRO Matilde"),
    ("Women", "POR", "OLIVEIRA MAMODEIRO RIBEIR Matilde", "RIBEIRO Mati"),
    ("Women", "POR", "RIBEIRO Matilde", "RIBEIRO Mati"),
]
# Persone DIVERSE con nomi simili, da non unire mai: (Gender, NOC, grafia, grafia)
PERSONE_DIVERSE = []
# Stessa persona con due NOC nei risultati: (Gender, nome, NOC nei risultati, NOC da usare)
STESSO_NOC = []

TITOLI = {"WC", "OLY", "OC", "EC"}
TRASCRIZIONI = {"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH"}

PAUSA_NOTION = 0.35
LIMITE_NOTION = 10000
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI", "").strip() or 50)

FILE_JSON = CARTELLA / "skateboarding-elo.json"
FILE_RAW = CARTELLA / "skateboarding_raw.json"
FILE_RAPPORTO = CARTELLA / "rapporto_elo_skateboarding.txt"
CSV_ABBINATI = CARTELLA / "skateboarding_elo_abbinati.csv"
CSV_DA_CREARE = CARTELLA / "skateboarding_elo_da_creare.csv"
CSV_INCERTI = CARTELLA / "skateboarding_elo_incerti.csv"


# ====================================================================== LOG
_righe_log = []


def log(testo=""):
    """Stampa a video e conserva la riga per rapporto_elo_skateboarding.txt."""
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
    """Righe del db Agente Skateboarding, lette a blocchi (Specialità × Gender) e DUE volte in due ordini diversi:
    a volte Notion nasconde qualche riga, e quali dipende dall'ordine (README, regola 12)."""
    props = schema(DS_SKATE)
    mancanti = [c for c in COL_T.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db "Agente Skateboarding" non trovo le colonne: {", ".join(mancanti)}')
    pagine = {}
    for spec, gender in PROVE:
        filtro = {"and": [{"property": COL_T["spec"], "select": {"equals": spec}},
                          {"property": COL_T["gender"], "select": {"equals": gender}}]}
        for ordine in ({"property": COL_T["uid"], "direction": "ascending"},
                       {"timestamp": "created_time", "direction": "ascending"}):
            for pg in interroga(DS_SKATE, filtro, f"Agente Skateboarding, {spec} {gender}", ordine):
                pagine[pg["id"]] = {k: valore(pg["properties"].get(c)) for k, c in COL_T.items()}
    return list(pagine.values())


def leggi_athletes():
    """Pagine dello skateboard del db Athletes (Sport = Skateboarding). Restituisce (pagine, la proprietà ELO esiste?)."""
    props = schema(DS_ATHLETES)
    mancanti = [c for c in COL_A.values() if c not in props]
    if mancanti:
        sys.exit(f'ERRORE: nel db Athletes non trovo le colonne: {", ".join(mancanti)}')
    atleti = []
    for pg in interroga(DS_ATHLETES, {"property": COL_A["sport"], "select": {"equals": "Skateboarding"}},
                        "Athletes, Sport = Skateboarding"):
        p = pg["properties"]
        atleti.append({"page": pg["id"].replace("-", ""), "nome": valore(p.get(COL_A["nome"])) or "",
                       "noc": valore(p.get(COL_A["noc"])) or "", "disc": valore(p.get(COL_A["disc"])) or [],
                       "elo": valore(p.get(COL_ELO)),
                       "pass": valore(p.get("🎟️Pass LA28")) or ""})     # solo lettura
    return atleti, props.get(COL_ELO, {}).get("type") == "number"


def aggiorna_riga(atleta, nuovi):
    """Scrive in una pagina ESISTENTE di Athletes. Rifiuta qualsiasi colonna diversa da "ELO Skate"."""
    for col in nuovi:
        if col not in SCRIVIBILI:
            raise RuntimeError(f"tentativo di scrivere la colonna non ammessa '{col}': bloccato")
    chiama("PATCH", f"pages/{atleta['page']}", {"properties": {c: {"number": v} for c, v in nuovi.items()}})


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


def parola_simile(a, b, soglia=0.85):
    """Stessa parola, abbreviazione («A» = «ANGELINA»), parola tagliata («SING» = «SINGH») o refuso."""
    if a == b:
        return True
    corta, lunga = sorted((a, b), key=len)
    if (len(corta) == 1 or len(corta) >= 3) and lunga.startswith(corta):
        return True
    return len(corta) >= 5 and difflib.SequenceMatcher(None, a, b).ratio() >= soglia


def nomi_simili(n1, n2, soglia=0.85):
    """Due nomi (tuple di parole) probabilmente della stessa persona: tutte le parole del più corto si
    ritrovano nel più lungo, con al massimo UNA parola scritta in modo un po' diverso."""
    if n1 == n2:
        return True
    corto, lungo = sorted((list(n1), list(n2)), key=len)
    if len(corto) < 2:
        return False
    rimaste, da_cercare = list(lungo), []
    for p in corto:                              # prima le parole identiche...
        if p in rimaste:
            rimaste.remove(p)
        else:
            da_cercare.append(p)
    if len(da_cercare) > 1 or len(da_cercare) == len(corto):
        return False
    return all(any(parola_simile(p, q, soglia) for q in rimaste) for p in da_cercare)   # ...poi quella diversa


def codice_noc(valore_noc):
    """'🇮🇹ITA' -> 'ITA'."""
    m = re.search(r"([A-Z]{2,3})$", valore_noc or "")
    return m.group(1) if m else ""


# ====================================================================== PERSONE E CLASSIFICHE
def riconosci_persone(righe):
    """I PDF non hanno un codice atleta e scrivono lo stesso nome in modi diversi: «LAVALLEE Gabi» e
    «LAVALLEE Gabriel», «LIN Yi Fan» e «Yi-Fan LIN», nomi completi e nomi accorciati.

    Dentro lo stesso genere e lo stesso NOC unisco i nomi simili, ma solo se nel gruppo il nome
    più lungo somiglia a TUTTI gli altri: così un nome corto («ROSSI Al») non può incollare due persone diverse.
    Restituisce ({(genere, NOC, parole): persona}, gruppi uniti, gruppi dubbi lasciati separati)."""
    grafie = defaultdict(lambda: defaultdict(Counter))          # (genere, NOC) -> parole del nome -> grafie
    for r in righe:
        grafie[(r["gender"], r["noc"])][parole_nome(r["nome"])][r["nome"]] += 1
    forzati = {(g, noc, frozenset((parole_nome(a), parole_nome(b)))) for g, noc, a, b in STESSA_PERSONA}
    diverse = {(g, noc, frozenset((parole_nome(a), parole_nome(b)))) for g, noc, a, b in PERSONE_DIVERSE}
    persone, unioni, dubbi = {}, [], []
    for (g, noc), nomi in sorted(grafie.items()):
        def uguali(a, b):
            coppia = (g, noc, frozenset((a, b)))
            return coppia in forzati or (nomi_simili(a, b) and coppia not in diverse)
        restanti = sorted(nomi)
        while restanti:
            gruppo, coda = [], [restanti.pop(0)]
            while coda:                                         # tutti i nomi collegati tra loro
                a = coda.pop()
                gruppo.append(a)
                vicini = [b for b in restanti if uguali(a, b)]
                restanti = [b for b in restanti if b not in vicini]
                coda += vicini
            testo = [max(nomi[a], key=lambda n: (nomi[a][n], n)) for a in gruppo]
            massimo = max(len(a) for a in gruppo)
            if len(gruppo) > 1 and not any(len(a) == massimo and all(uguali(a, b) for b in gruppo) for a in gruppo):
                dubbi.append(f"{noc}, {g}: " + " / ".join(testo))
                for a in gruppo:
                    persone[(g, noc, a)] = f"{g}:{noc}:{' '.join(a)}"
                continue
            if len(gruppo) > 1:
                unioni.append(f"{noc}, {g}: " + " = ".join(sorted(testo, key=len, reverse=True)))
            codice = f"{g}:{noc}:{' '.join(max(gruppo, key=lambda a: (len(a), a)))}"
            for a in gruppo:
                persone[(g, noc, a)] = codice
    return persone, unioni, dubbi


def coefficiente(livello, gara):
    """Peso della gara: dal Livello, tranne le gare di COEFF_SPECIALI («CAC26» -> «CAC»)."""
    return COEFF_SPECIALI.get(re.sub(r"\d.*$", "", gara), COEFF_GARA[livello])


def prepara_righe(grezze):
    """Controlla le righe lette. Restituisce (righe utili, scarti per motivo)."""
    righe, scarti, visti = [], Counter(), set()
    for r in grezze:
        parti = (r.get("uid") or "").split("|")
        if len(parti) != 5 or parti[0] != "SKB":
            scarti["ID univoco illeggibile"] += 1
        elif r["uid"] in visti:
            scarti["ID univoco ripetuto (contato una volta)"] += 1
        elif (r.get("spec"), r.get("gender")) not in PROVE:
            scarti[f"prova sconosciuta: '{r.get('spec')}' '{r.get('gender')}'"] += 1
        elif r.get("livello") not in COEFF_GARA:
            scarti[f"Livello sconosciuto: '{r.get('livello')}'"] += 1
        elif not isinstance(r.get("pos"), (int, float)):
            scarti[f"senza Posizione (Stato {r.get('stato') or 'vuoto'})"] += 1
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", r.get("data") or ""):
            scarti["data mancante"] += 1
        elif not parole_nome(r.get("nome")):
            scarti["nome vuoto"] += 1
        else:
            visti.add(r["uid"])
            noc = (r.get("noc") or "").strip().upper()
            for g, nome, vecchio, nuovo in STESSO_NOC:
                if (r["gender"], noc) == (g, vecchio) and parole_nome(r["nome"]) == parole_nome(nome):
                    noc = nuovo
            righe.append({**r, "gara": parti[1], "pos": int(r["pos"]), "noc": noc})
    return righe, scarti


def costruisci_gare(righe, persone):
    """Una classifica per gara, specialità e genere. Chiave di uno skater: (Specialità, Gender, persona)."""
    gruppi, grafie = defaultdict(list), defaultdict(Counter)
    for r in righe:
        gruppi[(r["gara"], r["spec"], r["gender"])].append(r)
    classifiche = []
    for (gara, spec, gender), rr in gruppi.items():
        rr.sort(key=lambda r: r["pos"])
        elenco, viste = [], set()
        for r in rr:
            p = persone[(gender, r["noc"], parole_nome(r["nome"]))]
            grafie[p][r["nome"]] += 1
            k = (spec, gender, p)
            if k in viste:
                log(f"ATTENZIONE: {r['nome']} compare due volte in {r['torneo']}: tengo la posizione migliore")
                continue
            viste.add(k)
            elenco.append((k, r["pos"], r))
        if len(elenco) < 2:
            continue
        torneo, livello = rr[0].get("torneo") or gara, rr[0]["livello"]
        classifiche.append({"id": f"{gara}|{SIGLA_PROVA[spec]}|{gender}", "prova": (spec, gender), "torneo": torneo,
                            "livello": livello, "coeff": coefficiente(livello, gara),
                            "data": max(r["data"] for r in rr), "elenco": elenco})
    classifiche.sort(key=lambda c: (c["data"], c["id"]))
    return classifiche, grafie


def possibili_doppi(persone, grafie):
    """Persone rimaste separate con nomi che si somigliano: stesso nome e NOC diverso, oppure stesso NOC e
    almeno due parole in comune. Solo un elenco da guardare a occhio."""
    trovati, elenco = [], sorted(set(persone.values()))
    for i, a in enumerate(elenco):
        ga, na, pa = a.split(":", 2)
        for b in elenco[i + 1:]:
            gb, nb, pb = b.split(":", 2)
            if ga != gb:
                continue
            comuni = set(pa.split()) & set(pb.split())
            if pa == pb or (na == nb and len([c for c in comuni if len(c) > 3]) >= 2):
                trovati.append(f"{max(grafie[a], key=len)} ({na}) / {max(grafie[b], key=len)} ({nb})")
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


def calcola_elo(classifiche, oggi, k_base=K_BASE, usa_coeff=True, molt_nuovo=MOLT_NUOVO, speciali=None,
                verifica_da=None):
    """ELO di tutti gli skater, classifica dopo classifica. «speciali»: pesi diversi per Livello, solo per le prove.
    Restituisce (E: chiave -> scheda, statistiche delle previsioni per specialità)."""
    E = {}
    prev = {t: {"n": 0, "giuste": 0.0, "brier": 0.0, "logloss": 0.0} for t in SIGLA_PROVA}
    for cl in classifiche:
        coeff = (speciali or {}).get(cl["livello"], cl["coeff"]) if usa_coeff else 1.0
        schede = []
        for k, pos, r in cl["elenco"]:
            e = E.get(k)
            if e is None:
                partenza = float(ELO_PARTENZA)
                e = E[k] = {"rating": partenza, "n": 0, "ultima": None, "storico": [],
                            "max": partenza, "miglior_pos": None, "vittorie": 0, "podi": 0, "finali": 0,
                            "nome": "", "noc": ""}
            e["rating"] = con_inattivita(e["rating"], e["ultima"], cl["data"])
            schede.append((e, pos, r))
        N = len(schede)
        R = [e["rating"] for e, _, _ in schede]               # rating PRIMA della gara
        P = [pos for _, pos, _ in schede]
        if verifica_da and cl["data"] >= verifica_da:
            v = prev[cl["prova"][0]]
            esperti = [i for i in range(N) if schede[i][0]["n"] >= SOGLIA_MOSTRA]
            for x, i in enumerate(esperti):
                for j in esperti[x + 1:]:                     # i è arrivato davanti a j
                    if P[i] == P[j]:
                        continue
                    atteso = 1 / (1 + 10 ** ((R[j] - R[i]) / 400))
                    v["n"] += 1
                    v["giuste"] += 1 if atteso > 0.5 else (0.5 if atteso == 0.5 else 0)
                    v["brier"] += (1 - atteso) ** 2
                    v["logloss"] += -math.log(max(atteso, 1e-9))
        nuovi = []
        for i in range(N):
            somma = 0.0
            for j in range(N):
                if i != j:
                    s = 1.0 if P[i] < P[j] else (0.5 if P[i] == P[j] else 0.0)
                    somma += s - 1 / (1 + 10 ** ((R[j] - R[i]) / 400))
            k = k_base * coeff * (molt_nuovo if schede[i][0]["n"] < PRIME_GARE else 1.0)
            nuovi.append(R[i] + k / (N - 1) * somma)
        for (e, pos, r), nuovo in zip(schede, nuovi):
            e["rating"] = nuovo
            e["max"] = max(e["max"], nuovo)
            e["n"] += 1
            e["ultima"] = cl["data"]
            e["miglior_pos"] = pos if e["miglior_pos"] is None else min(e["miglior_pos"], pos)
            e["vittorie"] += 1 if pos == 1 else 0
            e["podi"] += 1 if pos <= 3 else 0
            e["finali"] += 1 if r.get("fase") == "Finale" else 0
            e["noc"] = r["noc"]
            if len(r["nome"]) > len(e["nome"]):                # tengo la grafia più completa
                e["nome"] = r["nome"]
            e["storico"].append([cl["data"], round(nuovo), cl["id"], pos, N])
    for e in E.values():
        e["elo"] = con_inattivita(e["rating"], e["ultima"], oggi.isoformat())
        e["livello"] = livello_elo(e["n"])
    return E, prev


def testo_previsioni(prev):
    parti = []
    for tipo, v in prev.items():
        parti.append(f"{tipo}: {v['n']} confronti, favorito davanti {100 * v['giuste'] / v['n']:.1f}%, "
                     f"Brier {v['brier'] / v['n']:.4f}, log-loss {v['logloss'] / v['n']:.4f}"
                     if v["n"] else f"{tipo}: nessun confronto")
    return " · ".join(parti)


# ====================================================================== ABBINAMENTO CON ATHLETES
def prova_giusta(pagina, spec, gender):
    """La pagina ha la Disciplina di questa prova?"""
    return PROVE[(spec, gender)][1] in pagina["disc"]


def abbina(E, grafie, athletes):
    """Divide gli skater in abbinati / da creare / incerti. Una pagina di Athletes vale per UNA disciplina:
      1. una sola pagina con quella Disciplina, lo stesso nome e lo stesso NOC, oppure NOC vuoto -> abbinato
         (un nome identico vince su uno solo simile);
      2. più candidati, oppure stesso nome ma NOC diverso -> incerto;
      3. nessuna pagina somigliante -> da creare."""
    for r in athletes:
        r["_nome"], r["_codice"] = parole_nome(r["nome"]), codice_noc(r["noc"])

    def quasi(a, b):
        """Un po' più tollerante che tra i risultati: qui la Disciplina e il NOC restringono già la scelta e in
        Athletes ci può essere qualche refuso."""
        return nomi_simili(a, b, soglia=0.8)

    def uguale(persona, pagina, confronto):
        return any(confronto(parole_nome(g), pagina["_nome"]) for g in grafie[persona])

    esiti, per_pagina = {}, defaultdict(list)
    for k, e in E.items():
        spec, gender, persona = k
        pagine = [r for r in athletes if prova_giusta(r, spec, gender)]
        esatte = [r for r in pagine if uguale(persona, r, lambda a, b: a == b)]
        simili = [r for r in pagine if r not in esatte and uguale(persona, r, quasi)]
        buone = [r for r in esatte if r["_codice"] in ("", e["noc"])]
        come = "nome"
        if not buone:
            buone, come = [r for r in simili if r["_codice"] in ("", e["noc"])], "nome quasi uguale"
        if len(buone) == 1:
            r = buone[0]
            esiti[k] = {"esito": "abbinato", "page": r["page"], "candidati": buone,
                        "motivo": come + (" + NOC" if r["_codice"] else " (NOC vuoto in Athletes)")}
            per_pagina[r["page"]].append(k)
        elif buone or esatte:
            cand = buone or esatte
            esiti[k] = {"esito": "incerto", "page": None, "candidati": cand,
                        "motivo": "; ".join(f"{r['nome']}, NOC {r['_codice'] or 'vuoto'}" for r in cand[:4])}
        else:
            esiti[k] = {"esito": "da creare", "page": None, "motivo": "nessuna pagina somigliante", "candidati": []}
    for chiavi in per_pagina.values():                         # due skater sulla STESSA pagina: nessuna è certa
        if len(chiavi) > 1:
            esatte = [k for k in chiavi if not esiti[k]["motivo"].startswith("nome quasi")]
            for k in chiavi:
                if esatte != [k]:
                    esiti[k].update(esito="incerto", page=None, motivo=f"{len(chiavi)} nomi per la stessa pagina")
    return esiti


def altre_prove(pagina, E, grafie):
    """Per una pagina senza gare in quella disciplina (o senza Disciplina): in quali prove ha gareggiato?"""
    trovate = []
    for (spec, gender, p), e in E.items():
        if pagina["_codice"] in ("", e["noc"]) and any(nomi_simili(parole_nome(g), pagina["_nome"]) for g in grafie[p]):
            trovate.append(f"{PROVE[(spec, gender)][0]} ({e['noc']}, {e['n']} gare, ELO {e['elo']:.0f})")
    return ", ".join(trovate)


# ====================================================================== USCITE
def nome_athletes(nome):
    """'GONZALEZ Jhancarlos' -> 'Jhancarlos GONZALEZ' (formato di Athletes)."""
    parole = nome.split()
    cognome = [p for p in parole if len(p) > 1 and p.upper() == p]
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


def stampa_classifiche(E, quanti=10):
    log("\n" + "=" * 78)
    log(f"CLASSIFICHE ELO (primi {quanti} per prova, solo ELO mostrati; più tutti gli italiani)")
    log("=" * 78)
    for prova, (breve, _) in PROVE.items():
        tutte = [e for k, e in E.items() if k[:2] == prova]
        lista = sorted((e for e in tutte if e["livello"] != "nascosto"), key=lambda e: -e["elo"])
        log(f"\n{breve}  ({len(lista)} con ELO mostrato su {len(tutte)})")
        for i, e in enumerate(lista, 1):
            ita = e["noc"] == "ITA"
            if i <= quanti or ita:
                log(f"  {i:>3}. {e['nome'][:58]:<58} {e['noc']:<4} {e['elo']:5.0f}  {e['n']:>2} gare, "
                    f"migliore {e['miglior_pos']}°{tag(e)}{'  ← Italia' if ita else ''}")
        for e in sorted((e for e in tutte if e["livello"] == "nascosto" and e["noc"] == "ITA"),
                        key=lambda e: -e["elo"]):
            log(f"    –  {e['nome'][:58]:<58} {e['noc']:<4} {e['elo']:5.0f}  {e['n']:>2} gare{tag(e)}  ← Italia")


def salva_elenchi(E, esiti, per_page):
    """Tre CSV: abbinati, da creare, incerti (prima chi ha più gare)."""
    def base(k):
        e = E[k]
        return [e["nome"], e["noc"], PROVE[k[:2]][0], round(e["elo"]), e["n"], e["livello"]]
    intest = ["Nome nei risultati", "NOC", "Prova", "ELO", "Gare", "Livello"]

    def elenco(esito):
        return sorted((k for k, x in esiti.items() if x["esito"] == esito), key=lambda k: (-E[k]["n"], -E[k]["elo"]))
    ab, dc, inc = elenco("abbinato"), elenco("da creare"), elenco("incerto")
    scrivi_csv(CSV_ABBINATI, intest + ["Pagina Athletes", "NOC Athletes", "Come", "Link"],
               [base(k) + [per_page[esiti[k]["page"]]["nome"], per_page[esiti[k]["page"]]["noc"],
                           esiti[k]["motivo"], link(esiti[k]["page"])] for k in ab])
    scrivi_csv(CSV_DA_CREARE, intest + ["Nome da scrivere in Athletes", "Disciplina"],
               [base(k) + [nome_athletes(E[k]["nome"]), PROVE[k[:2]][1]] for k in dc])
    scrivi_csv(CSV_INCERTI, intest + ["Motivo", "Link"],
               [base(k) + [esiti[k]["motivo"], " ".join(link(r["page"]) for r in esiti[k]["candidati"][:4])]
                for k in inc])
    return ab, dc, inc


def salva_json(E, esiti, classifiche, athletes, oggi):
    """skateboarding-elo.json: tutte le classifiche (con il podio) e tutti gli skater (con lo storico)."""
    per_page = {r["page"]: r for r in athletes}
    skater = []
    for k, e in sorted(E.items(), key=lambda x: -x[1]["elo"]):
        pagina = per_page.get(esiti[k]["page"] or "")
        skater.append({"nome": e["nome"], "noc": e["noc"], "gender": k[1], "prova": SIGLA_PROVA[k[0]],
                          "persona": k[2], "notion": esiti[k]["page"],
                          "pass": 1 if pagina and pagina["pass"] == "Q" else 0,
                          "elo": round(e["elo"]), "elo_max": round(e["max"]),
                          "livello": e["livello"], "gare": e["n"], "miglior_pos": e["miglior_pos"],
                          "vittorie": e["vittorie"], "podi": e["podi"], "finali": e["finali"],
                          "ultimo": e["ultima"], "storico": e["storico"]})
    dati = {"aggiornato": oggi.isoformat(),
            "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "coeff_gara": COEFF_GARA,
                       "coeff_speciali": COEFF_SPECIALI,
                       "nuovi": {"moltiplicatore": MOLT_NUOVO, "prime_gare": PRIME_GARE},
                       "inattivita": {"mesi_senza_effetto": MESI_SENZA_EFFETTO, "calo_mensile": CALO},
                       "soglia_provvisorio": SOGLIA_MOSTRA, "soglia_stabile": SOGLIA_STABILE},
            "gare": [{"id": c["id"], "torneo": c["torneo"], "livello": c["livello"], "coeff": c["coeff"],
                      "prova": SIGLA_PROVA[c["prova"][0]], "gender": c["prova"][1], "data": c["data"],
                      "partenti": len(c["elenco"]),
                      "podio": [[r["nome"], r["noc"]] for _, pos, r in c["elenco"] if pos <= 3]} for c in classifiche],
            "skater": skater}
    FILE_JSON.write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


# ====================================================================== MAIN
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con {righe, athletes} salvati: collaudo senza Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (di norma oggi)")
    args = ap.parse_args()
    solo_prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    oggi = dt.date.fromisoformat(args.oggi) if args.oggi else dt.date.today()
    log(f"ELO Skateboarding {VERSIONE} · {'SOLO PROVA: non scrivo nulla su Notion' if solo_prova else 'SCRITTURA su Notion'}"
        f" · data del calcolo {oggi.isoformat()}")

    # 1. lettura
    if args.da_raw:
        with open(args.da_raw, encoding="utf-8") as f:
            raw = json.load(f)
        grezze, athletes, colonna = raw["righe"], raw["athletes"], True
    else:
        grezze = leggi_righe()
        athletes, colonna = leggi_athletes()
        FILE_RAW.write_text(json.dumps({"righe": grezze, "athletes": athletes}, ensure_ascii=False), encoding="utf-8")
    if not colonna:
        testo = f'in Athletes manca la proprietà "{COL_ELO}" (tipo numero)'
        if not solo_prova:
            sys.exit(f"ERRORE: {testo}: va creata prima del lancio vero. Non ho scritto nulla.")
        log(f"Avviso: {testo}. Per la prova non serve.")
    log(f"Righe lette dal db Agente Skateboarding: {len(grezze)}")
    log(f"Pagine di Athletes con Sport = Skateboarding: {len(athletes)}")

    # 2. persone e classifiche
    righe, scarti = prepara_righe(grezze)
    if not righe:
        sys.exit("ERRORE: nessuna riga utile nel db Agente Skateboarding: mi fermo senza toccare nulla.")
    log(f"Righe usate: {len(righe)}")
    for motivo, n in scarti.most_common():
        log(f"  escluse {n}: {motivo}")
    persone, unioni, dubbi = riconosci_persone(righe)
    classifiche, grafie = costruisci_gare(righe, persone)
    log(f"Skater diversi: {len(set(persone.values()))} (nomi scritti in modi diversi uniti: {len(unioni)} gruppi)")
    for u in unioni:
        log(f"  · {u}")
    log(f"Gruppi dubbi lasciati separati: {len(dubbi)}")
    for d in dubbi:
        log(f"  · {d}")
    doppi = possibili_doppi(persone, grafie)
    log(f"Nomi che si somigliano, NON uniti (da guardare a occhio): {len(doppi)}")
    for d in doppi:
        log(f"  · {d}")
    log(f"\nClassifiche: {len(classifiche)} · piazzamenti: {sum(len(c['elenco']) for c in classifiche)}")
    pesi = {}
    for c in classifiche:
        pesi.setdefault(c["torneo"], [c["livello"], c["coeff"], 0])[2] += 1
    for t, (livello, coeff, n) in pesi.items():
        log(f"  peso {coeff} · {livello} · {n} classifiche · {t}")

    # 3. calcolo
    E, prev = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA)
    livelli = Counter(e["livello"] for e in E.values())
    log(f"Skater × specialità con un ELO: {len(E)} · stabili {livelli['stabile']} · "
        f"provvisori {livelli['provvisorio']} · non mostrati {livelli['nascosto']}")
    log("\n" + "=" * 78)
    log(f"BONTÀ DELLE PREVISIONI (gare dal {DATA_VERIFICA}, solo chi ha almeno {SOGLIA_MOSTRA} gare alle spalle)")
    log("=" * 78)
    log(f"  Regole attuali (K {K_BASE}): {testo_previsioni(prev)}")
    varianti = [(f"K {k}", {"k_base": k}) for k in (64, 96, 128, 160, 192, 224, 256, 320) if k != K_BASE]
    varianti += [("senza ×1,5 ai nuovi", {"molt_nuovo": 1.0}), ("senza pesi delle gare", {"usa_coeff": False}),
                 ("Street League 0,75", {"speciali": {"Street League": 0.75}}),
                 ("Street League 1,25", {"speciali": {"Street League": 1.25}})]
    for nome, opz in varianti:
        _, p = calcola_elo(classifiche, oggi, verifica_da=DATA_VERIFICA, **opz)
        log(f"  {nome:<22} {testo_previsioni(p)}")
    log("  (favorito davanti: più alto è meglio; Brier e log-loss: più bassi è meglio;"
        " a caso: 50%, Brier 0,25, log-loss 0,693)")

    # 4. abbinamento con Athletes
    esiti = abbina(E, grafie, athletes)
    per_page = {r["page"]: r for r in athletes}
    ab, dc, inc = salva_elenchi(E, esiti, per_page)

    def mostrato(k):
        return E[k]["livello"] != "nascosto"
    log("\n" + "=" * 78)
    log("ABBINAMENTO CON IL DB ATHLETES (Sport = Skateboarding, stessa Disciplina)")
    log("=" * 78)
    log(f"Abbinati: {len(ab)} ({dict(Counter(esiti[k]['motivo'] for k in ab))}); con ELO mostrato: "
        f"{sum(1 for k in ab if mostrato(k))}")
    for k in ab:
        if "quasi" in esiti[k]["motivo"]:
            log(f"  · quasi uguale: {E[k]['nome']} ({E[k]['noc']}) → {per_page[esiti[k]['page']]['nome']}")
    log(f"Da creare (lo script non li crea): {len(dc)}; con ELO mostrato: {sum(1 for k in dc if mostrato(k))}")
    log(f"Incerti: {len(inc)}")
    for k in inc:
        log(f"  · {E[k]['nome']} ({E[k]['noc']}, {PROVE[k[:2]][0]}) → {esiti[k]['motivo']}")
    usate = {esiti[k]["page"] for k in ab}
    libere = [r for r in athletes if r["page"] not in usate]
    log(f"Pagine di Athletes senza gare dal 2025 in quella disciplina: {len(libere)}")
    for r in libere:
        altrove = altre_prove(r, E, grafie)
        log(f"  · {r['nome']} ({r['noc'] or 'NOC vuoto'}, {', '.join(r['disc']) or 'senza Disciplina'})"
            + (f" → ha gare in: {altrove}" if altrove else ""))

    stampa_classifiche(E)
    salva_json(E, esiti, classifiche, athletes, oggi)
    log(f"\n{FILE_JSON.name}: {len(E)} skater × specialità, {len(classifiche)} classifiche")
    da_scrivere = [k for k in ab if mostrato(k) and per_page[esiti[k]["page"]]["elo"] != round(E[k]["elo"])]
    log(f'Pagine di Athletes in cui "{COL_ELO}" va scritto: {len(da_scrivere)}')
    if solo_prova:
        log("\nProva terminata: non è stato scritto nulla su Notion.")
        return 0

    # 5. scrittura (solo Athletes, solo "ELO Skate", solo abbinati con ELO mostrato)
    aggiornate = errori = 0
    for k in da_scrivere:
        if minuti() > TEMPO_MAX_MINUTI:
            log(f"ATTENZIONE: mi sono fermato dopo {TEMPO_MAX_MINUTI:.0f} minuti. Rilancia.")
            return 1
        riga = per_page[esiti[k]["page"]]
        try:
            aggiorna_riga(riga, {COL_ELO: round(E[k]["elo"])})
            aggiornate += 1
            time.sleep(PAUSA_NOTION)
        except RuntimeError as e:
            log(f"  Errore su {riga['nome']}: {e}")
            errori += 1
    log(f"Pagine aggiornate: {aggiornate} · già giuste: {sum(1 for k in ab if mostrato(k)) - len(da_scrivere)} · "
        f"errori: {errori} · minuti: {minuti():.1f}")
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
