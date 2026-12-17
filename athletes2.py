#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Athletes 2 · carica gli atleti dai risultati degli agenti – repo map-q-la28       versione 0.1 (17/12/2026)

CHE COSA FA
  1. Legge i 25 database dei risultati («Agente Judo», «Agente Vela», ...) e ricava l'elenco degli atleti:
     nome, NOC, sport, discipline disputate, codice della federazione.
  2. Legge Athletes (SOLO LETTURA) e ne prende UN SOLO dato: la data di nascita (DOB).
     Nome, NOC, Disciplina e codici di Athletes servono solo a riconoscere la persona giusta.
  3. SOLO nel lancio vero (DRY_RUN=false) scrive in «Athletes 2»: crea gli atleti che mancano e, in quelli
     che ci sono già, completa le celle vuote e aggiunge le discipline nuove. Non cancella mai nulla.

SICUREZZA: ATHLETES NON PUÒ ESSERE TOCCATO
  Tutte le chiamate a Notion passano da chiama(). Prima di ogni scrittura controlla_scrittura() verifica che la
  destinazione sia «Athletes 2»: qualunque altra scrittura ferma il programma.

REGOLE
  - Una riga per PERSONA. I doppi (badminton, tennistavolo, vela) e le staffette con i nomi dei componenti
    si dividono nelle singole persone. Fa eccezione il beach volley: la fonte dà solo i cognomi, quindi
    resta una riga per coppia, come in Athletes.
  - Le squadre nazionali senza nomi (es. scherma a squadre) non si scrivono.
  - Il NOC usa il valore esatto con la bandiera. Se il codice non esiste (AIN, UWW...), la cella resta vuota.
  - Disciplina usa solo opzioni già esistenti in Athletes: quelle che mancano finiscono nel rapporto.
  - DOB: se in Athletes ci sono più candidati con date diverse la cella resta vuota.
    Nel BMX, se in Athletes manca, si usa la data di nascita scritta dall'agente.

USO
  NOTION_TOKEN=... DRY_RUN=true SPORT=tutti python athletes2.py
