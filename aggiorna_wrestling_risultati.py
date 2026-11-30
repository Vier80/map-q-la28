#!/usr/bin/env python3
"""Risultati Wrestling (tabelloni UWW) – versione 1.0 del 30/11/2026, scheda 63.

Che cosa fa
-----------
Legge da Notion tutti gli incontri del db "🤼 Agente Wrestling" (scritti ogni sera dall'agente
wrestling) e scrive il file wrestling-risultati.json, che usa la pagina wrestling-risultati.html.

Per ogni torneo, stile e categoria di peso (tutte e 30 le categorie, anche le non olimpiche):
  1. ricostruisce il TABELLONE ad albero (qualificazione, sedicesimi, ottavi, quarti, semifinali,
     finale) partendo dai risultati: chi vince un incontro passa al turno dopo, quindi da ogni
     incontro si risale ai due incontri vinti prima dai due lottatori. Il primo lottatore di ogni
     incontro (Player 1, cioè "entry1" nei dati UWW) va nella riga in alto [DA VERIFICARE a vista
     con un tabellone di uww.org];
  2. se la categoria è ancora in corso (manca la finale) disegna lo stesso il tabellone con gli
     incontri già disputati e i turni successivi «da disputare» (decisione di Gualtiero del
     30/11/2026: il Draw è sempre visibile);
  3. ricostruisce il RIPESCAGGIO: chi ha perso contro uno dei due finalisti entra nel ripescaggio
     della sua metà; il vincitore del ripescaggio lotta per il bronzo (turno "Final 3-5");
  4. per le categorie a GIRONE (turni "Round n", oppure "A | Round n" e "B | Round n") calcola la
     classifica del girone; nei tornei a due gironi aggiunge semifinali, finale e "Final 3-4";
  5. accanto a ogni lottatore mette l'ELO A INIZIO TORNEO, preso da wrestling-elo.json
     (scritto dal workflow "ELO Wrestling"): è l'ultimo valore dello storico prima del torneo.
     ELO FS per stile libero e femminile, ELO GR per la greco-romana.

Non crea né modifica nulla in Notion: legge soltanto.

Uso
---
  NOTION_TOKEN=... python aggiorna_wrestling_risultati.py
  NOTION_TOKEN=... python aggiorna_wrestling_risultati.py --salva-raw raw.json   (salva anche le righe lette)
  python aggiorna_wrestling_risultati.py --da-raw raw.json                        (prova senza Notion)

Non servono librerie da installare (solo Python 3.10 o più recente).
"""
import argparse
import datetime
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from collections import Counter, defaultdict
from pathlib import Path

VERSIONE = "1.0"
CARTELLA = Path(__file__).resolve().parent
FILE_JSON = "wrestling-risultati.json"
FILE_ELO = "wrestling-elo.json"                # prodotto da elo_wrestling.py (workflow "ELO Wrestling")
NOTION_VERSION = "2025-09-03"
DB_WRESTLING = "40ef48c9-aad9-809e-995f-000b5420780c"   # data source "🤼 Agente Wrestling"

# Colonne del db "🤼 Agente Wrestling" lette dallo script (nomi ESATTI, scheda 22 §5.1)
COLONNE = ["Player 1", "NOC 1", "ID UWW 1", "Player 2", "NOC 2", "ID UWW 2", "Stile", "Categoria",
           "Score", "Vincitore", "Turno", "Torneo", "Tipo Torneo", "Data", "Fonte", "ID Univoco"]

STILI = ["Freestyle", "Greco-Roman", "Women's Wrestling"]          # ordine di presentazione
POOL_DI_STILE = {"Freestyle": "FS", "Women's Wrestling": "FS", "Greco-Roman": "GR"}
# le 18 categorie olimpiche (provvisorie, scheda 03): le altre 12 si mostrano con il segno 🔴
OLIMPICHE = {"Freestyle": [57, 65, 74, 86, 97, 125],
             "Greco-Roman": [60, 67, 77, 87, 97, 130],
             "Women's Wrestling": [50, 53, 57, 62, 68, 76]}

# Turni del tabellone principale, dal primo all'ultimo, con il codice usato nel json
TURNI_TABELLONE = ["Qualif.", "1/16 Final", "1/8 Final", "1/4 Final", "1/2 Final", "Final 1-2"]
CODICE_TURNO = {"Qualif.": "Q", "1/16 Final": "R32", "1/8 Final": "R16", "1/4 Final": "QF",
                "1/2 Final": "SF", "Final 1-2": "F"}
