#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELO BMX Racing (scheda 71) – repo map-q-la28                                versione 0.1 (02/01/2027)

CHE COSA FA
  1. Legge da Notion le classifiche del db «🚲 Agente BMX-Race».
  2. Calcola da zero un ELO per ogni corridore, uomini e donne separati.
  3. Misura quanto bene l'ELO prevede l'ordine d'arrivo e prova alcune varianti.
  4. Cerca ogni corridore in Athletes: abbinati, da creare, incerti. Non crea pagine.
  5. SOLO nel lancio vero (DRY_RUN=false) scrive in Athletes «ELO BMX Race». Nessun codice: DataRide non lo dà.

LE REGOLE (scheda 71 §10; proposte da Claude e provate sui dati veri, DA CONFERMARE)
  - In ogni gara ognuno «batte» chi arriva dietro: variazione = K x peso / (N - 1) x somma (risultato - atteso), con
    atteso = 1 / (1 + 10^((ELO avversario - ELO mio) / 400)). Partenza 1500; i rating della gara cambiano insieme.
  - K = 192, x 1,5 nelle prime 3 gare (come nel BMX Freestyle).
  - Pesi: Giochi Olimpici 1,50 · Mondiali 1,25 · Coppa del Mondo 1,00 · continentali 0,90 · Giochi multisport 0,90.
    I Mondiali 2026, fermati dopo il primo giorno, pesano 1,00.
  - Gare con meno di 16 corridori: peso ridotto in proporzione (8 corridori = metà).
  - Chi cade (DNF) o è retrocesso (REL) non ha la Posizione, ma i punti UCI dicono fin dove era arrivato (116 = 16° posto,
    174 = 8°): conta con quel posto. Senza punti non conta. Squalificati e non partiti non contano.
  - Inattività: 6 mesi senza effetto, poi il rating si avvicina a 1500 del 2% al mese.
  - ELO mostrato da 3 gare («provvisorio»), «stabile» da 6.

SICUREZZA (README, regola 10): nessuna operazione elimina dati in Athletes; ogni altra colonna è bloccata.

USO
  NOTION_TOKEN=... DRY_RUN=true  python elo_bmx_race.py     solo prova (predefinito)
  NOTION_TOKEN=... DRY_RUN=false python elo_bmx_race.py     lancio vero
  python elo_bmx_race.py --da-raw dati.json                 collaudo con dati salvati, senza Notion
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
NOME, VERSIONE = "ELO BMX RACING", "0.1"
NOME_DB = "🚲 Agente BMX-Race"
DS_RISULTATI = "430f48c9-aad9-812a-88d1-000b97829325"
MINIMO_RIGHE = 2286                    # righe presenti il 02/01/2027: leggerne meno vuol dire che Notion ne nasconde
GENERI = ("Men", "Women")
COLONNE = {"uid": "ID univoco", "atleta": "Corridore", "noc": "NOC", "nato": "Data di nascita", "genere": "Gender",
           "pos": "Posizione", "stato": "Stato", "punti": "Punti UCI", "torneo": "Torneo", "livello": "Livello", "data": "Data"}
SPORT_ATHLETES = "Cycling"
DISCIPLINA = {"Men": "Men's BMX Race", "Women": "Women's BMX Race"}
COL_ELO, COL_ID = "ELO BMX Race", ""   # nessun codice del corridore; «ELO BMX Free» è del Freestyle e non si tocca
COLONNE_NUOVE = [COL_ELO]
FILE_JSON, FILE_CSV, FILE_RAPPORTO = "bmx-race-elo.json", "bmx_race_elo.csv", "rapporto_elo_bmx_race.txt"

# ====================================================================== REGOLE DI CALCOLO
ELO_PARTENZA = 1500
K_BASE = 192                           # come il BMX Freestyle; le varianti sono nel rapporto
ALTRI_K = (96, 128, 160, 224, 256)
PESI = {"Giochi Olimpici": 1.50, "Campionati del Mondo": 1.25, "Coppa del Mondo": 1.00, "Campionati continentali": 0.90,
        "Giochi multisport": 0.90}
