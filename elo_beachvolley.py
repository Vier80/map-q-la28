#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELO Beach Volley (scheda 77) – repo map-q-la28                                versione 0.2 (02/01/2027)

CHE COSA FA
  1. Legge da Notion gli incontri del db «🏐 Agente Beach Volley».
  2. Calcola da zero un ELO per ogni coppia, uomini e donne separati.
  3. Misura quanto bene l'ELO prevede i vincitori e prova alcune varianti.
  4. Cerca ogni coppia in Athletes: abbinati, da creare, incerti. Non crea pagine.
  5. SOLO nel lancio vero (DRY_RUN=false) scrive in Athletes «ELO Beach» e, se è vuoto, «ID VIS».

LE REGOLE (proposte da Claude, provate sui dati veri, confermate da Gualtiero il 02/01/2027)
  - Probabilità attesa: E = 1 / (1 + 10^((ELO avversario - ELO mio) / 400)). Partenza 1500.
  - Dopo ogni incontro: ELO nuovo = ELO vecchio + K x peso del torneo x (risultato - probabilità attesa).
  - K = 48, x 1,5 nei primi 8 incontri. Nessun margine di vittoria.
  - ELO della COPPIA (in Athletes c'è una pagina per coppia). Una coppia nuova parte dalla media dell'ultimo ELO dei
    suoi due giocatori (1500 per chi non ne ha), avvicinata a 1500 del 20% come nella vela.
  - Pesi: Olimpiadi 1,50 · Mondiali 1,30 · Finals 1,20 · World Series 1,10 · Elite16 1,00; qualificazioni x 0,80.
  - Forfait e infortuni contano solo se è finito almeno un set.
  - Inattività: 6 mesi senza effetto, poi il rating si avvicina a 1500 del 2% al mese.
  - ELO mostrato da 10 incontri in 3 tornei («provvisorio»), «stabile» da 20 incontri.

SICUREZZA (README, regola 10): nessuna operazione elimina dati in Athletes; ogni altra colonna è bloccata.

USO
  NOTION_TOKEN=... DRY_RUN=true  python elo_beachvolley.py     solo prova (predefinito)
  NOTION_TOKEN=... DRY_RUN=false python elo_beachvolley.py     lancio vero
  python elo_beachvolley.py --da-raw dati.json                 collaudo con dati salvati, senza Notion
Non servono librerie da installare.
"""
import argparse
import csv
import datetime as dt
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

CARTELLA = Path(__file__).resolve().parent
AVVIO = time.monotonic()
NOTION_VERSION = "2025-09-03"          # stessa versione degli altri script ELO del repo
PAUSA_NOTION = 0.35                    # secondi tra una scrittura e l'altra
LETTURE_MIN, LETTURE_MAX = 3, 8        # Notion a volte nasconde qualche riga: si legge più volte e si uniscono le letture
PAUSA_LETTURE = 15                     # secondi tra una lettura e l'altra
LIMITE_NOTION = 10000                  # una ricerca dell'API Notion dà al massimo 10.000 righe (README, regola 11)
DS_ATHLETES = "2c5f48c9-aad9-801b-b4b0-000b7bb9d214"

# ====================================================================== DATABASE E COLONNE (nomi ESATTI)
NOME, VERSIONE = "ELO BEACH VOLLEY", "0.2"
NOME_DB = "🏐 Agente Beach Volley"
DS_RISULTATI = "436f48c9-aad9-814f-be91-000beaf74974"
MINIMO_RIGHE = 2503                    # righe presenti il 02/01/2027: leggerne meno vuol dire che Notion ne nasconde
COLONNE = {"uid": "ID univoco", "p1": "Coppia 1", "p2": "Coppia 2", "noc1": "NOC 1", "noc2": "NOC 2", "id1": "ID VIS 1",
           "id2": "ID VIS 2", "genere": "Gender", "set": "Set", "esito": "Esito", "fase": "Fase", "turno": "Turno",
           "torneo": "Torneo", "livello": "Livello", "data": "Data"}
SPORT_ATHLETES = "Beachvolley"
DISCIPLINA = {"Men": "Beach Volley Men's", "Women": "Beach Volley Women's"}
COL_ELO, COL_ID = "ELO Beach", "ID VIS"     # ID VIS = i numeri FIVB dei due giocatori, es. «118317,168503»
COLONNE_NUOVE = [COL_ELO, COL_ID]
FILE_JSON, FILE_CSV, FILE_RAPPORTO = "beachvolley-elo.json", "beachvolley_elo.csv", "rapporto_elo_beachvolley.txt"

# ====================================================================== REGOLE DI CALCOLO
ELO_PARTENZA = 1500
K_BASE = 48                            # il migliore o quasi nelle prove sui dati veri (le varianti sono nel rapporto)
ALTRI_K = (24, 32, 40, 64, 80)
SOGLIA_NUOVO, MOLT_NUOVO = 8, 1.5      # nei primi 8 incontri il rating si muove di più, così si assesta prima
MESI_SENZA_EFFETTO = 6
CALO_MENSILE = 0.02
SOGLIA_MOSTRA, MIN_TORNEI, SOGLIA_STABILE = 10, 3, 20
DATA_VERIFICA = "2026-03-01"           # da qui si misurano le previsioni; i mesi prima servono ad assestare i rating
PESI = {"Giochi Olimpici": 1.50, "Campionati del Mondo": 1.30, "Finals": 1.20, "Elite16": 1.00, "World Series": 1.10}
PESO_QUALIFICAZIONI = 0.80
SCONTO_COPPIA_NUOVA = 0.20             # una coppia nuova parte un po' più vicina a 1500 dei suoi giocatori
# ordine dei turni nello stesso giorno: conta l'inizio del nome («Girone A», «Girone B»...)
ORDINE_TURNI = ["Qualificazione turno 1", "Qualificazione turno 2", "Girone", "Lucky loser", "Tabellone da 32", "Tabellone da 24",
                "Tabellone da 18", "Tabellone da 16", "Tabellone da 12", "Quarti di finale", "Semifinale", "Finale 3° posto", "Finale"]
# coppie scritte in modo molto diverso (le stesse dello script ponte, confermate dai risultati inseriti a mano)
ALTRI_NOMI = {"Daubas/Aye, C.": "Rèmi BASSEREAU/Aye CALVIN", "Savvy/Newberry": "Savannah CORY/Devon NEWBERRY",
              "Ana Patrícia/Duda": "Eduarda SANTOS/Ana Patricia RAMOS",
              "Chouikh/Genevieve-Gardoque": "Elouan CHOUIKH/Joadel GARDOQUE",
              # aggiunte da Claude il 02/01/2027: stesse persone, nome d'arte o cognome unito in Athletes
              "Dani/Tania": "Daniela ALVAREZ/Tania MORENO", "Diaz/Alayo": "Noslen DIAZAMARO/Jorge ALAYO"}
PARTICELLE = {"DE", "DA", "DO", "DOS", "DAS", "DEL", "LA", "LAS", "LOS", "EL", "AL", "VAN", "VON", "DI", "DAL"}

_log = []


def log(testo=""):
    """Scrive nel log di GitHub e nel rapporto."""
    print(testo, flush=True)
    _log.append(str(testo))


def titolo(testo):
    log("\n" + "=" * 78 + "\n" + testo + "\n" + "=" * 78)


# ====================================================================== NOTION
def chiama(metodo, percorso, corpo=None):
    """Chiamata all'API di Notion; riprova se è occupata (429) o in errore (5xx)."""
    token = os.environ.get("NOTION_TOKEN", "").strip()
    if not token:
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    dati = json.dumps(corpo).encode() if corpo is not None else None
    for tentativo in range(6):
        richiesta = urllib.request.Request(f"https://api.notion.com/v1/{percorso}", data=dati, method=metodo, headers={
            "Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                return json.load(risposta)
        except urllib.error.HTTPError as e:
            testo = e.read().decode(errors="replace")
            if e.code in (429, 500, 502, 503, 504) and tentativo < 5:
                time.sleep(float(e.headers.get("Retry-After") or 2 ** tentativo))
                continue
            if e.code == 404:
                raise RuntimeError(f"Notion non trova {percorso}: apri il database, ••• → Connessioni, "
                                   "aggiungi «Agente Squash».")
            raise RuntimeError(f"Notion ha risposto {e.code}: {testo[:400]}")
        except (urllib.error.URLError, TimeoutError) as e:
            if tentativo == 5:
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
    if t == "number":
        return p[t]
    if t == "date":
        return ((p[t] or {}).get("start") or "")[:10]
    return None


def interroga(ds, filtro, ordina=None):
    """Tutte le righe vive che rispettano il filtro, ognuna una volta sola (lezione della scheda 61 §12).

    ordina = una voce di «sorts» dell'API di Notion, oppure None."""
    pagine, cursore = {}, None
    while True:
        corpo = {"page_size": 100, "filter": filtro}
        if ordina:
            corpo["sorts"] = [ordina]
        if cursore:
            corpo["start_cursor"] = cursore
        r = chiama("POST", f"data_sources/{ds}/query", corpo)
        for p in r["results"]:
            if not (p.get("archived") or p.get("in_trash")):
                pagine[p["id"]] = p
        if len(pagine) >= LIMITE_NOTION:
            sys.exit("ERRORE: una ricerca è arrivata a 10.000 righe: va divisa in blocchi più piccoli.")
        if not r.get("has_more"):
            return list(pagine.values())
        cursore = r["next_cursor"]


def leggi_incontri():
    """Tutti gli incontri del database, uomini e donne separati. Si legge più volte e si uniscono le letture."""
    prop = chiama("GET", f"data_sources/{DS_RISULTATI}")["properties"]
    mancanti = [c for c in COLONNE.values() if c not in prop]
    if mancanti:
        sys.exit(f"ERRORE: nel db «{NOME_DB}» non trovo le colonne: {', '.join(mancanti)}")
    viste = {}
    for giro in range(1, LETTURE_MAX + 1):
        if giro > 1:
            time.sleep(PAUSA_LETTURE)
        n = 0
        for genere in ("Men", "Women"):
            for pg in interroga(DS_RISULTATI, {"property": "Gender", "select": {"equals": genere}}):
                viste[pg["id"]] = pg
                n += 1
        log(f"Lettura {giro}: {n} righe · in tutto {len(viste)} (attese almeno {MINIMO_RIGHE})")
        if giro >= LETTURE_MIN and len(viste) >= MINIMO_RIGHE:
            break
    return [{k: valore(pg["properties"].get(c)) for k, c in COLONNE.items()} for pg in viste.values()]


def leggi_athletes():
    """Pagine di Athletes dello sport. Restituisce (pagine, colonne dell'ELO che mancano)."""
    prop = chiama("GET", f"data_sources/{DS_ATHLETES}")["properties"]
    mancanti = [c for c in COLONNE_NUOVE if c not in prop]
    righe = []
    for pg in interroga(DS_ATHLETES, {"property": "Sport", "select": {"equals": SPORT_ATHLETES}}):
        p = pg["properties"]
        righe.append({"page": pg["id"], "nome": valore(p.get("Cognome e Nome")) or "", "noc": valore(p.get("NOC")) or "",
                      "disc": valore(p.get("Disciplina")) or [], "elo": valore(p.get(COL_ELO)),
                      "id": (valore(p.get(COL_ID)) or "") if COL_ID else ""})
    return righe, mancanti


def aggiorna_riga(riga, elo, codice):
    """Scrive SOLO la colonna dell'ELO e, se previsto e se la cella è vuota, il codice. Nient'altro."""
    prop = {}
    if riga["elo"] is None or round(riga["elo"]) != elo:
        prop[COL_ELO] = {"number": elo}
    if COL_ID and codice and not riga["id"]:
        prop[COL_ID] = {"rich_text": [{"text": {"content": codice}}]}
    if not set(prop) <= set(COLONNE_NUOVE):
        raise RuntimeError("colonna non ammessa")        # protezione: nessun'altra colonna di Athletes si può toccare
    if prop:
        chiama("PATCH", f"pages/{riga['page']}", {"properties": prop})
    return bool(prop)


# ====================================================================== NOMI
# lettere che non si scompongono in «lettera + accento»
LETTERE = str.maketrans({"ø": "o", "Ø": "O", "ł": "l", "Ł": "L", "đ": "d", "Đ": "D", "ı": "i", "æ": "ae", "Æ": "AE", "ß": "ss"})


def chiave_nome(nome):
    """«Nuñez-Vera ᵒᶜ» -> «NUNEZ VERA»: senza accenti, segni, emoji e medaglie in apice."""
    parole = [p for p in (nome or "").split()
              if all(unicodedata.category(c) in ("Lu", "Ll", "Lt", "Lo") or c in "'-’." for c in p)]
    t = unicodedata.normalize("NFKD", " ".join(parole).translate(LETTERE))
    t = "".join(c for c in t if not unicodedata.combining(c)).upper().replace("'", "").replace("’", "")
    return " ".join(re.sub(r"[^A-Z ]+", " ", t).split())


def codice_noc(v):
    """«🇮🇹ITA» -> «ITA»."""
    m = re.search(r"([A-Z]{3})\s*$", v or "")
    return m.group(1) if m else ""


def stesso_nome(vis, pagina):
    """Il VIS scrive solo il cognome o il nome d'arte («Crabb Tr./Budinger»). Devono tornare tutte e due le persone, in
    qualunque ordine: le parole lunghe uguali, le iniziali come inizio di una parola («Tr.» = Trevor, non Taylor).
    È la stessa regola di «stessa_coppia_beach» dello script ponte."""
    def parole(persona):
        return [p for p in chiave_nome(re.sub("[-'’.,]", " ", persona)).split() if p not in PARTICELLE]

    def stessa(a, b):
        parole_a, parole_b = parole(a), parole(b)
        attaccato = chiave_nome(b.replace(" ", ""))

        def intera(p):                                       # «DeBerg» = «DE BERG»
            return p in parole_b or len(p) >= 6 and p in attaccato

        def trovata(p):
            if len(p) <= 2:
                return any(q.startswith(p) for q in parole_b)
            return intera(p) or any(len(q) == 1 and p.startswith(q) for q in parole_b)

        return any(len(p) > 2 and intera(p) for p in parole_a) and all(trovata(p) for p in parole_a)

    a, b = vis.split("/"), pagina.split("/")
    return len(a) == len(b) == 2 and (stessa(a[0], b[0]) and stessa(a[1], b[1]) or stessa(a[0], b[1]) and stessa(a[1], b[0]))


# ====================================================================== CALCOLO
def set_finiti(testo):
    """Quanti set sono arrivati in fondo: a 21 (15 nel terzo) con due punti di scarto."""
    punti = [(int(a), int(b)) for a, b in re.findall(r"(\d+)-(\d+)", testo or "")]
    return sum(max(s) >= (15 if i == 2 else 21) and abs(s[0] - s[1]) >= 2 for i, s in enumerate(punti))


def leggi_riga(r):
    """Riga di Notion -> (incontro, motivo dello scarto). La Coppia 1 è sempre la vincitrice."""
    if r["esito"] != "Normale" and not set_finiti(r["set"]):
        return None, "forfait o infortunio senza nemmeno un set finito"
    ordine = next((i for i, t in enumerate(ORDINE_TURNI) if (r["turno"] or "").startswith(t)), 3)
    lati = []
    for n in "12":
        persone = tuple(sorted(p.strip() for p in (r["id" + n] or "").split(",") if p.strip()))
        if len(persone) != 2:
            return None, "DA CONTROLLARE · coppia senza i due numeri VIS"
        lati.append({"chi": ",".join(persone), "nome": r["p" + n] or "", "noc": r["noc" + n] or "", "persone": persone})
    if r["genere"] not in DISCIPLINA or not r["data"]:
        return None, "DA CONTROLLARE · genere o data mancanti"
    return {"uid": r["uid"], "data": r["data"], "ordine": ordine, "torneo": r["uid"].split("|")[1], "genere": r["genere"],
            "peso": r["livello"], "molt": PESO_QUALIFICAZIONI if r["fase"] == "Qualificazione" else 1,
            "vince": lati[0], "perde": lati[1]}, None


def partenza(genere, persone, ultimo_elo):
    """Coppia nuova: media dell'ultimo ELO dei due giocatori, avvicinata a 1500."""
    media = sum(ultimo_elo.get((genere, p), ELO_PARTENZA) for p in persone) / len(persone)
    return ELO_PARTENZA + (media - ELO_PARTENZA) * (1 - SCONTO_COPPIA_NUOVA)


def attesa(mio, avversario):
    return 1 / (1 + 10 ** ((avversario - mio) / 400))


def con_inattivita(rating, ultima, giorno):
    """Dopo 6 mesi senza incontri il rating si avvicina a 1500 del 2% al mese."""
    if not ultima:
        return rating
    a, b = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi = (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day) - MESI_SENZA_EFFETTO
    return rating if mesi <= 0 else ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO_MENSILE) ** mesi


def prepara(incontri):
    """Toglie i doppioni e gli incontri che non contano, poi mette gli altri in ordine di tempo."""
    scarti, validi, visti = Counter(), [], set()
    for r in incontri:
        if r["uid"] in visti:
            scarti["riga doppia in Notion"] += 1
            continue
        visti.add(r["uid"])
        m, motivo = leggi_riga(r)
        if motivo:
            scarti[motivo] += 1
        else:
            validi.append(m)
    validi.sort(key=lambda m: (m["data"], m["ordine"], m["uid"]))
    return validi, scarti


def calcola(validi, oggi, k=K_BASE, pesi=None, nuovi=True):
    """Calcola l'ELO da zero. Restituisce (concorrenti, bontà delle previsioni)."""
    pesi = PESI if pesi is None else pesi
    G, ultimo_elo = {}, {}                                   # ultimo_elo serve solo alle coppie
    prev = {"n": 0, "giuste": 0.0, "brier": 0.0, "log": 0.0}
    for m in validi:
        lati = []
        for lato in ("vince", "perde"):                      # lato = {"chi": codice, "nome": ..., "noc": ..., "persone": (...)}
            d = m[lato]
            g = (m["genere"], d["chi"])
            if g not in G:
                r = partenza(m["genere"], d["persone"], ultimo_elo)
                G[g] = {"g": g, "genere": m["genere"], "chi": d["chi"], "persone": d["persone"], "r": r, "partenza": r,
                        "max": r, "n": 0, "v": 0, "ultima": None, "tornei": set(), "storico": []}
            x = G[g]
            x["nome"], x["noc"] = d["nome"], d["noc"] or x.get("noc", "")
            x["r"] = con_inattivita(x["r"], x["ultima"], m["data"])
            lati.append(x)
        w, l = lati
        p = attesa(w["r"], l["r"])                           # probabilità che l'ELO dava a chi ha vinto
        if m["data"] >= DATA_VERIFICA and min(w["n"], l["n"]) >= 5:
            prev["n"] += 1
            prev["giuste"] += 1 if p > 0.5 else 0.5 if p == 0.5 else 0
            prev["brier"] += (1 - p) ** 2
            prev["log"] -= math.log(p)
        passo = k * pesi.get(m["peso"], 1) * m["molt"]
        for x, segno in ((w, 1), (l, -1)):
            x["r"] += segno * passo * (1 - p) * (MOLT_NUOVO if nuovi and x["n"] < SOGLIA_NUOVO else 1)
            x["n"] += 1
            x["v"] += segno == 1
            x["ultima"] = m["data"]
            x["tornei"].add(m["torneo"])
            x["max"] = max(x["max"], x["r"])
            if x["storico"] and x["storico"][-1][2] == m["torneo"]:
                x["storico"].pop()                           # nello storico resta un valore per torneo: l'ultimo
            x["storico"].append([m["data"], round(x["r"]), m["torneo"]])
            for persona in x["persone"]:
                ultimo_elo[(x["genere"], persona)] = x["r"]
    for x in G.values():
        x["elo"] = con_inattivita(x["r"], x["ultima"], oggi)
        x["stato"] = ("nascosto" if x["n"] < SOGLIA_MOSTRA or len(x["tornei"]) < MIN_TORNEI
                      else "provvisorio" if x["n"] < SOGLIA_STABILE else "stabile")
    return G, prev


def testo_bonta(s):
    if not s["n"]:
        return "nessun incontro da valutare"
    return (f"{s['n']} incontri · favorito vincente {100 * s['giuste'] / s['n']:.1f}% · "
            f"Brier {s['brier'] / s['n']:.4f} · log-loss {s['log'] / s['n']:.4f}")


# ====================================================================== ABBINAMENTO CON ATHLETES
def noc_atleta(noc):
    """In Athletes Inghilterra, Scozia e Galles sono GBR."""
    return "GBR" if noc in ("ENG", "SCO", "WAL", "NIR") else noc


def abbina(G, righe):
    """concorrente -> (esito, pagina, motivo). Esiti: abbinato, da creare, incerto. Nel dubbio non si sceglie."""
    esiti = {}
    for g, x in G.items():
        per_id = [r for r in righe if r["id"] and r["id"] == x["chi"]]
        if len(per_id) == 1:
            esiti[g] = ("abbinato", per_id[0], "codice")
            continue
        disc, noc = DISCIPLINA[x["genere"]], noc_atleta(x["noc"])
        possibili = [r for r in righe if not r["id"] and (not r["disc"] or disc in r["disc"])
                     and codice_noc(r["noc"]) in ("", noc) and stesso_nome(ALTRI_NOMI.get(x["nome"], x["nome"]), r["nome"])]
        scelte = [r for r in possibili if codice_noc(r["noc"])] or possibili      # prima le pagine con il NOC
        if len(scelte) == 1:
            esiti[g] = ("abbinato", scelte[0], "nome e NOC" if codice_noc(scelte[0]["noc"]) else "nome (pagina senza NOC)")
        elif scelte:
            esiti[g] = ("incerto", scelte[0], f"{len(scelte)} pagine possibili")
        else:
            altri = [r for r in righe if stesso_nome(x["nome"], r["nome"]) and (not r["disc"] or disc in r["disc"])]
            esiti[g] = ("incerto", altri[0], "stesso nome ma NOC diverso") if altri else ("da creare", None, "")
    usi = Counter(e[1]["page"] for e in esiti.values() if e[0] == "abbinato")
    for g, (esito, riga, _) in list(esiti.items()):
        if esito == "abbinato" and usi[riga["page"]] > 1:    # una pagina può avere un solo ELO
            esiti[g] = ("incerto", riga, "più concorrenti per la stessa pagina")
        elif esito == "incerto" and usi[riga["page"]] == 1:  # la pagina simile è già di un altro
            esiti[g] = ("da creare", None, "")
    return esiti


# ====================================================================== USCITE
def scrivi_csv(nome, intestazione, righe):
    with open(CARTELLA / nome, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(intestazione)
        w.writerows(righe)


def classifica(G, genere):
    return sorted((x for x in G.values() if x["genere"] == genere and x["stato"] != "nascosto"), key=lambda x: -x["elo"])


def salva_json(G, esiti, oggi):
    """File per la futura pagina HTML. Contiene solo chi ha un ELO mostrato."""
    voci = [{"nome": x["nome"], "noc": x["noc"], "genere": x["genere"], "codice": x["chi"], "elo": round(x["elo"]),
             "elo_max": round(x["max"]), "livello": x["stato"], "incontri": x["n"], "vittorie": x["v"],
             "tornei": len(x["tornei"]), "ultimo": x["ultima"], "storico": x["storico"],
             "notion": esiti[x["g"]][1]["page"].replace("-", "") if esiti[x["g"]][0] == "abbinato" else None}
            for genere in ("Men", "Women") for x in classifica(G, genere)]
    dati = {"aggiornato": oggi, "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "pesi": PESI, "soglie":
            [SOGLIA_MOSTRA, MIN_TORNEI, SOGLIA_STABILE]}, "classifica": voci}
    (CARTELLA / FILE_JSON).write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON {incontri, athletes}: collaudo senza Notion")
    ap.add_argument("--oggi", default=dt.date.today().isoformat())
    args = ap.parse_args()
    prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    log(f"{NOME} {VERSIONE} · {args.oggi} · " + ("SOLO PROVA (non scrivo)" if prova else "LANCIO VERO"))
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        incontri, righe, mancanti = raw["incontri"], raw.get("athletes", []), []
    else:
        incontri = leggi_incontri()
        righe, mancanti = leggi_athletes()
    log(f"Righe lette dal db «{NOME_DB}»: {len(incontri)}")
    if len(incontri) < MINIMO_RIGHE:
        log(f"AVVISO: ne mancano almeno {MINIMO_RIGHE - len(incontri)}: Notion ne nasconde qualcuna.")
        if not prova:
            sys.exit("Mi fermo senza scrivere in Athletes. Rilancia più tardi.")
    if mancanti:
        log(f"AVVISO: in Athletes mancano le colonne {', '.join(mancanti)}.")
        if not prova:
            sys.exit("ERRORE: il lancio vero si ferma finché quelle colonne non esistono. Non ho scritto nulla.")

    validi, scarti = prepara(incontri)
    if not validi:
        sys.exit("ERRORE: nessun incontro utile.")
    titolo("CALCOLO")
    log(f"Incontri usati: {len(validi)}, dal {validi[0]['data']} al {validi[-1]['data']}")
    for motivo, n in scarti.most_common():
        log(f"  esclusi {n}: {motivo}")
    sconosciuti = Counter(m["peso"] for m in validi if m["peso"] not in PESI)
    for liv, n in sconosciuti.items():
        log(f"  DA CONTROLLARE · livello senza peso «{liv}»: {n} incontri contati con peso 1")
    G, prev = calcola(validi, args.oggi)
    stati = Counter(x["stato"] for x in G.values())
    log(f"Con almeno un incontro: {len(G)} · stabili {stati['stabile']} · provvisori {stati['provvisorio']} · "
        f"non mostrati {stati['nascosto']}")

    titolo(f"BONTÀ DELLE PREVISIONI (dal {DATA_VERIFICA}, entrambi con almeno 5 incontri alle spalle)")
    log(f"  {'Regole scelte (K ' + str(K_BASE) + ')':<30} {testo_bonta(prev)}")
    for nome, opz in ([(f"K {k}", {"k": k}) for k in ALTRI_K]
                      + [("livelli tutti uguali", {"pesi": {p: 1 for p in PESI}}), ("senza x1,5 ai nuovi", {"nuovi": False})]):
        log(f"  Variante {nome:<21} {testo_bonta(calcola(validi, args.oggi, **opz)[1])}")
    log("  (favorito vincente: più alto è meglio; Brier e log-loss: più bassi è meglio)")

    titolo("CLASSIFICHE (primi 15 e tutti gli italiani)")
    for genere, testo in (("Men", "UOMINI"), ("Women", "DONNE")):
        elenco = classifica(G, genere)
        log(f"\n{testo} · {len(elenco)} con ELO mostrato")
        for i, x in enumerate(elenco, 1):
            if i <= 15 or x["noc"] == "ITA":
                log(f"  {i:>3}. {x['nome'][:34]:<34} {x['noc'] or '---':<4}{x['elo']:6.0f}  {x['v']:>3}-{x['n'] - x['v']:<3}"
                    f" ultimo {x['ultima']}{'  (provvisorio)' if x['stato'] == 'provvisorio' else ''}")
    log("\nItaliani sotto soglia: " + ("; ".join(f"{x['nome']} ({x['n']} incontri)" for x in G.values()
                                              if x["noc"] == "ITA" and x["stato"] == "nascosto") or "nessuno"))

    esiti = abbina(G, righe)
    gruppi = defaultdict(list)
    for g, e in esiti.items():
        gruppi[e[0]].append(g)
    titolo("ABBINAMENTO CON ATHLETES")
    log(f"Pagine di Athletes con Sport = {SPORT_ATHLETES}: {len(righe)}")
    for e in ("abbinato", "incerto", "da creare"):
        log(f"  {e}: {len(gruppi[e])}" + (" (lo script non crea pagine)" if e == "da creare" else ""))
    log(f"  abbinati con ELO mostrato, cioè da scrivere: {sum(G[g]['stato'] != 'nascosto' for g in gruppi['abbinato'])}")
    for g in gruppi["incerto"]:
        log(f"  INCERTO · {G[g]['nome']} ({G[g]['noc']}) -> {esiti[g][1]['nome']} ({esiti[g][1]['noc']}): {esiti[g][2]}")
    prese = {esiti[g][1]["page"] for g in gruppi["abbinato"]}
    log("  Pagine senza incontri: " + ("; ".join(r["nome"] for r in righe if r["page"] not in prese) or "nessuna"))

    ordinati = sorted(G.values(), key=lambda x: (x["genere"], x["stato"] == "nascosto", -x["elo"]))
    scrivi_csv(FILE_CSV, ["Genere", "Nome", "NOC", "Codice", "ELO", "Stato", "Incontri", "Vinti", "Tornei", "Ultimo", "Massimo",
                          "Athletes", "Pagina", "Motivo"],
               [[x["genere"], x["nome"], x["noc"], x["chi"], round(x["elo"]), x["stato"], x["n"], x["v"], len(x["tornei"]),
                 x["ultima"], round(x["max"]), esiti[x["g"]][0], (esiti[x["g"]][1] or {}).get("nome", ""), esiti[x["g"]][2]]
                for x in ordinati])
    salva_json(G, esiti, args.oggi)
    if prova:
        log("\nProva terminata: in Notion non è stato scritto nulla.")
        return 0

    titolo("SCRITTURA IN ATHLETES")
    scritte = invariate = errori = nascosti = 0
    for g in gruppi["abbinato"]:
        if G[g]["stato"] == "nascosto":                      # troppo pochi incontri: l'ELO non è affidabile
            nascosti += 1
            continue
        try:
            if aggiorna_riga(esiti[g][1], round(G[g]["elo"]), G[g]["chi"]):
                scritte += 1
                time.sleep(PAUSA_NOTION)
            else:
                invariate += 1
        except RuntimeError as e:
            errori += 1
            log(f"  Errore su {esiti[g][1]['nome']}: {e}")
    log(f"Pagine aggiornate: {scritte} · invariate: {invariate} · sotto soglia, non scritte: {nascosti} · errori: {errori}")
    return 1 if errori else 0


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
        log(f"\nDurata: {(time.monotonic() - AVVIO) / 60:.1f} minuti")
        (CARTELLA / FILE_RAPPORTO).write_text("\n".join(_log) + "\n", encoding="utf-8")
    sys.exit(codice)