# quante caselle (incontri) ha un turno completo: serve quando manca qualche turno
INCONTRI_TURNO = {"1/16 Final": 16, "1/8 Final": 8, "1/4 Final": 4, "1/2 Final": 2, "Final 1-2": 1}
RIPESCAGGIO = "Repechage"
BRONZO_TABELLONE = "Final 3-5"     # due finali per il bronzo (ripescaggio contro semifinalista battuto)
BRONZO_GIRONI = "Final 3-4"        # una finale per il bronzo nei tornei a due gironi
RE_GIRONE = re.compile(r"^(?:([AB]) \| )?Round (\d+)$")

# ELO: incontri che l'ELO non conta (scheda 22 §6.1) e soglia sotto cui l'ELO è "provvisorio"
ESCLUSI_ELO = {"VFO", "VIN"}
SOGLIA_PROVVISORIO = 6             # si legge anche da wrestling-elo.json ("regole")
GIORNI_CHIUSURA = 7                # torneo finito da più di 7 giorni = concluso anche se manca qualcosa

LIMITE_NOTION = 10000              # una ricerca dell'API Notion restituisce al massimo 10.000 righe


# ================================================================ NOTION (come aggiorna_wrestling_performance.py 2.1)
def chiama(percorso, corpo, metodo="POST"):
    """Manda una richiesta all'API di Notion e restituisce la risposta (dizionario)."""
    token = os.environ.get("NOTION_TOKEN")
    if not token:
        sys.exit("Manca NOTION_TOKEN.")
    dati = json.dumps(corpo).encode() if corpo is not None else None
    richiesta = urllib.request.Request(
        f"https://api.notion.com/v1/{percorso}", data=dati, method=metodo,
        headers={"Authorization": f"Bearer {token}", "Notion-Version": NOTION_VERSION,
                 "Content-Type": "application/json"})
    for tentativo in range(5):
        try:
            with urllib.request.urlopen(richiesta, timeout=90) as risposta:
                return json.load(risposta)
        except urllib.error.HTTPError as errore:
            testo_err = errore.read().decode(errors="replace")
            if errore.code in (429, 500, 502, 503, 504) and tentativo < 4:   # Notion occupato: riprovo
                time.sleep(2 ** tentativo)
                continue
            if errore.code == 404:
                sys.exit('Notion non trova il database "Agente Wrestling": aprilo in Notion, '
                         '••• > Connessioni, aggiungi la stessa connessione della mappa.')
            sys.exit(f"Errore Notion {errore.code}: {testo_err}")
        except urllib.error.URLError as errore:
            if tentativo < 4:
                time.sleep(2 ** tentativo)
                continue
            sys.exit(f"Notion non raggiungibile: {errore}")


def valore(p):
    """Trasforma una proprietà Notion in un valore semplice (testo, data, url...)."""
    if not p:
        return None
    t = p.get("type")
    if t in ("title", "rich_text"):
        return "".join(x["plain_text"] for x in p[t])
    if t == "select":
        return (p["select"] or {}).get("name")
    if t == "date":
        return (p["date"] or {}).get("start")
    if t == "url":
        return p["url"]
    return None


def fette_per_stile(tipo_col):
    """Le ricerche in cui dividere la lettura (limite delle 10.000 righe, scheda 30):
    una per stile, più «altri stili» e «Stile vuoto» come rete di sicurezza."""
    t = tipo_col if tipo_col in ("select", "rich_text") else "select"
    fette = [(s, {"property": "Stile", t: {"equals": s}}) for s in STILI]
    fette.append(("altri stili", {"and": [{"property": "Stile", t: {"does_not_equal": s}} for s in STILI]
                                  + [{"property": "Stile", t: {"is_not_empty": True}}]}))
    fette.append(("Stile vuoto", {"property": "Stile", t: {"is_empty": True}}))
    return fette


