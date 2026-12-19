#!/usr/bin/env python3
"""Risultati Judo (tabelloni IJF) – repo map-q-la28 – versione 1.1 del 19/12/2026 (scheda 74).

Versione 1.1 (19/12/2026): correzione per i tornei di più giorni. Nella 1.0 un torneo letto a fine
prima giornata (es. World Masters di Dushanbe, 18/12/2026: 5 categorie, tutte con la finale) veniva
segnato "concluso" e poi ripreso sempre dal file, così le categorie dei giorni dopo non comparivano.
Ora:
  - la data di fine ufficiale si legge dall'elenco dei tornei IJF (competition.get_list, una richiesta
    per anno) e un torneo è "concluso" solo DOPO quella data (e con tutte le categorie finite), oppure
    7 giorni dopo l'ultimo incontro come prima;
  - un torneo già nel file si rilegge comunque se nel db (judo-incontri.json) la data dell'ultimo
    incontro è cambiata;
  - i tornei salvati dalla 1.0 restano validi: non si rilegge tutto.

Che cosa fa
-----------
Prepara il file judo-risultati.json, che usa la pagina judo-risultati.html: per ogni torneo IJF
dell'ELO judo e per ognuna delle 14 categorie di peso
  1. legge dall'interfaccia pubblica dell'IJF (data.ijf.org, azione "contest.find") tutti gli incontri,
     COMPRESI i forfait e i ritiri, che nel db Notion e nell'ELO non ci sono (decisione di Gualtiero
     del 09/12/2026: nella pagina si vedono, con l'etichetta «forf.»);
  2. disegna il TABELLONE UFFICIALE usando il numero dell'incontro (fight_no): l'IJF numera gli
     incontri nell'ordine del tabellone, turno per turno (tabellone da 64: 1-32 primo turno, 33-48,
     49-56, 57-60 quarti, 61-62 ripescaggi, 63-64 semifinali, 65-66 bronzi, 67 finale). I numeri che
     mancano sono i "bye" (chi passa il turno senza combattere). Il judoka in bianco sta in alto;
  3. aggiunge i RIPESCAGGI (chi perde nei quarti dei gruppi A e B si incontra; lo stesso per C e D)
     e le due FINALI PER IL BRONZO (vincitore del ripescaggio contro chi ha perso la semifinale
     dell'altra metà);
  4. accanto a ogni judoka mette l'ELO DI PARTENZA, cioè l'ELO judo del progetto prima del torneo,
     preso dallo "storico" di judo-elo.json (scritto da elo_judo.py nello stesso workflow).

I tornei sono quelli di judo-incontri.json (gli stessi dell'ELO e del db «🥋 Agente Judo»).
Le categorie già concluse vengono riprese dal judo-risultati.json pubblicato, senza richiederle
all'IJF: a ogni lancio si chiedono all'IJF solo i tornei nuovi o non ancora conclusi.
Non legge e non scrive Notion.

Uso
---
  python risultati_judo.py                           lancio normale (legge l'IJF)
  python risultati_judo.py --tutti                   rilegge dall'IJF anche i tornei già conclusi
  python risultati_judo.py --salva-raw raw.json      salva anche le risposte IJF lette
  python risultati_judo.py --da-raw raw.json         collaudo con risposte salvate (non chiama l'IJF)
  (--oggi AAAA-MM-GG cambia la data del giorno, per le prove)

Non servono librerie da installare (Python 3.10 o più recente).
"""
import argparse
import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from pathlib import Path

VERSIONE = "1.1"
VERSIONI_COMPATIBILI = {"1.0", "1.1"}   # file pubblicati che si possono riusare
CARTELLA = Path(__file__).resolve().parent
FILE_JSON = CARTELLA / "judo-risultati.json"    # prodotto da questo script, letto dalla pagina
FILE_ELO = CARTELLA / "judo-elo.json"           # prodotto da elo_judo.py (storico dell'ELO)
FILE_INCONTRI = CARTELLA / "judo-incontri.json" # prodotto da elo_judo.py (elenco dei tornei e degli incontri)