PESI_TORNEO = {"UCI BMX Racing World Championships 2026 (AUS)": 1.00}      # gare della domenica annullate (scheda 71 B1)
GARA_PIENA = 16                        # sotto questo numero di corridori il peso scende in proporzione
SOGLIA_NUOVO, MOLT_NUOVO = 3, 1.5      # nelle prime 3 gare il rating si muove di più, così si assesta prima
MESI_SENZA_EFFETTO = 6
CALO_MENSILE = 0.02
SOGLIA_MOSTRA, SOGLIA_STABILE = 3, 6
DATA_VERIFICA = "2026-06-01"           # da qui si misurano le previsioni; le gare prima servono ad assestare i rating
# nomi molto diversi tra il sito e Athletes: «nome nel db» -> «nome in Athletes»
ALTRI_NOMI = {}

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


def leggi_risultati():
    """Tutte le righe del database, un Gender alla volta. Si legge più volte e si uniscono le letture."""
    prop = chiama("GET", f"data_sources/{DS_RISULTATI}")["properties"]
    mancanti = [c for c in COLONNE.values() if c not in prop]
    if mancanti:
        sys.exit(f"ERRORE: nel db «{NOME_DB}» non trovo le colonne: {', '.join(mancanti)}")
    viste = {}
    for giro in range(1, LETTURE_MAX + 1):
        if giro > 1:
            time.sleep(PAUSA_LETTURE)
        n = 0
        for genere in GENERI:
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
        if not set(DISCIPLINA.values()) & set(valore(p.get("Disciplina")) or []):
            continue                                         # «Cycling» comprende anche strada, pista, MTB e Freestyle
        righe.append({"page": pg["id"], "nato": valore(p.get("DOB")) or "", "nome": valore(p.get("Cognome e Nome")) or "", "noc": valore(p.get("NOC")) or "",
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


def stesso_nome(sito, pagina):
    """«BUTTI Cédric» = «Cedric BUTTI»; «CAMPO Alfredo» = «Alfredo Jose CAMPO»: un nome può contenere l'altro."""
    a, b = (chiave_nome(re.sub(r"[-.]", " ", n)) for n in (sito, pagina))
    if sorted(a.replace(" ", "")) == sorted(b.replace(" ", "")):
        return True                                          # stesse lettere, in qualunque ordine di nome e cognome
    a, b = set(a.split()), set(b.split())
    return len(a & b) >= 2 and (a <= b or b <= a)


# ====================================================================== CALCOLO
def attesa(mio, avversario):
    return 1 / (1 + 10 ** ((avversario - mio) / 400))


def con_inattivita(rating, ultima, giorno):
    """Dopo 6 mesi senza gare il rating si avvicina a 1500 del 2% al mese."""
    if not ultima:
        return rating
    a, b = dt.date.fromisoformat(ultima), dt.date.fromisoformat(giorno)
    mesi = (b.year - a.year) * 12 + b.month - a.month - (b.day < a.day) - MESI_SENZA_EFFETTO
    return rating if mesi <= 0 else ELO_PARTENZA + (rating - ELO_PARTENZA) * (1 - CALO_MENSILE) ** mesi


def prepara(righe, recupera=True):
    """Righe di Notion -> (gare in ordine di tempo, ognuna con {corridore: posto}; dati dei corridori; scarti)."""
    scarti, classifiche, info, visti, noti = Counter(), defaultdict(list), {}, set(), defaultdict(list)
    for r in sorted(righe, key=lambda r: (r["data"] or "", r["uid"])):
        if r["uid"] in visti:
            scarti["riga doppia in Notion"] += 1
            continue
        visti.add(r["uid"])
        if not r["nato"] or not r["data"] or r["genere"] not in GENERI or not r["atleta"]:
            scarti["DA CONTROLLARE · nome, data, nascita o genere mancanti"] += 1
            continue
        # il corridore si riconosce da genere + data di nascita + nome (lo stesso nome può essere scritto in modi diversi)
        stessi = noti[r["genere"], r["nato"]]
        nome = next((n for n in stessi if stesso_nome(r["atleta"], n)), None)
        if nome is None:
            nome = r["atleta"]
            stessi.append(nome)
        r = {**r, "chi": f"{chiave_nome(nome)}|{r['nato']}"}
        classifiche[r["data"], r["uid"].split("|")[1], r["genere"]].append(r)
    gare = []
    for chiave in sorted(classifiche):
        rr = classifiche[chiave]
        arrivati = [(int(r["pos"]), r["punti"] or 0) for r in rr if r["pos"]]
        posti, nomi = {}, {}
        for r in rr:
            punti = r["punti"] or 0
            if r["pos"]:
                posto = int(r["pos"])
            elif recupera and punti > 0 and r["stato"] != "DSQ":
                # subito dietro all'ultimo classificato che ha almeno i suoi punti: es. 116 punti e il 15° ne ha 122 -> 15,5
                posto = max((p for p, q in arrivati if q >= punti), default=0) + 0.5
                scarti["(recuperati, non esclusi) senza Posizione ma con punti UCI"] += 1
            else:
                scarti[f"non classificato ({r['stato'] or 'senza stato'})"] += 1
                continue
            posti[r["chi"]], nomi[r["chi"]] = posto, r["stato"] or ""
            x = info.setdefault((r["genere"], r["chi"]), {"nocs": set()})
            x["nocs"].add(r["noc"] or "")
            x.update(nome=r["atleta"], noc=r["noc"] or "", nato=r["nato"])      # valgono nome e NOC dell'ultima gara
        if len(posti) >= 2:
            gare.append({"data": chiave[0], "genere": chiave[2], "torneo": rr[0]["torneo"], "livello": rr[0]["livello"],
                         "posti": posti, "stati": nomi})
    return gare, info, scarti


def peso_gara(gara, pesi, piccole=True):
    """Peso del livello (o del singolo torneo), ridotto se i corridori sono pochi."""
    peso = pesi.get(gara["livello"], 1) if pesi is not PESI else PESI_TORNEO.get(gara["torneo"], PESI.get(gara["livello"], 1))
    return peso * (min(1, len(gara["posti"]) / GARA_PIENA) if piccole else 1)


def calcola(gare, info, oggi, k=K_BASE, pesi=PESI, nuovi=True, piccole=True):
    """Calcola l'ELO da zero. Restituisce (corridori, bontà delle previsioni)."""
    G, s = {}, {"n": 0, "giuste": 0.0, "brier": 0.0, "log": 0.0}
    for gara in gare:
        genere, posti = gara["genere"], gara["posti"]
        for c in posti:
            g = (genere, c)
            if g not in G:
                G[g] = {"g": g, "genere": genere, "chi": c, "r": float(ELO_PARTENZA), "max": float(ELO_PARTENZA), "n": 0,
                        "v": 0, "podi": 0, "migliore": None, "ultima": None, "storico": [], **info[g]}
            G[g]["r"] = con_inattivita(G[g]["r"], G[g]["ultima"], gara["data"])
        prima = {c: G[genere, c]["r"] for c in posti}        # valori prima della gara: cambiano tutti insieme
        passo = k * peso_gara(gara, pesi, piccole) / (len(posti) - 1)
        dopo = {}
        for c, posto in posti.items():
            x, somma = G[genere, c], 0.0
            for altro, suo in posti.items():
                if altro == c:
                    continue
                p = attesa(prima[c], prima[altro])           # probabilità che l'ELO dava a c di arrivare davanti
                somma += (1 if posto < suo else 0.5 if posto == suo else 0) - p
                if (posto < suo and gara["data"] >= DATA_VERIFICA
                        and min(x["n"], G[genere, altro]["n"]) >= SOGLIA_NUOVO):
                    s["n"] += 1
                    s["giuste"] += 1 if p > 0.5 else 0.5 if p == 0.5 else 0
                    s["brier"] += (1 - p) ** 2
                    s["log"] -= math.log(p)
            dopo[c] = prima[c] + passo * somma * (MOLT_NUOVO if nuovi and x["n"] < SOGLIA_NUOVO else 1)
        for c, posto in posti.items():
            x = G[genere, c]
            x["r"] = dopo[c]
            x["n"] += 1
            x["v"] += posto == 1
            x["podi"] += posto <= 3
            intero = posto == int(posto)
            if intero:
                x["migliore"] = min(posto, x["migliore"] or posto)
            x["ultima"] = gara["data"]
            x["max"] = max(x["max"], x["r"])
            x["storico"].append([gara["data"], round(x["r"]), gara["torneo"], posto if intero else gara["stati"][c], len(posti)])
    for x in G.values():
        x["elo"] = con_inattivita(x["r"], x["ultima"], oggi)
        x["stato"] = "nascosto" if x["n"] < SOGLIA_MOSTRA else "provvisorio" if x["n"] < SOGLIA_STABILE else "stabile"
    return G, s


def testo_bonta(s):
    if not s["n"]:
        return "nessun confronto da valutare"
    return (f"{s['n']} confronti · favorito davanti {100 * s['giuste'] / s['n']:.1f}% · "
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
        disc, nocs = DISCIPLINA[x["genere"]], {""} | {noc_atleta(n) for n in x["nocs"]}
        nati = [r for r in righe if disc in r["disc"] and r["nato"] == x["nato"]
                and set(chiave_nome(r["nome"]).split()) & set(chiave_nome(x["nome"].replace("-", " ")).split())]
        if len(nati) == 1:                                   # stessa data di nascita e almeno una parola del nome in comune
            esiti[g] = ("abbinato", nati[0], "nome e data di nascita")
            continue
        possibili = [r for r in righe if not r["id"] and (not r["disc"] or disc in r["disc"])
                     and codice_noc(r["noc"]) in nocs and stesso_nome(ALTRI_NOMI.get(x["nome"], x["nome"]), r["nome"])]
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


TITOLI = {"Men": "Uomini", "Women": "Donne"}


def classifica(G, genere):
    return sorted((x for x in G.values() if x["genere"] == genere and x["stato"] != "nascosto"), key=lambda x: -x["elo"])


def salva_json(G, esiti, n_gare, oggi):
    """File per la futura pagina HTML. Contiene solo chi ha un ELO mostrato."""
    voci = [{"nome": x["nome"], "noc": x["noc"], "genere": x["genere"], "nato": x["nato"], "elo": round(x["elo"]),
             "elo_max": round(x["max"]), "livello": x["stato"], "gare": x["n"], "vittorie": x["v"], "podi": x["podi"],
             "migliore": x["migliore"], "ultima": x["ultima"], "storico": x["storico"],
             "notion": esiti[x["g"]][1]["page"].replace("-", "") if esiti[x["g"]][0] == "abbinato" else None}
            for genere in GENERI for x in classifica(G, genere)]
    dati = {"aggiornato": oggi, "regole": {"partenza": ELO_PARTENZA, "k": K_BASE, "pesi": PESI, "gara_piena": GARA_PIENA,
                                           "soglie": [SOGLIA_MOSTRA, SOGLIA_STABILE]}, "gare": n_gare, "classifica": voci}
    (CARTELLA / FILE_JSON).write_text(json.dumps(dati, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def da_scrivere(x):
    return x["stato"] != "nascosto"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON {righe, athletes}: collaudo senza Notion")
    ap.add_argument("--oggi", default=dt.date.today().isoformat())
    args = ap.parse_args()
    prova = os.getenv("DRY_RUN", "true").strip().lower() != "false" or bool(args.da_raw)
    log(f"{NOME} {VERSIONE} · {args.oggi} · " + ("SOLO PROVA (non scrivo)" if prova else "LANCIO VERO"))
    if args.da_raw:
        raw = json.load(open(args.da_raw, encoding="utf-8"))
        risultati, righe, mancanti = raw["righe"], raw.get("athletes", []), []
    else:
        risultati = leggi_risultati()
        righe, mancanti = leggi_athletes()
    log(f"Righe lette dal db «{NOME_DB}»: {len(risultati)}")
    if len(risultati) < MINIMO_RIGHE:
        log(f"AVVISO: ne mancano almeno {MINIMO_RIGHE - len(risultati)}: Notion ne nasconde qualcuna.")
        if not prova:
            sys.exit("Mi fermo senza scrivere in Athletes. Rilancia più tardi.")
    if mancanti:
        log(f"AVVISO: in Athletes mancano le colonne {', '.join(mancanti)}.")
        if not prova:
            sys.exit("ERRORE: il lancio vero si ferma finché quelle colonne non esistono. Non ho scritto nulla.")

    gare, info, scarti = prepara(risultati)
    if not gare:
        sys.exit("ERRORE: nessuna gara utile.")
    titolo("CALCOLO")
    log(f"Gare usate: {len(gare)}, dal {gare[0]['data']} al {gare[-1]['data']} · piazzamenti: {sum(len(g['posti']) for g in gare)}")
    for motivo, n in scarti.most_common():
        log(f"  {motivo}: {n}")
    for liv in sorted({g["livello"] or "(vuoto)" for g in gare} - set(PESI)):
        log(f"  DA CONTROLLARE · livello senza peso «{liv}»: gare contate con peso 1")
    G, _ = calcola(gare, info, args.oggi)
    for genere, testo in TITOLI.items():
        stati = Counter(x["stato"] for x in G.values() if x["genere"] == genere)
        log(f"  {testo}: {sum(stati.values())} · stabili {stati['stabile']} · provvisori {stati['provvisorio']} · "
            f"non mostrati {stati['nascosto']}")

    titolo(f"BONTÀ DELLE PREVISIONI (dal {DATA_VERIFICA}, entrambi con almeno {SOGLIA_NUOVO} gare alle spalle)")
    prove = ([(f"Regole scelte (K {K_BASE})", {})] + [(f"Variante K {k}", {"k": k}) for k in ALTRI_K]
             + [("Variante livelli uguali", {"pesi": {p: 1 for p in PESI}}), ("Variante senza x1,5", {"nuovi": False}),
                ("Variante gare piccole = peso pieno", {"piccole": False})])
    for nome, opz in prove:
        log(f"  {nome:<36} {testo_bonta(calcola(gare, info, args.oggi, **opz)[1])}")
    gare_r, info_r, _ = prepara(risultati, recupera=False)
    log(f"  {'Variante caduti tutti esclusi (*)':<36} {testo_bonta(calcola(gare_r, info_r, args.oggi)[1])}")
    log("  (*) calcolata su meno confronti (mancano quelli con chi è caduto): il paragone alla pari è nella scheda 71 §10.2")
    log("  (favorito davanti: più alto è meglio; Brier e log-loss: più bassi è meglio)")

    titolo("CLASSIFICHE (primi 15 e tutti gli italiani)")
    for genere, testo in TITOLI.items():
        elenco = classifica(G, genere)
        log(f"\n{testo.upper()} · {len(elenco)} con ELO mostrato")
        for i, x in enumerate(elenco, 1):
            if i <= 15 or x["noc"] == "ITA":
                log(f"  {i:>3}. {x['nome'][:34]:<34} {x['noc'] or '---':<4}{x['elo']:6.0f}  gare {x['n']:<3} vittorie {x['v']:<3}"
                    f" ultima {x['ultima']}{'  (provvisorio)' if x['stato'] == 'provvisorio' else ''}")
    log("\nItaliani sotto soglia: " + ("; ".join(f"{x['nome']} ({x['n']} gare)" for x in G.values()
                                              if x["noc"] == "ITA" and x["stato"] == "nascosto") or "nessuno"))

    esiti = abbina(G, righe)
    gruppi = defaultdict(list)
    for g, e in esiti.items():
        gruppi[e[0]].append(g)
    titolo("ABBINAMENTO CON ATHLETES")
    log(f"Pagine di Athletes con una disciplina del BMX Racing: {len(righe)}")
    for e in ("abbinato", "incerto", "da creare"):
        log(f"  {e}: {len(gruppi[e])}" + (" (lo script non crea pagine)" if e == "da creare" else ""))
    log(f"  abbinati con ELO mostrato, cioè da scrivere: {sum(da_scrivere(G[g]) for g in gruppi['abbinato'])}")
    for g in gruppi["incerto"]:
        log(f"  INCERTO · {G[g]['nome']} ({G[g]['noc']}) -> {esiti[g][1]['nome']} ({esiti[g][1]['noc']}): {esiti[g][2]}")
    prese = {esiti[g][1]["page"] for g in gruppi["abbinato"]}
    log("  Pagine senza gare: " + ("; ".join(r["nome"] for r in righe if r["page"] not in prese) or "nessuna"))

    ordinati = sorted(G.values(), key=lambda x: (x["genere"], x["stato"] == "nascosto", -x["elo"]))
    scrivi_csv(FILE_CSV, ["Genere", "Nome", "NOC", "Nascita", "ELO", "Stato", "Gare", "Vittorie", "Podi", "Migliore", "Ultima", "Massimo",
                          "Athletes", "Pagina", "Motivo"],
               [[x["genere"], x["nome"], x["noc"], x["nato"], round(x["elo"]), x["stato"], x["n"], x["v"], x["podi"],
                 x["migliore"] or "", x["ultima"], round(x["max"]), esiti[x["g"]][0], (esiti[x["g"]][1] or {}).get("nome", ""), esiti[x["g"]][2]]
                for x in ordinati])
    salva_json(G, esiti, len(gare), args.oggi)
    if prova:
        log("\nProva terminata: in Notion non è stato scritto nulla.")
        return 0

    titolo("SCRITTURA IN ATHLETES")
    scritte = invariate = errori = nascosti = 0
    for g in gruppi["abbinato"]:
        if G[g]["stato"] == "nascosto":                      # troppo poche gare: l'ELO non è affidabile
            nascosti += 1
            continue
        try:
            if aggiorna_riga(esiti[g][1], round(G[g]["elo"]), ""):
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