def leggi_notion():
    """Legge TUTTE le righe del db "Agente Wrestling", divise per Stile (100 alla volta)."""
    schema = chiama(f"data_sources/{DB_WRESTLING}", None, metodo="GET")
    tipo_stile = ((schema.get("properties") or {}).get("Stile") or {}).get("type", "select")
    righe, viste, conteggi = [], set(), []
    for etichetta, filtro in fette_per_stile(tipo_stile):
        lette, cursore = 0, None
        while True:
            corpo = {"page_size": 100, "filter": filtro}
            if cursore:
                corpo["start_cursor"] = cursore
            r = chiama(f"data_sources/{DB_WRESTLING}/query", corpo)
            for pg in r["results"]:
                lette += 1
                if pg["id"] in viste:
                    continue
                viste.add(pg["id"])
                p = pg["properties"]
                righe.append({c: valore(p.get(c)) for c in COLONNE})
            if not r.get("has_more"):
                break
            cursore = r["next_cursor"]
        if lette >= LIMITE_NOTION:
            sys.exit(f"ERRORE: Stile «{etichetta}»: {lette} righe lette, è il limite di una ricerca dell'API "
                     f"Notion ({LIMITE_NOTION}): mi fermo. Bisogna dividere ancora la lettura (Stile e Torneo).")
        conteggi.append((etichetta, lette))
    print("Agente Wrestling, righe lette per Stile: " + " · ".join(f"{e} {n}" for e, n in conteggi))
    print(f"Agente Wrestling: {len(righe)} incontri letti da Notion")
    return righe


# ================================================================ LETTURA DEGLI INCONTRI
def pulisci(testo):
    """Toglie gli spazi doppi e quelli all'inizio e alla fine."""
    return re.sub(r"\s+", " ", testo or "").strip()


RE_SCORE = re.compile(r"^(?:(\d+)\s*-\s*(\d+))?\s*(?:\(\s*([^)]*?)\s*\))?$")


def leggi_score(score):
    """'6-2 (VPO1)' -> (6, 2, 'VPO1'); '(VFO)' -> (None, None, 'VFO')."""
    m = RE_SCORE.match(pulisci(score))
    if not m:
        return None, None, ""
    p1 = int(m.group(1)) if m.group(1) else None
    p2 = int(m.group(2)) if m.group(2) else None
    return p1, p2, (m.group(3) or "").upper()


def kg(categoria):
    m = re.match(r"\d+", categoria or "")
    return int(m.group()) if m else 999


def slug_di(r):
    """Codice del torneo: la prima parte di "ID Univoco" (es. "senior-world-championships-0").
    Se manca, l'ultima parte dell'indirizzo in "Fonte", altrimenti il nome del torneo."""
    uid = pulisci(r.get("ID Univoco"))
    if "|" in uid:
        return uid.split("|")[0]
    fonte = (r.get("Fonte") or "").split("?")[0].rstrip("/")
    if fonte:
        return fonte.split("/")[-1]
    return pulisci(r.get("Torneo")) or "?"


def prepara(righe, avvisi):
    """Controlla ogni riga e la trasforma in un incontro con il vincitore già individuato.
    Il vincitore si prende SEMPRE dalla colonna "Vincitore" (Player 1 non è sempre chi vince)."""
    incontri, visti = [], set()
    for r in righe:
        p1, p2, vinc = pulisci(r.get("Player 1")), pulisci(r.get("Player 2")), pulisci(r.get("Vincitore"))
        uid = pulisci(r.get("ID Univoco"))
        if uid and uid in visti:                     # incontro doppio in Notion: lo conto una volta
            avvisi.append(f"ID Univoco doppio, contato una volta sola: {uid}")
            continue
        visti.add(uid)
        if not p1 or not p2:
            continue
        w = 1 if vinc == p1 else 2 if vinc == p2 else 0
        if not w or p1 == p2:
            avvisi.append(f"Vincitore «{vinc}» non riconosciuto, riga ignorata: {p1} vs {p2} "
                          f"({pulisci(r.get('Torneo'))} {r.get('Stile')} {r.get('Categoria')})")
            continue
        s1, s2, tipo = leggi_score(r.get("Score"))
        incontri.append({
            "slug": slug_di(r), "torneo": pulisci(r.get("Torneo")) or "?", "tipo_torneo": pulisci(r.get("Tipo Torneo")),
            "fonte": (r.get("Fonte") or "").strip(), "stile": r.get("Stile") or "?", "cat": pulisci(r.get("Categoria")) or "?",
            "turno": pulisci(r.get("Turno")), "data": (r.get("Data") or "")[:10], "uid": uid,
            "p": [p1, p2], "noc": [pulisci(r.get("NOC 1")), pulisci(r.get("NOC 2"))],
            "id": [pulisci(r.get("ID UWW 1")), pulisci(r.get("ID UWW 2"))],
            "punti": [s1, s2], "tipo": tipo, "w": w})
    return incontri