API = "https://data.ijf.org/api/get_json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
PAUSA_IJF = 0.4          # secondi tra una richiesta e l'altra, per non disturbare il sito IJF
GIORNI_CHIUSURA = 7      # un torneo finito da più di 7 giorni è "concluso" anche se manca qualche incontro
SOGLIA_PROVVISORIO = 10  # sotto i 10 incontri (o con un solo torneo) l'ELO di partenza è "provvisorio"
QUOTA_SENZA_PUNTI = 0.5  # come l'agente (scheda 19 §5.4): torneo in cui l'IJF ha registrato solo il vincitore

# categorie di peso IJF: id_weight -> (genere U/D, nome) – come in scrape_judo.py
PESI = {1: ("U", "-60 kg"), 2: ("U", "-66 kg"), 3: ("U", "-73 kg"), 4: ("U", "-81 kg"),
        5: ("U", "-90 kg"), 6: ("U", "-100 kg"), 7: ("U", "+100 kg"),
        8: ("D", "-48 kg"), 9: ("D", "-52 kg"), 10: ("D", "-57 kg"), 11: ("D", "-63 kg"),
        12: ("D", "-70 kg"), 13: ("D", "-78 kg"), 14: ("D", "+78 kg")}

# nomi IJF dei turni -> sigla usata nel json e nella pagina
TURNO = {"Round of 128": "R128", "Round of 64": "R64", "Round of 32": "R32", "Round of 16": "R16",
         "Quarter-Final": "QF", "Semi-Final": "SF", "Final": "F", "Repechage": "REP", "Bronze": "BR"}
# turni del tabellone principale, dal più grande; la dimensione del tabellone di ognuno
DIM_TURNO = {"R128": 128, "R64": 64, "R32": 32, "R16": 16, "QF": 8, "SF": 4, "F": 2}


# ------------------------------------------------------------------ strumenti
def avviso(avvisi, testo):
    avvisi.append(testo)
    print("  AVVISO:", testo)


def n(v):
    """Numero intero da un valore IJF (testo, numero o vuoto)."""
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def pulisci(v):
    return re.sub(r"\s+", " ", str(v)).strip() if isinstance(v, (str, int, float)) else ""


def chiama_ijf(**parametri):
    """Una richiesta all'interfaccia IJF; riprova fino a 4 volte se il sito è lento o in errore."""
    url = API + "?" + urllib.parse.urlencode({f"params[{k}]": v for k, v in parametri.items()})
    ultimo = None
    for tentativo in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=60) as r:
                dati = json.loads(r.read().decode("utf-8"))
            time.sleep(PAUSA_IJF)
            return dati
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            ultimo = e
            time.sleep(2 + 3 * tentativo)
    raise RuntimeError(f"interfaccia IJF non raggiungibile ({ultimo})")


def parse_data(v):
    """'2026/12/20' o '2026-12-20 …' -> '2026-12-20'; "" se non riconosciuta (come nell'agente)."""
    m = re.match(r"(\d{4})[/-](\d{2})[/-](\d{2})", str(v or ""))
    return f"{m.group(1)}-{m.group(2)}-{m.group(3)}" if m else ""


def date_ufficiali(anni, avvisi):
    """{id torneo: (primo giorno, ultimo giorno)} dall'elenco dei tornei IJF (una richiesta per anno)."""
    out = {}
    for anno in sorted(anni):
        try:
            dati = chiama_ijf(action="competition.get_list", year=anno)
        except RuntimeError as e:
            avviso(avvisi, f"elenco dei tornei IJF {anno} non letto ({e}): uso le date del db")
            continue
        for c in dati if isinstance(dati, list) else []:
            out[str(c.get("id_competition"))] = (parse_data(c.get("date_from")), parse_data(c.get("date_to")))
    return out


def leggi_incontri_ijf(cid):
    """{id_weight: [incontri IJF]} di un torneo (14 richieste, una per categoria)."""
    out = {}
    for wid in PESI:
        dati = chiama_ijf(action="contest.find", id_competition=cid, id_weight=wid, limit=1000)
        lista = dati.get("contests") if isinstance(dati, dict) else None
        out[str(wid)] = lista if isinstance(lista, list) else []
    return out