Non servono librerie da installare. Se il tempo finisce basta rilanciare: riparte dagli atleti mancanti.
"""
import csv
import json
import os
import re
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CARTELLA = Path(__file__).resolve().parent
AVVIO = time.monotonic()
NOTION_VERSION = "2025-09-03"
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"     # SOLO LETTURA
DS_ATHLETES2 = "439f48c9-aad9-81ec-bf27-000b32e7ba50"    # l'unico database in cui si scrive
DS_NATIONS = "2c6f48c9-aad9-803e-aec2-000bfad9cd3a"      # solo lettura: bandiere che mancano in Athletes
TEMPO_MAX_MINUTI = float(os.getenv("TEMPO_MAX_MINUTI") or 320)
FINESTRA = 9000                # una ricerca di Notion dà al massimo 10.000 righe: dopo 9.000 si riparte
INTERVALLO = 0.36              # secondi tra due chiamate: Notion ne accetta circa 3 al secondo
NEUTRI = {"", "AIN", "UWW", "IJF", "NEU"}                # neutrali: possono essere atleti RUS o BLR
SENZA_NAZIONE = NEUTRI | {"EOR", "IRT", "TRT", "RTA", "BRT", "REF", "TRI"}      # e squadre dei rifugiati
OPERAI = 4                     # scritture in parallelo (il ritmo resta quello di INTERVALLO)

# ====================================================================== GLI AGENTI
G = {"Men": "Men's", "Women": "Women's"}
TIRO = {"ARM": "Men's 10m Air Rifle", "ARW": "Women's 10m Air Rifle", "R3PM": "Men's 50m Rifle 3 Positions",
        "R3PW": "Women's 50m Rifle 3 Positions", "APM": "Men's 10m Air Pistol", "APW": "Women's 10m Air Pistol",
        "RFPM": "Men's 25m Rapid Fire Pistol", "SPW": "Women's 25m Pistol", "TRM": "Men's Trap",
        "TRW": "Women's Trap", "SKM": "Men's Skeet", "SKW": "Women's Skeet", "ARMT": "10m Air Rifle Mixed Team",
        "APMT": "10m Air Pistol Mixed Team", "TRMT": "Trap Mixed Team", "SKMT": "Skeet Mixed Team"}
ARCO = {"Recurve Men": "Men's Recurve Individual", "Recurve Women": "Women's Recurve Individual",
        "Recurve Men Team": "Men's Recurve Team", "Recurve Women Team": "Women's Recurve Team",
        "Recurve Mixed Team": "Recurve Mixed team", "Compound Mixed Team": "Compound Mixed Team",
        "Compound Men": "Men's Compound Individual", "Compound Women": "Women's Compound Individual",
        "Compound Men Team": "Men's Compound Team", "Compound Women Team": "Women's Compound Team"}
ARMI = {"Fioretto": "Foil", "Spada": "Epee", "Sciabola": "Sabre"}
DOPPI = {"MS": "Men's Singles", "WS": "Women's Singles", "MD": "Men's Doubles", "WD": "Women's Doubles",
         "XD": "Mixed Doubles"}
STILI = {"Freestyle": "FS", "Greco-Roman": "GR", "Women's Wrestling": "WW"}


def due(nome="Player", noc="NOC", id_=None, membri=None):
    """Colonne di un db «incontro per incontro»: i due avversari."""
    return [(f"{nome} {n}", f"{noc} {n}", f"{id_} {n}" if id_ else None, f"{membri} {n}" if membri else None)
            for n in (1, 2)]


def con_genere(testo):
    return lambda r: f"{G[r['Gender']]} {testo}" if r.get("Gender") in G else None


# Per ogni agente:
#   sport    valore di Sport in Athletes                    ds       data source del db dei risultati
#   chi      (colonna nome, NOC, codice, componenti)        id       colonna di Athletes 2 per il codice (o None)
#   disc     funzione riga -> Disciplina come in Athletes   altre    altre colonne da leggere
#   tieni    righe da usare                                 nomecog  True se la fonte scrive «Nome Cognome»
#   id_membri colonna con i codici dei componenti           coppia   True = la coppia resta una riga sola
AGENTI = [
    dict(nome="Archery", sport="Archery", ds="42af48c9-aad9-8148-ae97-000b3be5fc93", id="ID WA",
         chi=due(id_="ID WA", membri="Componenti"), altre=["Categoria"], disc=lambda r: ARCO.get(r["Categoria"]),
         squadra=lambda r: "Team" in (r["Categoria"] or "")),
    dict(nome="Badminton", sport="Badminton", ds="9889a589-1e47-4b81-ae82-d8efe957296e", id="ID BWF",
         chi=due(id_="ID BWF"), altre=["Disciplina"], disc=lambda r: "🏸" + DOPPI.get(r["Disciplina"], "?")),
    dict(nome="Beach Volley", sport="Beachvolley", ds="436f48c9-aad9-814f-be91-000beaf74974", id=None, coppia=True,
         chi=due(nome="Coppia", id_="ID VIS"), disc=lambda r: f"Beach Volley {G.get(r['Gender'], '?')}"),
    dict(nome="BMX-Race", sport="Cycling", ds="430f48c9-aad9-812a-88d1-000b97829325", id=None,
         chi=[("Corridore", "NOC", None, None)], altre=["Data di nascita"], disc=con_genere("BMX Race")),
    dict(nome="Boxing", sport="Boxing", ds="42af48c9-aad9-8108-8b2d-000b69a15b00", id=None,
         chi=due(), altre=["Categoria"], disc=lambda r: r["Categoria"]),
    dict(nome="Canoe Slalom", sport="Canoe Slalom", ds="431f48c9-aad9-81d4-bc08-000b8e3582a8", id=None,
         chi=[("Atleta", "NOC", "ID ICF", None)], altre=["Specialità"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Specialità']}"),
    dict(nome="Cycling Track", sport="Cycling Track", ds="437f48c9-aad9-81b5-b41b-000bec95a1e0", id=None,
         chi=[("Corridore", "NOC", "ID UCI", "Componenti")], id_membri="ID UCI componenti", altre=["Specialità"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Specialità']}",
         squadra=lambda r: r["Specialità"] in ("Team Sprint", "Team Pursuit", "Madison")),
    dict(nome="Equestrian", sport="Equestrian", ds="42ff48c9-aad9-8117-9df7-000be12ea38b", id="ID FEI",
         chi=[("Cavaliere", "NOC", "ID FEI", None)], altre=["Disciplina", "Tipo"],
         tieni=lambda r: r["Tipo"] != "Squadra", disc=lambda r: f"{r['Disciplina']} Individual"),
    dict(nome="Judo", sport="Judo", ds="410f48c9-aad9-807c-a3ec-000b4d5ea2ab", id="ID IJF",
         chi=due(id_="ID IJF"), altre=["Categoria"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {(r['Categoria'] or '?').replace(' ', '')}"),
    dict(nome="MTB", sport="Cycling", ds="437f48c9-aad9-819a-98e1-000bfaf4a96e", id=None,
         chi=[("Corridore", "NOC", "ID UCI", None)], disc=con_genere("MTB Event")),
    dict(nome="Pentathlon", sport="Modern Pentathlon", ds="42bf48c9-aad9-813e-bca0-000b84c76db9", id=None,
         chi=[("Player", "NOC", "ID UIPM", None)], disc=con_genere("Modern Pentathlon")),
    dict(nome="Scherma", sport="Fencing", ds="09bfeb86-04dd-45cb-bebe-dfd277c75f1f", id="ID FIE",
         chi=due(id_="ID FIE"), altre=["Arma", "Gara"], tieni=lambda r: r["Gara"] != "Squadre",
         disc=lambda r: f"{G.get(r['Gender'], '?')} Individual {ARMI.get(r['Arma'], '?')}"),
    dict(nome="Shooting", sport="Shooting", ds="425f48c9-aad9-813e-a856-000b9c9c8a64", id="ID ISSF",
         chi=[("Nome", "NOC", "ID ISSF", "Membri")], id_membri="ID ISSF membri", altre=["ID univoco"],
         disc=lambda r: TIRO.get(((r["ID univoco"] or "").replace("\\", "").split("|") + [""])[1]),
         squadra=lambda r: r["Gender"] == "Mixed"),
    dict(nome="Sport Climbing", sport="Sport Climbing", ds="429f48c9-aad9-81ca-bd2c-000bcc149196", id="ID WC",
         chi=[("Player", "NOC", "ID WC", None)], altre=["Disciplina"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {r['Disciplina']}"),
    dict(nome="Squash", sport="Squash", ds="40ef48c9-aad9-805d-8f9a-000b9a77a7eb", id=None, nomecog=True,
         chi=due(), disc=con_genere("Squash")),
    dict(nome="Surfing", sport="Surfing", ds="436f48c9-aad9-81c5-ac29-000ba168bf3b", id="ID WSL", nomecog=True,
         chi=[("Surfista", "NOC", "ID WSL", None)], disc=con_genere("Surfing")),
    dict(nome="Taekwondo", sport="Taekwondo", ds="426f48c9-aad9-8149-9eee-000b90e77ef2", id="ID WT",
         un_codice=False, chi=due(id_="ID WT"), altre=["Categoria"],
         disc=lambda r: re.sub(r"^(Men|Women) ", r"\1's ", r["Categoria"] or "")),
    dict(nome="Tennis ATP", sport="Tennis", ds="438f48c9-aad9-8161-9f43-000b9b1462dd", id="ID ATP", nomecog=True,
         chi=due(id_="ID ATP"), disc=lambda r: "🎾Men's Singles"),
    dict(nome="Tennis WTA", sport="Tennis", ds="438f48c9-aad9-8115-8dff-000b31ede64b", id="ID TML", nomecog=True,
         chi=due(id_="ID TML"), disc=lambda r: "🎾Women's Singles"),
    dict(nome="Tennis Tavolo", sport="Table Tennis", ds="41df48c9-aad9-817f-98ea-000bc2c69bc1", id="ID ITTF",
         chi=due(id_="ID ITTF"), altre=["Disciplina"], disc=lambda r: "🏓" + DOPPI.get(r["Disciplina"], "?")),
    dict(nome="Trampoline", sport="Trampoline", ds="438f48c9-aad9-81d2-aca5-000b1646f0bc", id="ID FIG",
         chi=[("Ginnasta", "NOC", "ID FIG", None)], disc=lambda r: f"Trampoline {r['Gender']}"),
    dict(nome="Triathlon", sport="Triathlon", ds="437f48c9-aad9-8181-9c3c-000b14d5a39b", id=None,
         chi=[("Atleta", "NOC", "Codice WT", "Componenti")], id_membri="Codici componenti", altre=["Disciplina"],
         disc=lambda r: "3️⃣MixedRelay" if r["Disciplina"] == "Staffetta mista" else f"{G.get(r['Gender'], '?')} Triathlon",
         squadra=lambda r: r["Disciplina"] == "Staffetta mista"),
    dict(nome="Vela", sport="Sailing", ds="41bf48c9-aad9-814c-a19a-000b29ce3118", id="ID WS",
         chi=[("Timoniere", "NOC", "ID WS 1", None), ("Prodiere", "NOC", "ID WS 2", None)], altre=["Classe"],
         disc=lambda r: r["Classe"], data="Data fine", senza_genere=True),
    dict(nome="Weightlifting", sport="Weightlifting", ds="430f48c9-aad9-81ea-b859-000b7f75116d", id=None,
         chi=[("Atleta", "NOC", None, None)], altre=["Categoria"],
         disc=lambda r: re.sub(r"^(Men|Women) ", r"\1's ", r["Categoria"] or "")),
    dict(nome="Wrestling", sport="Wrestling", ds="40ef48c9-aad9-809e-995f-000b5420780c", id="ID UWW",
         chi=due(id_="ID UWW"), altre=["Categoria", "Stile"],
         disc=lambda r: f"{G.get(r['Gender'], '?')} {(r['Categoria'] or '?').replace(' ', '')} {STILI.get(r['Stile'], '?')}"),
]
COLONNE_ID = sorted({a["id"] for a in AGENTI if a["id"]})

_log, _blocco, _prossima = [], threading.Lock(), [0.0]
PAGINE_SCRIVIBILI = set()      # pagine lette da «Athletes 2»: le sole che si possono aggiornare


def log(testo=""):
    """Scrive nel log di GitHub e nel rapporto."""
    print(testo, flush=True)
    _log.append(str(testo))


def minuti():
    return (time.monotonic() - AVVIO) / 60


# ====================================================================== NOTION
def controlla_scrittura(metodo, percorso, corpo):
    """Lascia passare le letture e le scritture in «Athletes 2»; blocca tutto il resto."""
    if metodo == "GET" or (metodo == "POST" and re.fullmatch(r"data_sources/[0-9a-f-]+/query(\?.*)?", percorso)):
        return
    if metodo == "POST" and percorso == "pages" and (corpo or {}).get("parent", {}).get("data_source_id") == DS_ATHLETES2:
        return
    if metodo == "PATCH" and percorso.startswith("pages/") and percorso[6:] in PAGINE_SCRIVIBILI \
            and set(corpo or {}) == {"properties"}:
        return
    raise PermissionError(f"SCRITTURA BLOCCATA: {metodo} {percorso} non riguarda «Athletes 2».")


def chiama(metodo, percorso, corpo=None):
    """Chiamata all'API di Notion, con il ritmo giusto e nuovi tentativi se Notion è occupato."""
    controlla_scrittura(metodo, percorso, corpo)
    crea = metodo == "POST" and percorso == "pages"
    dati = json.dumps(corpo).encode() if corpo is not None else None
    for tentativo in range(7):
        with _blocco:                                  # una partenza ogni INTERVALLO secondi, anche in parallelo
            attesa = _prossima[0] - time.monotonic()
            _prossima[0] = max(_prossima[0], time.monotonic()) + INTERVALLO
        if attesa > 0:
            time.sleep(attesa)
        richiesta = urllib.request.Request(f"https://api.notion.com/v1/{percorso}", data=dati, method=metodo, headers={
            "Authorization": f"Bearer {os.environ['NOTION_TOKEN'].strip()}", "Notion-Version": NOTION_VERSION,
            "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                return json.load(risposta)
        except urllib.error.HTTPError as e:
            testo = e.read().decode(errors="replace")[:400]
            # una creazione si ripete solo con 429 (rifiutata di sicuro): altrimenti potrebbe nascere un doppione
            if tentativo < 6 and (e.code == 429 or (e.code >= 500 and not crea)):
                time.sleep(float(e.headers.get("Retry-After") or 2 ** tentativo))
                continue
            if e.code == 404:
                raise RuntimeError(f"Notion non trova {percorso.split('?')[0]}: apri il database, ••• → Connessioni, "
                                   "aggiungi «Agente Squash».")
            raise RuntimeError(f"Notion ha risposto {e.code}: {testo}")
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if crea or tentativo == 6:
                raise RuntimeError(f"Notion non raggiungibile: {e}")
            time.sleep(2 ** tentativo)


def valore(p):
    """Valore semplice di una proprietà Notion."""
    if not p:
        return None
    t = p["type"]
    if t in ("title", "rich_text"):
        return "".join(x.get("plain_text", "") for x in p[t]).strip()
    if t == "select":
        return (p[t] or {}).get("name")
    if t == "multi_select":
        return [x["name"] for x in p[t]]
    if t == "date":
        return ((p[t] or {}).get("start") or "")[:10]
    return p.get(t)


def leggi(ds, colonne, nome, verso="ascending"):
    """Tutte le righe di un database, anche oltre le 10.000.

    Legge in ordine di creazione; ogni 9.000 righe apre una nuova ricerca dall'ultima data letta."""
    schema = chiama("GET", f"data_sources/{ds}")["properties"]
    mancanti = [c for c in colonne if c not in schema]
    if mancanti:
        raise RuntimeError(f"nel db «{nome}» non trovo le colonne: {', '.join(mancanti)}")
    # si chiedono solo le colonne utili: con 115 proprietà e le formule sarebbe lentissimo
    ids = "&".join("filter_properties[]=" + urllib.parse.quote(urllib.parse.unquote(schema[c]["id"]), safe="") for c in colonne)
    righe, limite = {}, None
    while True:
        cursore, lette, prima = None, 0, len(righe)
        while True:
            corpo = {"page_size": 100, "sorts": [{"timestamp": "created_time", "direction": verso}]}
            if limite:
                condizione = "on_or_after" if verso == "ascending" else "on_or_before"
                corpo["filter"] = {"timestamp": "created_time", "created_time": {condizione: limite}}
            if cursore:
                corpo["start_cursor"] = cursore
            r = chiama("POST", f"data_sources/{ds}/query?{ids}", corpo)
            if ids and any(c not in p["properties"] for p in r["results"] for c in colonne):
                ids, lette = "", -1        # filtro delle colonne non accettato: si rilegge la pagina intera
                continue
            for p in r["results"]:
                ultima = p["created_time"]
                if not (p.get("archived") or p.get("in_trash")):
                    righe[p["id"]] = dict({c: valore(p["properties"].get(c)) for c in colonne}, _page=p["id"])
            lette = max(lette, 0) + len(r["results"])
            if not r.get("has_more"):
                return list(righe.values())
            if lette >= FINESTRA:
                break
            cursore = r["next_cursor"]
        if limite == ultima and len(righe) == prima:
            raise RuntimeError(f"lettura di «{nome}» bloccata: troppe righe create nello stesso minuto")
        limite = ultima


# ====================================================================== NOMI, NOC, DISCIPLINE
LETTERE = str.maketrans({"Ø": "O", "Æ": "AE", "Œ": "OE", "ẞ": "SS", "Ð": "D", "Đ": "D", "Ł": "L", "Þ": "TH", "İ": "I", "ı": "I"})
PREFISSO = re.compile(r"^(Mc|Mac|De|Di|Du|La|Le|Van|Von|O['’])[A-ZÀ-Þ]{2,}$")


def pulisci(nome):
    """Toglie emoji, medaglie in apice (²ˣʷᶜ), mano della scherma ([R]) e segni."""
    t = re.sub(r"\[.*?\]", " ", nome or "")
    t = "".join(c if unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo", "Mn") or c in " '’-./" else " " for c in t)
    return " ".join(t.split())


def chiave_nome(nome):
    """«SEO Eun-su» e «Eunsu SEO» -> la stessa chiave: senza accenti, segni e ordine delle parole."""
    t = re.sub(r"[-'’.]", "", pulisci(nome)).upper().translate(LETTERE)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c))
    return " ".join(sorted(re.sub(r"[^A-Z/ ]", " ", t).split()))


def e_cognome(p):
    return len(p) > 1 and p != p.lower() and (p == p.upper() or bool(PREFISSO.match(p)))


def nome_athletes(nome, nomecog=False):
    """«ROSSI Mario» -> «Mario ROSSI», il formato di Athletes."""
    parole = " ".join((nome or "").split()).split()
    cognome = [p for p in parole if e_cognome(p)]
    altri = [p for p in parole if not e_cognome(p)]
    if cognome and altri:
        return " ".join(altri + cognome)
    if nomecog and not cognome and len(parole) == 2:     # «Jannik Sinner» -> «Jannik SINNER»
        return f"{parole[0]} {parole[1].upper()}"
    return " ".join(parole)                              # 3 o più parole: non si sa dove inizia il cognome


def codice_noc(v):
    m = re.search(r"([A-Z]{2,3})$", v or "")
    return m.group(1) if m else ""


def norma_disc(d):
    """«🔴Women's 48kg BOX» -> «women48kg»: per ritrovare l'opzione giusta nonostante prefissi e refusi."""
    t = (d or "").replace("’", "'").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\b(men|women)'?s?(?![a-z])", r"\1", t)
    return re.sub(r"[^a-z0-9+.-]", "", re.sub(r"\s(tae|box|iwf)\s*$", "", t))


def genere_di(discipline):
    for d in discipline or []:
        m = re.search(r"\b(Women|Men)\b", d)
        if m:
            return m.group(1)
    return ""


# ====================================================================== GLI ATLETI DEGLI AGENTI
def persone_della_riga(a, r):
    """(nome, codice NOC, id, genere) di ogni persona nella riga di un agente."""
    squadra = a.get("squadra", lambda _: False)(r)
    for c_nome, c_noc, c_id, c_membri in a["chi"]:
        noc, ident = (r.get(c_noc) or "").strip(), (r.get(c_id) or "").strip() if c_id else ""
        testo = r.get(c_nome) or ""
        if squadra:
            testo = r.get(c_membri) or ""
            ident = (r.get(a["id_membri"]) or "").strip() if a.get("id_membri") else ident
        if not testo.strip():
            continue
        if a.get("coppia"):
            yield "/".join(x.strip() for x in testo.split("/")), noc, ident, r.get("Gender") or ""
            continue
        nomi = [x.strip() for x in testo.split("/")]
        if squadra:                                      # «O'BRIEN Emma 00:22:11» -> senza il tempo
            nomi = [re.sub(r"\s+(\d[\d:.]*|DNF|DNS|DSQ|LAP)$", "", n) for n in nomi]
        ids = [x.strip() for x in re.split(r"[/,]", ident)] if ident else []
        if len(ids) != len(nomi):
            ids = [""] * len(nomi) if len(nomi) > 1 else [ident]
        nocs = noc.split("/")
        if len(nocs) != len(nomi):
            nocs = [noc if "/" not in noc else ""] * len(nomi)
        for n, i, c in zip(nomi, ids, nocs):
            if chiave_nome(n):
                # nelle gare miste il genere della persona non si conosce
                yield n, c.strip(), i, r.get("Gender") if r.get("Gender") in G else ""


def raccogli(a, righe):
    """Atleti di un agente: {chiave: dati}. Con il codice federale la chiave è il codice, altrimenti nome + NOC."""
    voci = []
    for r in sorted(righe, key=lambda r: r.get(a.get("data", "Data")) or ""):      # dalla gara più vecchia
        if not a.get("tieni", lambda _: True)(r):
            continue
        d = a["disc"](r)
        for nome, noc, ident, genere in persone_della_riga(a, r):
            voci.append((nome, noc, ident, genere, d, r.get("Data di nascita") or ""))
    usa_codice = bool(a["id"]) and a.get("un_codice", True)
    codici = defaultdict(set)              # nome + NOC -> codici visti: serve per le righe senza codice
    nazioni = defaultdict(set)             # nome -> NOC visti: serve per riconoscere i neutrali (AIN)
    for nome, noc, ident, *_ in voci:
        k = chiave_nome(nome)
        nazioni[k].add(noc)
        if ident:
            codici[k, noc].add(ident)
    atleti = {}
    for nome, noc, ident, genere, d, nato in voci:
        k = chiave_nome(nome)
        if not usa_codice or not ident:
            if noc in NEUTRI:              # neutrale o senza nazione: stessa persona se il nome ha un solo altro NOC
                altri = nazioni[k] - NEUTRI
                if len(altri) == 1 and (noc == "" or altri <= {"RUS", "BLR"}):
                    noc = next(iter(altri))
        if usa_codice and not ident and len(codici[k, noc]) == 1:
            ident = next(iter(codici[k, noc]))
        chiave = ("id", ident) if usa_codice and ident else ("nome", k, noc, "" if a.get("senza_genere") else genere)
        x = atleti.setdefault(chiave, {"sport": a["sport"], "col_id": a["id"], "id": "", "noc": "", "genere": "",
                                       "disc": set(), "nato": "", "agente": a["nome"]})
        x["nome"], x["k"] = nome_athletes(nome, a.get("nomecog")), k          # vale il nome più recente
        x["noc"] = noc if noc not in SENZA_NAZIONE else x["noc"] or noc
        x["id"] = ident if a["id"] and ident else x["id"]
        x["genere"], x["nato"] = genere or x["genere"], nato or x["nato"]
        if d and "?" not in d and "None" not in d:
            x["disc"].add(d)
    # una persona vista solo in gare miste (genere vuoto) si unisce alla sua riga con il genere
    for chiave in [c for c in atleti if c[0] == "nome" and c[3] == ""]:
        con_gen = [c for c in ((*chiave[:3], g) for g in G) if c in atleti]
        if len(con_gen) == 1:
            atleti[con_gen[0]]["disc"] |= atleti.pop(chiave)["disc"]
    return atleti


def unisci_agenti(elenco):
    """Stesso sport, agenti diversi (BMX e MTB): stesso nome, NOC e genere = stessa persona."""
    tutti, fusi = {}, 0
    for atleti in elenco:
        for c, x in atleti.items():
            chiave = (x["sport"], x["col_id"] or "", *c)
            if chiave in tutti:
                y = tutti[chiave]
                y["disc"] |= x["disc"]
                y["nato"] = y["nato"] or x["nato"]
                fusi += 1
            else:
                tutti[chiave] = x
    return list(tutti.values()), fusi


# ====================================================================== DATA DI NASCITA DA ATHLETES
def indice_dob(righe):
    per_id, per_nome = defaultdict(list), defaultdict(list)
    for r in righe:
        r["_noc"], r["_gen"] = codice_noc(r["NOC"]), genere_di(r["Disciplina"])
        for c in COLONNE_ID:
            if r.get(c) and "/" not in r[c]:
                per_id[c, r[c].strip()].append(r)
        per_nome[r["Sport"], chiave_nome(r["Cognome e Nome"])].append(r)
    return per_id, per_nome


def trova_dob(x, per_id, per_nome):
    """(data, motivo). Prima il codice federale, poi nome + NOC + genere nello stesso sport."""
    candidati = per_id.get((x["col_id"], x["id"]), []) if x["id"] else []
    come = "codice"
    if not candidati:
        come = "nome"
        sport = ("Cycling", "Cycling Track") if x["sport"].startswith("Cycling") else (x["sport"],)
        for s in sport:
            for r in per_nome.get((s, x["k"]), []):
                if r["_noc"] and x["noc"] not in SENZA_NAZIONE and r["_noc"] != x["noc"]:
                    continue               # nazione diversa
                if r["_gen"] and x["genere"] and r["_gen"] != x["genere"]:
                    continue               # genere diverso
                if x["id"] and x["col_id"] and r.get(x["col_id"]) and r[x["col_id"]].strip() != x["id"]:
                    continue               # ha già il codice di un'altra persona
                candidati.append(r)
    if not candidati:
        return "", "assente"
    date = {r["DOB"] or "" for r in candidati}
    if len(date) > 1:
        # due righe della stessa persona, una senza data: va bene solo se la nazione è certa per tutte
        piene = date - {""}
        if len(piene) == 1 and come == "codice":
            return next(iter(piene)), come
        return "", "dubbio"
    data = next(iter(date))
    return (data, come) if data else ("", "vuota")


# ====================================================================== SCRITTURA IN ATHLETES 2
def testo(s):
    return [{"text": {"content": s[:1900]}}]


def proprieta_nuove(x):
    p = {"Cognome e Nome": {"title": testo(x["nome"])}, "Sport": {"select": {"name": x["sport"]}}}
    if x["noc_val"]:
        p["NOC"] = {"select": {"name": x["noc_val"]}}
    if x["disc_val"]:
        p["Disciplina"] = {"multi_select": [{"name": d} for d in x["disc_val"]]}
    if x["dob"]:
        p["DOB"] = {"date": {"start": x["dob"]}}
    if x["id"]:
        p[x["col_id"]] = {"rich_text": testo(x["id"])}
    return p


def proprieta_mancanti(x, riga):
    """Per un atleta già presente: solo celle vuote e discipline nuove."""
    p = proprieta_nuove(x)
    p.pop("Cognome e Nome")
    p.pop("Sport")
    for c in ("NOC", "DOB", x["col_id"]):
        if c and riga.get(c):
            p.pop(c, None)
    gia = riga["Disciplina"] or []
    nuove = [d for d in x["disc_val"] if d not in gia]
    p.pop("Disciplina", None)
    if nuove:
        p["Disciplina"] = {"multi_select": [{"name": d} for d in gia + nuove]}
    return p


def confronta(atleti, esistenti):
    """Divide gli atleti in da creare e da completare, confrontandoli con le righe di Athletes 2."""
    per_id, per_nome = {}, defaultdict(list)
    for r in esistenti:
        for c in COLONNE_ID:
            if r.get(c):
                per_id[r["Sport"], c, r[c]] = r
        per_nome[r["Sport"], chiave_nome(r["Cognome e Nome"])].append(r)
    usate, crea, completa = set(), [], []
    for x in atleti:
        riga = per_id.get((x["sport"], x["col_id"], x["id"])) if x["id"] else None
        if not riga:
            for r in per_nome.get((x["sport"], x["k"]), []):
                gen = genere_di(r["Disciplina"])
                if r["_page"] in usate or codice_noc(r["NOC"]) != codice_noc(x["noc_val"]):
                    continue
                if gen and x["genere"] and gen != x["genere"]:
                    continue
                if x["id"] and r.get(x["col_id"]) and r[x["col_id"]] != x["id"] and x["sport"] != "Taekwondo":
                    continue               # stesso nome ma codice diverso: è un'altra persona
                riga = r
                break
        if not riga:
            crea.append(x)
            continue
        usate.add(riga["_page"])
        p = proprieta_mancanti(x, riga)
        if p:
            completa.append((riga["_page"], p))
    return crea, completa


def scrivi_tutto(crea, completa):
    esiti, errori, conta = Counter(), [], threading.Lock()

    def lavora(voce):
        if minuti() > TEMPO_MAX_MINUTI:
            esiti["rimandate"] += 1
            return
        tipo, *resto = voce
        try:
            if tipo == "crea":
                chiama("POST", "pages", {"parent": {"type": "data_source_id", "data_source_id": DS_ATHLETES2},
                                         "properties": proprieta_nuove(resto[0])})
            else:
                chiama("PATCH", f"pages/{resto[0]}", {"properties": resto[1]})
            with conta:
                esiti[tipo] += 1
                fatte = esiti["crea"] + esiti["completa"]
            if fatte % 500 == 0:
                log(f"  {fatte} righe scritte · {minuti():.0f} minuti")
        except RuntimeError as e:
            errori.append(str(e))

    with ThreadPoolExecutor(OPERAI) as gruppo:
        for f in [gruppo.submit(lavora, v) for v in [("crea", x) for x in crea] + [("completa", *c) for c in completa]]:
            f.result()
    log(f"Create: {esiti['crea']} · completate: {esiti['completa']} · rimandate al prossimo lancio: {esiti['rimandate']}"
        f" · errori: {len(errori)}")
    for e, n in Counter(errori).most_common(10):
        log(f"  {n} × {e}")
    if esiti["rimandate"] or errori:
        log("RILANCIA lo script tra qualche minuto: riprende dagli atleti che mancano.")
    return not errori


# ====================================================================== PROGRAMMA
def main():
    if not os.environ.get("NOTION_TOKEN", "").strip():
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    prova = os.getenv("DRY_RUN", "true").strip().lower() != "false"
    scelto = (os.getenv("SPORT") or "tutti").strip()
    sport_scelti = {a["sport"] for a in AGENTI} if scelto.lower() == "tutti" else {scelto}
    agenti = [a for a in AGENTI if a["sport"] in sport_scelti]
    if not agenti:
        sys.exit(f"ERRORE: sport sconosciuto: {scelto}")
    log(f"ATHLETES 2 · versione 0.1 · sport: {scelto} · " + ("SOLO PROVA (non scrivo)" if prova else "LANCIO VERO"))

    # 1. Athletes 2, letto nei due versi: una riga nascosta in una lettura compare nell'altra (README, regola 12)
    colonne2 = ["Cognome e Nome", "Sport", "NOC", "Disciplina", "DOB"] + COLONNE_ID
    esistenti = {r["_page"]: r for verso in ("ascending", "descending")
                 for r in leggi(DS_ATHLETES2, colonne2, "Athletes 2", verso)}
    PAGINE_SCRIVIBILI.update(esistenti)
    log(f"Righe già presenti in Athletes 2: {len(esistenti)}")

    # 2. Athletes, sola lettura
    schema = chiama("GET", f"data_sources/{DS_ATHLETES}")["properties"]
    noc_opz = {codice_noc(o["name"]): o["name"] for o in schema["NOC"]["select"]["options"]}
    disc_opz = {o["name"] for o in schema["Disciplina"]["multi_select"]["options"]}
    try:
        nations = chiama("GET", f"data_sources/{DS_NATIONS}")["properties"]["NOC"]["select"]["options"]
        for o in nations:
            noc_opz.setdefault(codice_noc(o["name"]), o["name"])
    except RuntimeError:
        log("AVVISO: non leggo il db Nations; uso solo i NOC di Athletes.")
    righe_a = leggi(DS_ATHLETES, colonne2, "Athletes")
    log(f"Righe lette in Athletes (sola lettura): {len(righe_a)}")
    per_id, per_nome = indice_dob(righe_a)
    usate = defaultdict(Counter)           # opzioni di Disciplina usate davvero in ogni sport
    for r in righe_a:
        for d in r["Disciplina"] or []:
            usate[r["Sport"], norma_disc(d)][d] += 1

    # 3. Gli agenti
    log("\nATLETI TROVATI NEI RISULTATI")
    elenco, saltati = [], []
    for a in agenti:
        colonne = {c for voce in a["chi"] for c in voce if c} | set(a.get("altre", [])) | {a.get("data", "Data")}
        colonne |= ({a["id_membri"]} if a.get("id_membri") else set()) | (set() if a.get("senza_genere") else {"Gender"})
        try:
            righe = leggi(a["ds"], sorted(colonne), f"Agente {a['nome']}")
        except RuntimeError as e:
            saltati.append(a["nome"])
            log(f"  {a['nome']:<16} SALTATO: {e}")
            continue
        atleti = raccogli(a, righe)
        elenco.append(atleti)
        log(f"  {a['nome']:<16} {len(righe):>6} righe -> {len(atleti):>5} atleti")
    atleti, fusi = unisci_agenti(elenco)
    log(f"Atleti in tutto: {len(atleti)} (riuniti tra agenti diversi: {fusi})")

    # 4. NOC con la bandiera, Disciplina esatta, data di nascita
    senza_noc, senza_disc, dob = Counter(), Counter(), defaultdict(Counter)
    for x in atleti:
        x["noc_val"] = noc_opz.get(x["noc"], "")
        if not x["noc_val"]:
            senza_noc[x["noc"] or "(vuoto)"] += 1
        valori = set()
        for d in x["disc"]:
            nello_sport = usate.get((x["sport"], norma_disc(d)))
            v = d if d in disc_opz and not nello_sport else nello_sport.most_common(1)[0][0] if nello_sport else None
            if v:
                valori.add(v)
            else:
                senza_disc[f"{x['sport']}: {d}"] += 1
        x["disc_val"] = sorted(valori)
        x["dob"], x["dob_da"] = trova_dob(x, per_id, per_nome)
        if not x["dob"] and x["nato"]:
            x["dob"], x["dob_da"] = x["nato"], "agente"
        dob[x["sport"]][x["dob_da"]] += 1
    log("\nDATA DI NASCITA (trovata in Athletes per codice o per nome · dall'agente · non trovata · casi dubbi)")
    for s, c in sorted(dob.items()):
        log(f"  {s:<18} {c['codice'] + c['nome']:>5} · {c['agente']:>4} · {c['assente'] + c['vuota']:>5} · {c['dubbio']:>3}")
    if senza_noc:
        log("\nNOC senza opzione (cella vuota): " + ", ".join(f"{k} {n}" for k, n in senza_noc.most_common()))
    if senza_disc:
        log("\nDiscipline che non esistono in Athletes (non scritte): " + " · ".join(f"{k} ({n})" for k, n in senza_disc.most_common()))

    with open(CARTELLA / "athletes2_elenco.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Nome", "Sport", "NOC", "Disciplina", "DOB", "DOB trovata per", "Colonna del codice", "Codice"])
        for x in sorted(atleti, key=lambda x: (x["sport"], x["nome"])):
            w.writerow([x["nome"], x["sport"], x["noc_val"] or x["noc"], " / ".join(x["disc_val"]), x["dob"], x["dob_da"],
                        x["col_id"] or "", x["id"]])

    # 5. Confronto e scrittura
    crea, completa = confronta(atleti, [r for r in esistenti.values() if r["Sport"] in sport_scelti])
    log(f"\nDa creare in Athletes 2: {len(crea)} · da completare: {len(completa)} · "
        f"tempo stimato: {(len(crea) + len(completa)) * INTERVALLO / 60:.0f} minuti")
    if prova:
        log("Prova terminata: in Notion non è stato scritto nulla.")
        return 0
    riuscito = scrivi_tutto(crea, completa)
    return 0 if riuscito and not saltati else 1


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
        log(f"\nDurata: {minuti():.1f} minuti")
        (CARTELLA / "rapporto_athletes2.txt").write_text("\n".join(_log) + "\n", encoding="utf-8")
    sys.exit(codice)