# ================================================================ ELO A INIZIO TORNEO
class EloInizio:
    """Legge wrestling-elo.json e calcola l'ELO di ogni lottatore all'inizio di un torneo.

    ELO a inizio torneo = l'ultimo valore dello "storico" con data precedente al primo giorno del torneo.
    Livello: "n" = primo torneo nei dati ELO (parte da 1500, nella pagina «—»);
             "p" = provvisorio (meno di SOGLIA_PROVVISORIO incontri validi prima del torneo, in corsivo);
             ""  = normale.
    """

    def __init__(self, incontri, avvisi):
        self.ok = False
        self.soglia = SOGLIA_PROVVISORIO
        try:
            elo = json.loads((CARTELLA / FILE_ELO).read_text(encoding="utf-8"))
            self.storico = {(a["pool"], str(a["id_uww"])): a.get("storico") or [] for a in elo["atleti"]}
            self.soglia = (elo.get("regole") or {}).get("soglia_provvisorio") or SOGLIA_PROVVISORIO
            self.aggiornato = elo.get("aggiornato")
            self.ok = True
        except FileNotFoundError:
            avvisi.append(f"{FILE_ELO} non trovato: la pagina resta senza ELO")
        except (ValueError, KeyError) as errore:
            avvisi.append(f"{FILE_ELO} non leggibile ({errore}): la pagina resta senza ELO")
        # date degli incontri validi per l'ELO di ogni lottatore (pool, ID UWW), per contare quelli
        # disputati prima di un torneo (stesse esclusioni di elo_wrestling.py: VFO, VIN, ID mancanti)
        self.date = defaultdict(list)
        for m in incontri:
            pool = POOL_DI_STILE.get(m["stile"])
            if not pool or m["tipo"] in ESCLUSI_ELO or not all(m["id"]) or m["id"][0] == m["id"][1] or not m["data"]:
                continue
            for pid in m["id"]:
                self.date[(pool, pid)].append(m["data"])

    def valore(self, stile, pid, inizio, slug):
        """(ELO, livello) a inizio torneo; (None, None) se non c'è l'ELO del lottatore."""
        if not self.ok or not pid:
            return None, None
        chiave = (POOL_DI_STILE.get(stile), pid)
        if chiave not in self.storico:
            return None, None
        prima = [e for e in self.storico[chiave] if e[0] < inizio and e[2] != slug]
        if not prima:
            return None, "n"
        n_prima = sum(1 for d in self.date[chiave] if d < inizio)
        return prima[-1][1], ("p" if n_prima < self.soglia else "")


# ================================================================ UNA GARA (torneo + stile + categoria)
def casella_inc(m, idx, sopra=None):
    """Incontro compatto [a, b, vincitore, punti_a, punti_b, tipo, stato] con i lottatori come indici
    nell'elenco "s" della gara. sopra = indice del lottatore da mettere nella riga in alto (a);
    se None, in alto va il Player 1."""
    a, b = idx(m, 0), idx(m, 1)
    pa, pb, w = m["punti"][0], m["punti"][1], m["w"]
    if sopra is not None and sopra == b:            # scambio i due lati
        a, b, pa, pb, w = b, a, pb, pa, 3 - w
    return [a, b, w, "" if pa is None else pa, "" if pb is None else pb, m["tipo"], "F"]