# ------------------------------------------------------------------ punteggi
def lato(c, s):
    """Punteggio di un lato ('w' bianco, 'b' blu) come nel db: I, 1W, 1Y, 2S, HM; "0" se vuoto."""
    parti = []
    if n(c.get(f"ippon_{s}")) > 0:
        parti.append("I")
    if n(c.get(f"waza_{s}")) > 0:
        parti.append(f"{n(c.get(f'waza_{s}'))}W")
    if n(c.get(f"yuko_{s}")) > 0:
        parti.append(f"{n(c.get(f'yuko_{s}'))}Y")
    if n(c.get(f"penalty_{s}")) > 0:
        parti.append(f"{n(c.get(f'penalty_{s}'))}S")
    if n(c.get(f"hsk_{s}")) > 0:
        parti.append("HM")
    return " ".join(parti) or "0"


def spiega(c, win, lose):
    """True se il punteggio spiega la vittoria (stesse regole dell'agente, scheda 19 §5.4)."""
    if n(c.get(f"hsk_{lose}")) > 0 or n(c.get(f"penalty_{lose}")) >= 3:
        return True
    if n(c.get(f"ippon_{win}")) > 0:
        return True
    wz, lz = n(c.get(f"waza_{win}")), n(c.get(f"waza_{lose}"))
    return wz > lz or (wz == lz and n(c.get(f"yuko_{win}")) > n(c.get(f"yuko_{lose}")))


def vuoto(c):
    """Incontro senza punti né sanzioni e con durata zero."""
    nessuno = all(lato(c, s) == "0" for s in ("w", "b"))
    return nessuno and re.fullmatch(r"[0:]*", pulisci(c.get("duration"))) is not None


def tipo_vittoria(c, win, lose, senza_punti):
    """Etichetta del modo di vittoria (stessa precedenza dell'ELO, scheda 19 §5.4).

    HSK = lo sconfitto ha hansoku-make o 3 shido · GS = golden score · FOR = forfait o ritiro
    (il punteggio non spiega la vittoria) · ND = torneo in cui l'IJF ha registrato solo il vincitore ·
    "" = ippon o waza-ari nel tempo regolamentare.
    """
    if not spiega(c, win, lose):
        return "ND" if senza_punti and vuoto(c) else "FOR"
    if n(c.get(f"hsk_{lose}")) > 0 or n(c.get(f"penalty_{lose}")) >= 3:
        return "HSK"
    if str(c.get("gs")) == "1":
        return "GS"
    return ""


# ------------------------------------------------------------------ ELO di partenza
class EloPartenza:
    """ELO judo di ogni judoka prima di un torneo, dallo storico di judo-elo.json."""

    def __init__(self, elo, incontri):
        self.storico = {a["id_ijf"]: a.get("storico") or [] for a in (elo or {}).get("atleti", [])}
        # incontri e tornei di ogni judoka prima di una certa data (per il corsivo «provvisorio»)
        self.date = defaultdict(list)            # id IJF -> [(data, id torneo), ...]
        if incontri:
            jud = [j[0] for j in incontri.get("judoka", [])]
            tor = [t[0] for t in incontri.get("tornei", [])]
            for m in incontri.get("incontri", []):
                for i in (m[4], m[5]):
                    if 0 <= i < len(jud):
                        self.date[jud[i]].append((m[1], tor[m[0]] if 0 <= m[0] < len(tor) else ""))

    def valore(self, pid, cid, inizio):
        """(ELO, livello): livello "n" = primo torneo nei dati, "p" = provvisorio, "" = normale."""
        st = self.storico.get(pid)
        if st is None:
            return None, ""                       # judoka senza ELO (es. solo incontri a forfait)
        prima = None
        for d, v, t in st:
            if str(t) == str(cid) or (inizio and d >= inizio):
                break
            prima = v
        if prima is None:
            return None, "n"
        precedenti = [(d, t) for d, t in self.date.get(pid, []) if str(t) != str(cid) and (not inizio or d < inizio)]
        tornei = {t for _, t in precedenti}
        prov = self.date and (len(precedenti) < SOGLIA_PROVVISORIO or len(tornei) < 2)
        return round(prima), "p" if prov else ""


# ------------------------------------------------------------------ una categoria
def dimensione(contests):
    """Dimensione del tabellone principale (64, 32…): dal codice del turno IJF, altrimenti dai turni presenti."""
    for c in contests:
        m = re.search(r"_(\d+)_", str(c.get("round_code") or ""))
        if m:
            d = int(m.group(1)) - 3              # n. incontri = (D-1) + 2 ripescaggi + 2 bronzi -> D = totale - 3
            if d >= 8 and d & (d - 1) == 0:
                return d
    dims = [DIM_TURNO[TURNO[pulisci(c.get("round_name"))]] for c in contests
            if TURNO.get(pulisci(c.get("round_name"))) in DIM_TURNO]
    return max(dims) if dims else 0


def numerazione(d):
    """Primo numero di incontro di ogni turno nel tabellone da d (schema IJF verificato il 09/12/2026).

    Turni principali fino ai quarti di fila, poi 2 ripescaggi, 2 semifinali, 2 bronzi, la finale.
    """
    inizio, k, dim = {}, 1, d
    while dim >= 8:
        sig = next(s for s, v in DIM_TURNO.items() if v == dim)
        inizio[sig] = k
        k += dim // 2
        dim //= 2
    inizio["REP"] = k
    inizio["SF"] = k + 2
    inizio["BR"] = k + 4
    inizio["F"] = k + 6
    return inizio