def costruisci_gara(bouts, elo, inizio_torneo, slug, avvisi, etichetta):
    """Costruisce i dati di una categoria di un torneo. bouts = incontri già preparati."""
    stile = bouts[0]["stile"]
    # ---- elenco dei lottatori della gara: un lottatore = ID UWW (o, se manca, il nome)
    s, pos_di = [], {}

    def chiave(m, lato):
        return m["id"][lato] or "nome:" + m["p"][lato]

    for m in sorted(bouts, key=lambda x: x["data"]):
        for lato in (0, 1):
            k = chiave(m, lato)
            if k not in pos_di:
                pos_di[k] = len(s)
                s.append({"nome": m["p"][lato], "noc": m["noc"][lato], "id": m["id"][lato]})
            else:                                   # nome e NOC più recenti
                s[pos_di[k]]["nome"], s[pos_di[k]]["noc"] = m["p"][lato], m["noc"][lato] or s[pos_di[k]]["noc"]

    def idx(m, lato):
        return pos_di[chiave(m, lato)]

    def vincitore(m):
        return idx(m, m["w"] - 1)

    def perdente(m):
        return idx(m, 2 - m["w"])

    gara = {"c": [], "turni": [], "rip": [], "bronzi": [], "gironi": [], "extra": []}
    usati = set()

    # ---------------------------------------------------------------- 1. tabellone ad albero
    nel_tab = [m for m in bouts if m["turno"] in TURNI_TABELLONE]
    presenti = {m["turno"] for m in nel_tab}
    if nel_tab:
        senza_q = [t for t in TURNI_TABELLONE[1:] if t in presenti]
        if senza_q:
            inizio = TURNI_TABELLONE.index(senza_q[0])
        else:
            # solo la qualificazione (torneo appena iniziato): il turno dopo si stima dal numero di incontri
            q = sum(1 for m in nel_tab if m["turno"] == "Qualif.")
            n = 8
            while n < q:
                n *= 2
            inizio = TURNI_TABELLONE.index(next(t for t, k in INCONTRI_TURNO.items() if k == n))
            avvisi.append(f"{etichetta}: c'è solo la qualificazione, turno successivo stimato ({TURNI_TABELLONE[inizio]})")
        colonne = (["Qualif."] if "Qualif." in presenti else []) + TURNI_TABELLONE[inizio:]
        col_di = {t: i for i, t in enumerate(colonne)}
        ncol = len(colonne)
        gara["turni"] = [CODICE_TURNO[t] for t in colonne]
        # incontro vinto da ogni lottatore in ogni colonna
        vinto = {}
        for m in nel_tab:
            k = (vincitore(m), col_di[m["turno"]])
            if k in vinto:
                avvisi.append(f"{etichetta}: {s[k[0]]['nome']} vince due incontri nello stesso turno ({m['turno']})")
                continue
            vinto[k] = m
        radici = [m for m in nel_tab if (vincitore(m), col_di[m["turno"]] + 1) not in vinto]

        def piazza(ordine):
            """Mette nel tabellone tutti gli incontri, partendo dalle radici nell'ordine dato.
            Restituisce (caselle, incontri usati, incontri rimasti fuori)."""
            caselle, usati_qui, fuori = {}, set(), []

            def metti(col, pos, c):
                if (col, pos) in caselle:
                    return False
                caselle[(col, pos)] = [col, pos] + c
                return True

            def posa(m, col, pos):
                """Mette l'incontro m nella casella (col, pos) e risale ai due incontri vinti prima."""
                usati_qui.add(id(m))
                if not metti(col, pos, casella_inc(m, idx)):
                    fuori.append(m)
                    return
                if col == 0:
                    return
                for lato in (0, 1):
                    chi = idx(m, lato)
                    prima = vinto.get((chi, col - 1))
                    if prima and id(prima) not in usati_qui:
                        posa(prima, col - 1, 2 * pos + lato)
                    else:
                        # nessun incontro nel turno prima: passaggio diretto («bye»), di solito chi non
                        # ha lottato la qualificazione
                        metti(col - 1, 2 * pos + lato, [chi, -1, 1, "", "", "", "F"])

            libero = 0                               # primo spazio libero, misurato in caselle della colonna 0
            for m in ordine:
                if id(m) in usati_qui:
                    continue
                col = col_di[m["turno"]]
                if m["turno"] == "Final 1-2":
                    posa(m, ncol - 1, 0)
                    libero = 2 ** (ncol - 1)
                    continue
                largo = 2 ** col
                libero = -(-libero // largo) * largo # allineo al blocco del ramo
                while (col, libero // largo) in caselle and libero < 2 ** (ncol - 1):
                    libero += largo
                if libero >= 2 ** (ncol - 1):
                    usati_qui.add(id(m))
                    fuori.append(m)
                    continue
                posa(m, col, libero // largo)
                libero += largo
            return caselle, usati_qui, fuori

        # La finale (se c'è) dà l'ordine esatto. Se la categoria è in corso, ogni ramo già disputato va
        # nel primo spazio libero, nell'ordine dell'ID Univoco [DA VERIFICARE se è l'ordine del tabellone
        # UWW]; se così non ci stanno tutti, si mettono prima i rami più grandi (così entrano sempre).
        per_uid = sorted(radici, key=lambda m: (m["turno"] != "Final 1-2", m["uid"]))
        caselle, usati_qui, fuori = piazza(per_uid)
        if fuori:
            caselle, usati_qui, fuori = piazza(sorted(per_uid, key=lambda m: (-col_di[m["turno"]], m["uid"])))
        usati.update(usati_qui)
        for m in fuori:
            gara["extra"].append(casella_inc(m, idx) + [m["turno"]])
            avvisi.append(f"{etichetta}: incontro fuori dal tabellone ({m['turno']}, {m['p'][0]} vs {m['p'][1]})")
        # turni da disputare: il vincitore di ogni casella sale nella casella del turno dopo
        for col in range(ncol - 1):
            for (c, p), cas in list(caselle.items()):
                if c != col:
                    continue
                if cas[8] != "F":                    # incontro ancora da disputare: nessuno sale
                    continue
                chi = cas[2] if cas[4] == 1 else cas[3]
                if chi < 0:
                    continue
                dove = (col + 1, p // 2)
                if dove not in caselle:
                    caselle[dove] = [col + 1, p // 2, -1, -1, 0, "", "", "", "N"]
                nuova = caselle[dove]
                if nuova[8] == "N":
                    nuova[2 + p % 2] = chi
        gara["c"] = sorted(caselle.values())

    # ---------------------------------------------------------------- 2. ripescaggio e bronzi
    rip = [m for m in bouts if m["turno"] == RIPESCAGGIO]
    bronzi = [m for m in bouts if m["turno"] == BRONZO_TABELLONE]
    fin = next((m for m in bouts if m["turno"] == "Final 1-2"), None)
    semi = [m for m in bouts if m["turno"] == "1/2 Final"]
    if fin and (rip or bronzi):
        for lato in (0, 1):
            f = idx(fin, lato)                       # finalista
            # chi ha perso contro il finalista prima della semifinale, dal turno più vecchio
            persi = [perdente(m) for t in TURNI_TABELLONE[:-2] for m in nel_tab
                     if m["turno"] == t and vincitore(m) == f]
            gruppo = set(persi)
            catena = [m for m in rip if id(m) not in usati and {idx(m, 0), idx(m, 1)} <= gruppo]
            catena.sort(key=lambda m: max(persi.index(idx(m, 0)), persi.index(idx(m, 1))))
            caselle, sopra = [], None
            for m in catena:
                usati.add(id(m))
                caselle.append(casella_inc(m, idx, sopra))
                sopra = vincitore(m)
            # finale per il bronzo: quella con il vincitore del ripescaggio (o con l'unico ripescato)
            arrivo = sopra if sopra is not None else (persi[0] if len(persi) == 1 else None)
            br = next((m for m in bronzi if id(m) not in usati and arrivo in (idx(m, 0), idx(m, 1))), None)
            if br is None and persi:
                br = next((m for m in bronzi if id(m) not in usati and gruppo & {idx(m, 0), idx(m, 1)}), None)
            cas_br = None
            if br:
                usati.add(id(br))
                cas_br = casella_inc(br, idx, arrivo if arrivo in (idx(br, 0), idx(br, 1)) else None)
            if caselle or cas_br:
                gara["rip"].append({"f": f, "c": caselle, "bronzo": cas_br})
    # ripescaggi e bronzi non attribuiti (categoria in corso o dati anomali): elenco semplice
    altri_rip = [m for m in rip if id(m) not in usati]
    if altri_rip:
        gara["rip"].append({"f": -1, "c": [casella_inc(m, idx) for m in altri_rip], "bronzo": None})
        usati.update(id(m) for m in altri_rip)
    for m in bouts:
        if m["turno"] in (BRONZO_TABELLONE, BRONZO_GIRONI) and id(m) not in usati:
            gara["bronzi"].append(casella_inc(m, idx))
            usati.add(id(m))

    # ---------------------------------------------------------------- 3. gironi
    per_girone = defaultdict(list)
    for m in bouts:
        g = RE_GIRONE.match(m["turno"])
        if g:
            per_girone[g.group(1) or ""].append(m)
            usati.add(id(m))
    for nome in sorted(per_girone):
        lista = sorted(per_girone[nome], key=lambda m: (int(RE_GIRONE.match(m["turno"]).group(2)), m["uid"]))
        gara["gironi"].append(girone(nome, lista, idx, vincitore))

    # incontri con turni non previsti: in "extra", così l'Elenco li mostra comunque
    for m in bouts:
        if id(m) not in usati:
            gara["extra"].append(casella_inc(m, idx) + [m["turno"]])
            avvisi.append(f"{etichetta}: turno non previsto «{m['turno']}» ({m['p'][0]} vs {m['p'][1]})")

    # ---------------------------------------------------------------- 4. podio e stato
    gara["podio"] = podio(gara, fin, idx, vincitore, perdente, bouts)
    completa_gironi = all(g["completo"] for g in gara["gironi"]) if gara["gironi"] else False
    gara["stato"] = "concluso" if fin or (gara["gironi"] and not nel_tab and completa_gironi) else "in corso"
    gara["giocati"] = len(bouts)

    # ---------------------------------------------------------------- 5. lottatori con ELO a inizio torneo
    righe_s = []
    for x in s:
        v, liv = elo.valore(stile, x["id"], inizio_torneo, slug)
        righe_s.append([x["nome"], x["noc"], v, liv])
    gara["s"] = righe_s
    return gara


def girone(nome, lista, idx, vincitore):
    """Classifica di un girone: vittorie, poi scontro diretto (se in parità sono in due), poi differenza
    punti. [DA VERIFICARE] è una semplificazione dei criteri UWW (che usano i punti di classifica)."""
    st = {}
    for m in lista:
        for lato in (0, 1):
            k = idx(m, lato)
            r = st.setdefault(k, {"inc": 0, "v": 0, "pf": 0, "ps": 0})
            r["inc"] += 1
            r["v"] += vincitore(m) == k
            if m["punti"][0] is not None and m["tipo"] not in ("VFO", "VIN", "DSQ"):
                r["pf"] += m["punti"][lato]
                r["ps"] += m["punti"][1 - lato]
    ordine = sorted(st, key=lambda k: (-st[k]["v"], -(st[k]["pf"] - st[k]["ps"]), k))
    for i in range(len(ordine) - 1):                 # due in parità: decide lo scontro diretto
        a, b = ordine[i], ordine[i + 1]
        pari = [k for k in ordine if st[k]["v"] == st[a]["v"]]
        if len(pari) == 2 and st[b]["v"] == st[a]["v"]:
            diretto = next((m for m in lista if {idx(m, 0), idx(m, 1)} == {a, b}), None)
            if diretto and vincitore(diretto) == b:
                ordine[i], ordine[i + 1] = b, a
    n = len(st)
    return {"nome": nome,
            "classifica": [[i + 1, k, st[k]["inc"], st[k]["v"], st[k]["inc"] - st[k]["v"], st[k]["pf"], st[k]["ps"]]
                           for i, k in enumerate(ordine)],
            "c": [[int(RE_GIRONE.match(m["turno"]).group(2))] + casella_inc(m, idx) for m in lista],
            "completo": len(lista) >= n * (n - 1) // 2}


def podio(gara, fin, idx, vincitore, perdente, bouts):
    """Oro, argento e bronzi (indici dei lottatori). Bronzi = vincitori delle finali per il bronzo;
    nel girone unico completo: i primi tre della classifica."""
    if fin:
        br = [vincitore(m) for m in bouts if m["turno"] in (BRONZO_TABELLONE, BRONZO_GIRONI)]
        return {"oro": vincitore(fin), "argento": perdente(fin), "bronzi": br}
    if len(gara["gironi"]) == 1 and gara["gironi"][0]["completo"] and not gara["c"]:
        cl = gara["gironi"][0]["classifica"]
        return {"oro": cl[0][1], "argento": cl[1][1] if len(cl) > 1 else None,
                "bronzi": [cl[2][1]] if len(cl) > 2 else []}
    return None


# ================================================================ MESSA INSIEME
def aggrega(righe, oggi):
    avvisi = []
    incontri = prepara(righe, avvisi)
    elo = EloInizio(incontri, avvisi)
    per_torneo = defaultdict(list)
    for m in incontri:
        per_torneo[m["slug"]].append(m)
    tornei, gare = [], {}
    ordine_stile = {s: i for i, s in enumerate(STILI)}
    for slug, lista in per_torneo.items():
        date = sorted(m["data"] for m in lista if m["data"])
        inizio, fine = (date[0], date[-1]) if date else ("", "")
        nomi = Counter(m["torneo"] for m in lista)
        tipi = Counter(m["tipo_torneo"] for m in lista if m["tipo_torneo"])
        fonti = Counter(m["fonte"] for m in lista if m["fonte"])
        gruppi = defaultdict(list)
        for m in lista:
            gruppi[(m["stile"], m["cat"])].append(m)
        chiavi = []
        for (stile, cat) in sorted(gruppi, key=lambda k: (ordine_stile.get(k[0], 9), kg(k[1]))):
            k = f"{slug}|{stile}|{cat}"
            g = costruisci_gara(gruppi[(stile, cat)], elo, inizio or "9999", slug, avvisi,
                                f"{nomi.most_common(1)[0][0]} {stile} {cat}")
            g.update({"torneo": slug, "stile": stile, "cat": cat,
                      "olimpica": kg(cat) in OLIMPICHE.get(stile, [])})
            gare[k] = g
            chiavi.append(k)
        concluse = sum(1 for k in chiavi if gare[k]["stato"] == "concluso")
        chiuso = bool(fine) and (oggi - datetime.date.fromisoformat(fine)).days > GIORNI_CHIUSURA
        tornei.append({"id": slug, "nome": nomi.most_common(1)[0][0], "tipo": tipi.most_common(1)[0][0] if tipi else "",
                       "inizio": inizio, "fine": fine, "url": (fonti.most_common(1)[0][0] if fonti else ""),
                       "gare": chiavi, "incontri": len(lista), "concluse": concluse,
                       "stato": "concluso" if concluse == len(chiavi) or chiuso else "in corso"})
    tornei.sort(key=lambda t: (t["inizio"], t["nome"]))
    for a in avvisi:
        print("AVVISO", a)
    return {"aggiornato": oggi.isoformat(), "versione": VERSIONE,
            "elo": {"aggiornato": getattr(elo, "aggiornato", None), "soglia_provvisorio": elo.soglia} if elo.ok else None,
            "campi_lottatore": ["nome", "NOC", "ELO a inizio torneo", "livello ELO (n = primo torneo, p = provvisorio)"],
            "campi_casella": ["colonna", "posizione", "a", "b", "vincitore (1 = a, 2 = b, 0 = da disputare)",
                              "punti a", "punti b", "tipo di vittoria", "stato (F = disputato, N = da disputare)"],
            "campi_incontro": ["a", "b", "vincitore", "punti a", "punti b", "tipo di vittoria", "stato"],
            "n_incontri": len(incontri), "tornei": tornei, "gare": gare, "avvisi": avvisi}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--da-raw", help="file JSON con le righe già salvate (prova senza Notion)")
    ap.add_argument("--salva-raw", help="salva in questo file le righe lette da Notion")
    ap.add_argument("--oggi", help="data del calcolo AAAA-MM-GG (per le prove)")
    args = ap.parse_args()
    if args.da_raw:
        righe = json.load(open(args.da_raw, encoding="utf-8"))
        print(f"Righe lette da {args.da_raw}: {len(righe)}")
    else:
        righe = leggi_notion()
        if args.salva_raw:
            Path(args.salva_raw).write_text(json.dumps(righe, ensure_ascii=False), encoding="utf-8")
    if not righe:
        sys.exit("Nessun incontro nel database: niente da calcolare.")
    oggi = (datetime.date.fromisoformat(args.oggi) if args.oggi
            else datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=1))).date())
    dati = aggrega(righe, oggi)
    testo = json.dumps(dati, ensure_ascii=False, separators=(",", ":"))
    (CARTELLA / FILE_JSON).write_text(testo, encoding="utf-8")
    gare = dati["gare"].values()
    print(f"{FILE_JSON}: {len(dati['tornei'])} tornei, {len(dati['gare'])} categorie "
          f"({sum(1 for g in gare if g['c'])} con tabellone, {sum(1 for g in gare if g['gironi'])} con gironi, "
          f"{sum(1 for g in gare if g['stato'] != 'concluso')} in corso), {dati['n_incontri']} incontri, "
          f"{len(testo) // 1024} KB")


if __name__ == "__main__":
    main()