def costruisci_gara(cid, wid, contests, elo, inizio_torneo, senza_punti, avvisi, etichetta):
    """Gara (categoria di un torneo) nel formato di judo-risultati.json, oppure None se è vuota."""
    contests = [c for c in contests if str(c.get("bye")) != "1"
                and pulisci(c.get("age")).lower() in ("", "seniors", "senior")]
    if not contests:
        return None
    s, idx = [], {}                              # judoka: [nome, NOC, ELO, livello, ID IJF]

    def giudoka(c, col):
        pid = str(c.get(f"id_person_{col}") or "").strip()
        if not pid:
            return -1
        if pid not in idx:
            nome = f"{pulisci(c.get(f'family_name_{col}'))} {pulisci(c.get(f'given_name_{col}'))}".strip()
            e, liv = elo.valore(pid, cid, inizio_torneo)
            idx[pid] = len(s)
            s.append([nome or pid, pulisci(c.get(f"country_short_{col}")).upper(), e, liv, pid])
        return idx[pid]

    def incontro(c):
        """[a, b, vincitore, punti a, punti b, tipo, stato]: a = bianco, b = blu."""
        a, b = giudoka(c, "white"), giudoka(c, "blue")
        wid_ = str(c.get("id_winner") or "")
        fatto = str(c.get("is_finished")) == "1" and wid_ not in ("", "0")
        v = 0
        if fatto:
            v = 1 if wid_ == str(c.get("id_person_white")) else 2 if wid_ == str(c.get("id_person_blue")) else 0
        if not v:
            return [a, b, 0, "", "", "", "N"]
        win, lose = ("w", "b") if v == 1 else ("b", "w")
        return [a, b, v, lato(c, "w"), lato(c, "b"), tipo_vittoria(c, win, lose, senza_punti), "F"]

    d = dimensione(contests)
    if d < 2:
        avviso(avvisi, f"{etichetta}: tabellone non riconosciuto, incontri solo in elenco")
    num = numerazione(d) if d >= 8 else {}
    turni = [sig for sig, v in DIM_TURNO.items() if v <= d]     # colonne dell'albero, dal primo turno alla finale
    caselle, rip, bronzi, extra = {}, {}, {}, []
    fuori_schema = False
    for c in sorted(contests, key=lambda c: n(c.get("fight_no"))):
        sig, fn = TURNO.get(pulisci(c.get("round_name"))), n(c.get("fight_no"))
        x = incontro(c)
        if sig in ("REP", "BR") and num:
            pos = fn - num[sig]
            if 0 <= pos < 2:
                (rip if sig == "REP" else bronzi)[pos] = x
                continue
        elif sig in turni and num:
            col, pos = turni.index(sig), fn - num[sig]
            if 0 <= pos < DIM_TURNO[sig] // 2 and (col, pos) not in caselle:
                caselle[(col, pos)] = x
                continue
        elif sig in turni and d in (2, 4):
            # tabellone piccolo (senza quarti): si va in ordine di numero d'incontro
            col = turni.index(sig)
            pos = sum(1 for (cc, _) in caselle if cc == col)
            caselle[(col, pos)] = x
            continue
        if sig in turni or sig in ("REP", "BR"):
            fuori_schema = True
        extra.append(x + [pulisci(c.get("round_name")) or "?"])
    if fuori_schema:
        avviso(avvisi, f"{etichetta}: alcuni incontri non rientrano nello schema dei numeri IJF (sono nell'elenco «Altri incontri»)")

    # bye: chi compare in un turno senza aver combattuto nel turno prima -> riquadro "bye" sotto di lui
    for (col, pos), x in sorted(caselle.items()):
        if col == 0:
            continue
        for lato_, sorg in ((0, 2 * pos), (1, 2 * pos + 1)):
            if x[lato_] >= 0 and (col - 1, sorg) not in caselle:
                caselle[(col - 1, sorg)] = [x[lato_], -1, 1, "", "", "", "F"]
    # turni ancora da disputare: il vincitore sale nel riquadro del turno dopo
    for col in range(len(turni) - 1):
        for (cc, pos), x in sorted(caselle.items()):
            if cc != col or x[6] != "F" or x[2] not in (1, 2):
                continue
            chi = x[0] if x[2] == 1 else x[1]
            dopo = (col + 1, pos // 2)
            if dopo not in caselle:
                caselle[dopo] = [-1, -1, 0, "", "", "", "N"]
            y = caselle[dopo]
            if y[6] == "N" and y[pos % 2] < 0:
                y[pos % 2] = chi

    c_out = [[col, pos] + x for (col, pos), x in sorted(caselle.items())]
    finale = caselle.get((len(turni) - 1, 0)) if turni else None
    gruppi = ["A-B", "C-D"]
    rip_out = [{"nome": gruppi[i], "c": [rip[i]] if i in rip else [], "bronzo": bronzi.get(i)}
               for i in range(2) if i in rip or i in bronzi]
    podio = None
    if finale and finale[6] == "F" and finale[2] in (1, 2):
        oro, arg = (finale[0], finale[1]) if finale[2] == 1 else (finale[1], finale[0])
        br = [(b[0] if b[2] == 1 else b[1]) for b in bronzi.values() if b[6] == "F" and b[2] in (1, 2)]
        podio = {"oro": oro, "argento": arg, "bronzi": br}
    giocati = sum(1 for x in list(caselle.values()) + list(rip.values()) + list(bronzi.values()) + [e[:7] for e in extra]
                  if x[6] == "F" and x[1] >= 0)
    genere, cat = PESI[wid]
    return {
        "torneo": cid, "genere": genere, "cat": cat,
        "stato": "concluso" if podio else "in corso",
        "giocati": giocati, "turni": turni, "s": s, "c": c_out,
        "rip": rip_out, "extra": extra, "podio": podio,
    }


# ------------------------------------------------------------------ tutto il torneo
def costruisci_torneo(cid, nome, tipo, inizio, fine, per_peso, elo, avvisi):
    """(torneo, {chiave: gara}) a partire dalle risposte IJF di un torneo."""
    # torneo senza punteggi? (come l'agente: almeno metà degli incontri con vincitore sono "vuoti")
    tutti = [c for lista in per_peso.values() for c in lista
             if str(c.get("is_finished")) == "1" and str(c.get("id_winner") or "") not in ("", "0")]
    non_spiegati = 0
    for c in tutti:
        v = "w" if str(c.get("id_winner")) == str(c.get("id_person_white")) else "b"
        if not spiega(c, v, "b" if v == "w" else "w") and vuoto(c):
            non_spiegati += 1
    senza_punti = bool(tutti) and non_spiegati >= QUOTA_SENZA_PUNTI * len(tutti)
    gare = {}
    for wid in PESI:
        g = costruisci_gara(cid, wid, per_peso.get(str(wid)) or [], elo, inizio, senza_punti, avvisi,
                            f"{nome} {PESI[wid][0]} {PESI[wid][1]}")
        if g:
            gare[f"{cid}|{g['genere']}|{g['cat']}"] = g
    t = {"id": cid, "nome": nome, "tipo": tipo, "inizio": inizio, "fine": fine,
         "url": f"https://www.ijf.org/competition/{cid}", "gare": list(gare),
         "senza_punti": senza_punti}
    return t, gare


def aggiorna_elo(gara, cid, inizio, elo):
    """Ricalcola l'ELO di partenza di una gara ripresa dal file (l'ELO viene ricalcolato ogni lunedì)."""
    for p in gara["s"]:
        if len(p) >= 5:
            p[2], p[3] = elo.valore(p[4], cid, inizio)


def main():
    ap = argparse.ArgumentParser(description="Prepara judo-risultati.json (tabelloni IJF con ELO di partenza)")
    ap.add_argument("--tutti", action="store_true", help="rilegge dall'IJF anche i tornei già conclusi")
    ap.add_argument("--salva-raw", help="salva anche le risposte IJF lette (per i collaudi)")
    ap.add_argument("--da-raw", help="usa risposte IJF salvate invece di chiamare l'IJF")
    ap.add_argument("--oggi", help="data del giorno AAAA-MM-GG (per le prove)")
    args = ap.parse_args()
    oggi = datetime.date.fromisoformat(args.oggi) if args.oggi else datetime.date.today()
    avvisi = []

    def leggi(f):
        try:
            return json.loads(Path(f).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    elo_json, inc_json = leggi(FILE_ELO), leggi(FILE_INCONTRI)
    if not inc_json:
        sys.exit(f"ERRORE: non trovo {FILE_INCONTRI.name} (lo prepara elo_judo.py): non so quali tornei leggere.")
    if not elo_json:
        avviso(avvisi, f"{FILE_ELO.name} non trovato: la pagina sarà senza ELO di partenza")
    elo = EloPartenza(elo_json, inc_json)
    vecchio = leggi(FILE_JSON) or {}
    vecchie_gare = vecchio.get("gare", {}) if vecchio.get("versione") in VERSIONI_COMPATIBILI else {}
    vecchi_tornei = {t["id"]: t for t in vecchio.get("tornei", [])} if vecchie_gare else {}
    raw = leggi(args.da_raw) if args.da_raw else None
    salvati = {}
    elenco = sorted(inc_json.get("tornei", []), key=lambda t: (t[3] or "", t[0]))
    # date ufficiali (primo e ultimo giorno) dall'IJF; nelle prove con --da-raw dalla chiave "_date"
    if raw is not None:
        ufficiali = {k: tuple(v) for k, v in (raw.get("_date") or {}).items()}
    else:
        ufficiali = date_ufficiali({(t[3] or oggi.isoformat())[:4] for t in elenco}, avvisi)

    tornei, gare = [], {}
    print(f"Tornei dell'ELO judo: {len(elenco)}")
    for cid, nome, tipo, inizio, fine in elenco:
        cid = str(cid)
        fine_db = fine                                   # giorno dell'ultimo incontro scritto nel db
        u_inizio, u_fine = ufficiali.get(cid, ("", ""))
        inizio, fine = u_inizio or inizio, max(u_fine or "", fine or "")   # date mostrate nella pagina
        prima = vecchi_tornei.get(cid)
        # si riprende dal file solo un torneo concluso, e solo se nel db non sono arrivati incontri di
        # giorni nuovi (nella 1.0 "fine" era il giorno dell'ultimo incontro del db)
        stesso_db = prima and prima.get("fine_db", prima.get("fine")) == fine_db
        if prima and prima.get("stato") == "concluso" and stesso_db and not args.tutti and not (raw and cid in raw):
            # torneo già concluso: si riprende dal file pubblicato, ricalcolando solo l'ELO di partenza
            for k in prima["gare"]:
                if k in vecchie_gare:
                    aggiorna_elo(vecchie_gare[k], cid, inizio, elo)
                    gare[k] = vecchie_gare[k]
            prima.setdefault("fine_db", fine_db)
            tornei.append(prima)
            print(f"  {nome}: ripreso dal file pubblicato ({len(prima['gare'])} categorie)")
            continue
        try:
            per_peso = (raw or {}).get(cid) if raw else leggi_incontri_ijf(cid)
        except RuntimeError as e:
            avviso(avvisi, f"{nome}: {e}")
            if prima:                              # se l'IJF non risponde tengo la versione precedente
                tornei.append(prima)
                gare.update({k: vecchie_gare[k] for k in prima["gare"] if k in vecchie_gare})
            continue
        if per_peso is None:
            avviso(avvisi, f"{nome}: nessun dato (manca nelle risposte salvate)")
            continue
        salvati[cid] = per_peso
        t, g = costruisci_torneo(cid, nome, tipo, inizio, fine, per_peso, elo, avvisi)
        t["fine_db"] = fine_db
        # torneo concluso: tutte le categorie con la finale E passato l'ultimo giorno (ufficiale se noto,
        # altrimenti almeno il giorno dopo l'ultimo incontro); oppure 7 giorni dopo l'ultimo incontro
        giorno = datetime.timedelta(days=1)
        ultimo = datetime.date.fromisoformat(u_fine) if u_fine else (
            datetime.date.fromisoformat(fine_db) + giorno if fine_db else None)
        passato = ultimo is not None and oggi > ultimo
        finito = fine_db and datetime.date.fromisoformat(fine_db) < oggi - datetime.timedelta(days=GIORNI_CHIUSURA)
        concluse = sum(1 for x in g.values() if x["stato"] == "concluso")
        t["incontri"] = sum(x["giocati"] for x in g.values())
        t["concluse"] = concluse
        t["stato"] = "concluso" if g and ((concluse == len(g) and passato) or finito) else "in corso"
        tornei.append(t)
        gare.update(g)
        print(f"  {nome}: {len(g)} categorie ({concluse} concluse), {t['incontri']} incontri"
              + (" · torneo senza punteggi (solo il vincitore)" if t["senza_punti"] else ""))

    n_inc = sum(t.get("incontri", 0) for t in tornei)
    uscita = {
        "aggiornato": oggi.isoformat(), "versione": VERSIONE,
        "elo": {"aggiornato": elo_json.get("aggiornato"), "soglia_provvisorio": SOGLIA_PROVVISORIO} if elo_json else None,
        "campi_judoka": ["nome", "NOC", "ELO di partenza", "livello (n = primo torneo, p = provvisorio)", "ID IJF"],
        "campi_casella": ["colonna", "posizione", "a (bianco)", "b (blu)", "vincitore 1/2/0", "punteggio a",
                          "punteggio b", "tipo (HSK, GS, FOR, ND)", "stato F/N"],
        "campi_incontro": ["a (bianco)", "b (blu)", "vincitore 1/2/0", "punteggio a", "punteggio b", "tipo", "stato F/N"],
        "n_incontri": n_inc, "tornei": tornei, "gare": gare, "avvisi": avvisi,
    }
    testo = json.dumps(uscita, ensure_ascii=False, separators=(",", ":"))
    FILE_JSON.write_text(testo, encoding="utf-8")
    if args.salva_raw:
        Path(args.salva_raw).write_text(json.dumps(salvati, ensure_ascii=False), encoding="utf-8")
    print(f"{FILE_JSON.name}: {len(tornei)} tornei, {len(gare)} categorie, {n_inc} incontri, "
          f"{len(testo) // 1024} KB, {len(avvisi)} avvisi")


if __name__ == "__main__":
    main()
