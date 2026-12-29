#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ponte risultati · dagli agenti a Risultati A e B – repo map-q-la28        versione 0.1 (29/12/2026)

PROTOTIPO IN SOLA PROVA: QUESTO SCRIPT NON PUÒ SCRIVERE IN NOTION.
  Non c'è un interruttore da spegnere: la funzione che scrive non esiste, e «solo_lettura» blocca
  qualsiasi chiamata a Notion che non sia una lettura.

CHE COSA FA
  1. Legge i risultati dai database degli agenti (Pentathlon, Trampoline, Badminton).
  2. Ricava il piazzamento e tiene i primi 8 di ogni gara.
  3. Trova la pagina dell'atleta in Athletes: prima con il codice federale, poi con nome + NOC.
  4. Prepara la riga come la scriveresti tu: Result, Evento, Anno, Mese, Disciplina, 🏟️ Rating.
  5. La confronta con le righe che hai già inserito a mano e scrive un rapporto.

IL RATING (solo badminton, per ora)
  Formula di Gualtiero: gli 8 partecipanti messi meglio in classifica, un punteggio per ognuno, somma.
  Come classifica si usa l'ELO PRIMA del torneo (decisione del 29/12/2026), letto da badminton-elo.json.

FILE NELLA STESSA CARTELLA
  athletes2.py        lettura di Notion e confronto dei nomi (funzioni già collaudate, non si modifica)
  ponte_eventi.csv    tabella «torneo dell'agente -> tuo Evento -> database A o B»
  badminton-elo.json  storico degli ELO, scritto da «ELO Badminton»

USO    NOTION_TOKEN=... SPORT=tutti ANNO=2026 python ponte_risultati.py
"""
import csv
import json
import os
import re
import sys
from difflib import SequenceMatcher
from collections import Counter, defaultdict
from pathlib import Path

import athletes2 as A          # si riusano solo le funzioni di lettura e di confronto dei nomi

CARTELLA = Path(__file__).resolve().parent
DS_RISULTATI = {"A": "2caf48c9-aad9-80f2-ac49-000b94979383",     # Risultati A (MASTER RESULTS)
                "B": "2cbf48c9-aad9-8095-bd49-000bf60d6cdf"}     # Risultati B (MASTER MINOR)
PRIMI = 8                      # quanti classificati tenere per ogni gara
RATING = "🏟️ Rating"


# ====================================================================== SICUREZZA: SOLO LETTURE
def solo_lettura(metodo, percorso, corpo=None):
    """Prende il posto del controllo di athletes2.py: passano solo le letture, tutto il resto si ferma."""
    if metodo == "GET" or (metodo == "POST" and re.fullmatch(r"data_sources/[0-9a-f-]+/query(\?.*)?", percorso)):
        return
    raise PermissionError(f"SCRITTURA BLOCCATA: {metodo} {percorso}. Il prototipo del ponte può solo leggere.")


A.controlla_scrittura = solo_lettura


# ====================================================================== PIAZZAMENTI
def da_classifica(righe, fase=None):
    """Sport a classifica: la colonna Posizione è già il piazzamento (nel pentathlon solo nella Finale)."""
    return [(r, 1, str(int(r["Posizione"]))) for r in righe
            if r["Posizione"] and r["Posizione"] <= PRIMI and (not fase or r["Fase"] == fase)]


def da_tabellone(righe):
    """Badminton: chi vince la finale è 1, chi la perde 2, poi SF e QF. Il vincitore sta in Player 1.

    World Tour Finals: chi esce nei gironi vale QF, come lo scrive Gualtiero (sono 8 per specialità)."""
    perdenti = {"Final": "2", "Semi Final": "SF", "Quarter Final": "QF"}
    fuori = []
    for r in righe:
        if r["Turno"] == "Final":
            fuori.append((r, 1, "1"))
        if r["Turno"] in perdenti:
            fuori.append((r, 2, perdenti[r["Turno"]]))
    avanti = {A.chiave_id(r[f"ID BWF {n}"]) for r in righe if r["Turno"] in perdenti for n in (1, 2)}
    for r in righe:
        if r["Turno"] == "Group Stage":
            for n in (1, 2):
                ident = A.chiave_id(r[f"ID BWF {n}"])
                if ident not in avanti:                      # una volta sola per giocatore o coppia
                    avanti.add(ident)
                    fuori.append((r, n, "QF"))
    return fuori


# ====================================================================== GLI SPORT (la parte che cambia)
# «agente» = nome nella lista AGENTI di athletes2.py; «disc» = Disciplina come è scritta in Risultati A e B
SPORT = {
    "Pentathlon": dict(agente="Pentathlon", sport="Modern Pentathlon", codice="ID UIPM", rating=None,
                       colonne=["Fase", "Posizione"], posti=lambda rr: da_classifica(rr, "Finale"),
                       disc=lambda r: f"{A.G[r['Gender']]} Modern Pentathlon"),
    "Trampoline": dict(agente="Trampoline", sport="Trampoline", codice="ID FIG", rating=None,
                       colonne=["Posizione"], posti=da_classifica,
                       disc=lambda r: f"{A.G[r['Gender']]} Trampoline"),
    "Badminton": dict(agente="Badminton", sport="Badminton", codice="ID BWF", rating="badminton-elo.json",
                      colonne=["Disciplina", "Turno"], posti=da_tabellone,
                      disc=lambda r: "🏸" + A.DOPPI[r["Disciplina"]]),
}


# ====================================================================== RATING (formula di Gualtiero)
FASCE = [(1, 100), (3, 85), (5, 65), (10, 45), (15, 35), (20, 30), (25, 25), (50, 15), (75, 10), (100, 5)]


def punti_ranking(posto):
    """Punti di un posto in classifica: 1° 100, 2-3 85, 4-5 65 … 76-100 5, oltre 1."""
    return next((p for limite, p in FASCE if posto <= limite), 1)


def rating(posti):
    """Somma dei punti degli 8 partecipanti messi meglio."""
    return sum(punti_ranking(p) for p in sorted(posti)[:8])


class ClassificaElo:
    """Classifica ELO alla vigilia di un torneo, ricostruita dallo storico salvato dallo script ELO."""

    def __init__(self, percorso):
        dati = json.loads(Path(percorso).read_text(encoding="utf-8"))
        self.inizio = {t["nome"]: t["data"] for t in dati["tornei"].values()}      # torneo -> primo giorno
        self.atleti = dati["atleti"]

    def rating_torneo(self, torneo, spec, partecipanti):
        """(Rating, quanti dei partecipanti avevano già un ELO)."""
        giorno = self.inizio.get(torneo)
        if not giorno:
            return None, 0
        valori = []
        for a in self.atleti:
            if a["spec"] == spec:
                prima = [v for data, v, *_ in a["storico"] if data < giorno]      # solo le gare precedenti
                if prima:
                    valori.append((prima[-1], A.chiave_id(a["id_bwf"])))
        valori.sort(reverse=True)
        posti = [i for i, (_, ident) in enumerate(valori, 1) if ident in partecipanti]
        return (rating(posti) if len(posti) >= 8 else None), len(posti)           # meno di 8: decide Gualtiero


# ====================================================================== ATLETI
def lettere(chiave):
    """Le persone di una coppia, senza spazi: «KANG Min Hyuk» e «KANG Min-hyuk» danno lo stesso valore."""
    return {"".join(sorted(p.replace(" ", ""))) for p in chiave.split("/")}


def trova_atleta(persona, pagine, sport):
    """(esito, pagina, motivo). Codice federale, poi nome + NOC; nel dubbio NON si sceglie."""
    nome, noc, ident, gara = persona
    if ident:
        stessi = [p for p in pagine if A.chiave_id(p[sport["codice"]]) == ident]
        if len(stessi) == 1:
            return "trovato", stessi[0], "codice federale"
        if stessi:
            return "incerto", None, f"stesso codice in {len(stessi)} pagine"
    chiave = A.chiave_nome(nome)
    genere = "Women" if gara.startswith("Women") or "Women" in gara else "Men" if "Men" in gara else ""
    uguali = [p for p in pagine if A.chiave_nome(p["Cognome e Nome"]) == chiave
              and (not p["Disciplina"] or not genere or any(re.search(rf"\b{genere}\b", d) for d in p["Disciplina"]))]
    buoni = [p for p in uguali if A.noc_compatibili(A.codice_noc(p["NOC"]), noc)]
    if len(buoni) == 1:
        return "trovato", buoni[0], "nome + NOC"
    if buoni:
        return "incerto", None, f"{len(buoni)} pagine con lo stesso nome"
    # seconda possibilità: un nome contenuto nell'altro. Si segnala soltanto, non si abbina
    parole = set(chiave.replace("/", " ").split())
    coppia = "/" in chiave                                     # coppie: basta un giocatore uguale; singoli: 2 parole
    simili = [p for p in pagine if A.codice_noc(p["NOC"]) == noc and ("/" in p["Cognome e Nome"]) == coppia
              and (not coppia or gara in (p["Disciplina"] or []))
              and (len(parole & set(A.chiave_nome(p["Cognome e Nome"]).replace("/", " ").split())) >= 2
                   or coppia and lettere(chiave) & lettere(A.chiave_nome(p["Cognome e Nome"])))]
    if not simili and not coppia:                              # una lettera di differenza: BLADTSEVA / BLADTCEVA
        simili = [p for p in pagine if A.codice_noc(p["NOC"]) == noc and "/" not in p["Cognome e Nome"]
                  and SequenceMatcher(None, chiave, A.chiave_nome(p["Cognome e Nome"])).ratio() >= 0.88]
    if uguali or simili:
        return "incerto", None, "somiglia a " + ", ".join(p["Cognome e Nome"] for p in (uguali + simili)[:3])
    return "da creare", None, "nessuna pagina in Athletes"


# ====================================================================== CONFRONTO
def numero(risultato):
    """SF e 3 sono lo stesso piazzamento, QF e 5 pure: come nelle formule di Notion."""
    t = (risultato or "").strip()
    t = {"SF": "3", "QF": "5", "R16": "9", "R32": "17", "R64": "33", "R128": "65"}.get(t, t)
    return int(t) if t.isdigit() else None


def leggi_eventi():
    """ponte_eventi.csv: sport;torneo;evento;db (le righe con # sono commenti)."""
    testo = (CARTELLA / "ponte_eventi.csv").read_text(encoding="utf-8-sig").splitlines()
    righe = csv.DictReader([r for r in testo if r.strip() and not r.startswith("#")], delimiter=";")
    return {(r["sport"], r["torneo"]): (r["evento"], r["db"]) for r in righe}


def lavora(nome, sport, eventi, anno, athletes, manuali):
    """Tutto il lavoro di uno sport. Restituisce le righe preparate e quelle presenti solo a mano."""
    agente = next(a for a in A.AGENTI if a["nome"] == sport["agente"])
    colonne = {c for voce in agente["chi"] for c in voce if c} | set(sport["colonne"]) | {"Gender", "Torneo", "Data"}
    righe = [r for r in A.leggi(agente["ds"], sorted(colonne), f"Agente {nome}") if (r["Data"] or "")[:4] == str(anno)]
    pagine = [p for p in athletes if p["Sport"] == sport["sport"]]
    A.log(f"\n{'=' * 78}\n{nome.upper()} · {len(righe)} righe dell'agente nel {anno} · {len(pagine)} pagine in Athletes")
    classifica = ClassificaElo(CARTELLA / sport["rating"]) if sport["rating"] else None

    gare = defaultdict(list)
    for r in righe:
        gare[r["Torneo"]].append(r)
    pronte, solo_mano, senza_evento = [], [], []
    for torneo, rr in sorted(gare.items(), key=lambda x: max(r["Data"] for r in x[1])):
        if (nome, torneo) not in eventi:
            senza_evento.append(torneo)
            continue
        evento, db = eventi[nome, torneo]
        ultimo = max(r["Data"] for r in rr)
        valori_rating = {}
        if classifica:                                        # un Rating per ogni specialità
            partecipanti = defaultdict(set)
            for r in rr:
                for lato in (1, 2):
                    partecipanti[r["Disciplina"]].add(A.chiave_id(r[f"ID BWF {lato}"]))
            valori_rating = {s: classifica.rating_torneo(torneo, s, p)[0] for s, p in partecipanti.items()}
        a_mano = [m for m in manuali if m["_db"] == db and m["Evento"] == evento and m["Anno"] == anno
                  and m["Disciplina"] in {sport["disc"](r) for r in rr}]
        viste = set()
        conta = Counter()
        for r, lato, risultato in sport["posti"](rr):
            c_nome, c_noc, c_id, _ = agente["chi"][lato - 1]
            disc = sport["disc"](r)
            persona = (r[c_nome], A.pulisci_noc(r[c_noc]), A.chiave_id(r[c_id]), disc)
            esito, pagina, motivo = trova_atleta(persona, pagine, sport)
            nuova = {"sport": nome, "db": db, "Evento": evento, "Anno": anno, "Mese": int(ultimo[5:7]),
                     "Disciplina": disc, "Result": risultato, RATING: valori_rating.get(r.get("Disciplina")),
                     "atleta": pagina["Cognome e Nome"] if pagina else r[c_nome], "NOC": persona[1],
                     "pagina": pagina["_page"] if pagina else "", "motivo": motivo, "torneo": torneo,
                     "Result a mano": "", "Rating a mano": ""}
            if esito != "trovato":
                nuova["stato"] = esito.upper()
            else:
                gemelle = [m for m in a_mano if m["Disciplina"] == disc and pagina["_page"] in m["_atleti"]]
                viste |= {m["_page"] for m in gemelle}
                if not gemelle:
                    nuova["stato"] = "NUOVA"
                else:
                    m = gemelle[0]
                    nuova["Result a mano"], nuova["Rating a mano"] = m["Result"], m[RATING]
                    nuova["stato"] = "UGUALE" if numero(m["Result"]) == numero(risultato) else "RESULT DIVERSO"
                    if len(gemelle) > 1:
                        nuova["motivo"] += f" · ATTENZIONE: {len(gemelle)} righe a mano per la stessa gara"
            conta[nuova["stato"]] += 1
            pronte.append(nuova)
        per_pagina = {p["_page"]: p["Cognome e Nome"] for p in pagine}
        extra = [m for m in a_mano if m["_page"] not in viste]
        for m in extra:
            n = numero(m["Result"])
            solo_mano.append({"sport": nome, "db": db, "Evento": evento, "Disciplina": m["Disciplina"], "Result": m["Result"],
                              "atleta": ", ".join(per_pagina.get(a, a) for a in m["_atleti"]) or "(nessun atleta collegato)",
                              "oltre i primi 8": "sì" if n and n > PRIMI else ""})
        A.log(f"  {evento:<22} {db}  " + " · ".join(f"{k.lower()} {v}" for k, v in conta.most_common())
              + (f" · solo a mano {len(extra)}" if extra else ""))
    if senza_evento:
        A.log(f"\n  Tornei dell'agente che NON sono in ponte_eventi.csv ({len(senza_evento)}): non preparo nulla")
        for t in senza_evento:
            A.log(f"    - {t}")
    return pronte, solo_mano


def riepilogo(nome, pronte, solo_mano):
    mie, extra = [r for r in pronte if r["sport"] == nome], [r for r in solo_mano if r["sport"] == nome]
    conta = Counter(r["stato"] for r in mie)
    trovate = conta["UGUALE"] + conta["RESULT DIVERSO"]
    A.log(f"\n{nome}: {len(mie)} righe preparate")
    A.log(f"  già inserite da te: {trovate}, di cui uguali {conta['UGUALE']}" +
          (f" ({100 * conta['UGUALE'] / trovate:.1f}%)" if trovate else ""))
    A.log(f"  nuove (nel lancio vero le scriverebbe): {conta['NUOVA']}")
    A.log(f"  atleta senza pagina in Athletes: {conta['DA CREARE']} · incerti: {conta['INCERTO']}")
    A.log(f"  presenti solo a mano: {len(extra)}, di cui {sum(1 for r in extra if r['oltre i primi 8'])} oltre i primi 8")
    gare = {(r["Evento"], r["Disciplina"]): (r[RATING], r["Rating a mano"]) for r in mie if r["Rating a mano"]}
    scarti = [abs(a - b) for a, b in gare.values() if a and b]
    if scarti:
        A.log(f"  Rating: {len(scarti)} gare confrontate · scarto medio {sum(scarti) / len(scarti):.0f} · "
              f"entro 50 punti {sum(1 for s in scarti if s <= 50)} · massimo {max(scarti)}")
        A.log(f"  Rating non calcolabile (meno di 8 partecipanti con ELO): {sum(1 for a, _ in gare.values() if not a)}")
    for r in mie:
        if r["stato"] == "RESULT DIVERSO":
            A.log(f"  DIVERSO  {r['Evento']} · {r['Disciplina']} · {r['atleta']}: agente {r['Result']}, a mano {r['Result a mano']}")
    persi = defaultdict(list)                                 # un atleta senza pagina compare una volta sola
    for r in mie:
        if r["stato"] in ("DA CREARE", "INCERTO"):
            persi[r["stato"], r["atleta"], r["NOC"], r["motivo"]].append(f"{r['Evento']} {r['Result']}")
    for (stato, atleta, noc, motivo), dove in sorted(persi.items()):
        A.log(f"  {stato:<9} {atleta} ({noc}): {motivo} · {', '.join(dove)}")
    for (evento, disc), (a, b) in gare.items():
        if a and b and abs(a - b) > 50:
            A.log(f"  RATING LONTANO  {evento} · {disc}: dall'ELO {a}, a mano {b}")
    for r in extra:
        if not r["oltre i primi 8"]:
            A.log(f"  SOLO A MANO  {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}")


def salva_csv(nome, righe):
    """CSV con il punto e virgola: si apre con Excel in italiano."""
    if righe:
        with open(nome, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(righe[0]), delimiter=";")
            w.writeheader()
            w.writerows(righe)


def main():
    if not os.environ.get("NOTION_TOKEN", "").strip():
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    scelto, anno = (os.getenv("SPORT") or "tutti").strip(), int(os.getenv("ANNO") or 2026)
    if scelto != "tutti" and scelto not in SPORT:
        sys.exit(f"ERRORE: sport sconosciuto: {scelto}. Ammessi: tutti, {', '.join(SPORT)}")
    scelti = {n: s for n, s in SPORT.items() if scelto in ("tutti", n)}
    A.log(f"PONTE RISULTATI · versione 0.1 · {', '.join(scelti)} · anno {anno} · SOLO PROVA: questo script non può scrivere")

    athletes = A.leggi(A.DS_ATHLETES, ["Cognome e Nome", "Sport", "NOC", "Disciplina"] +
                       sorted({s["codice"] for s in scelti.values()}), "Athletes")
    manuali = []
    for db, ds in DS_RISULTATI.items():
        for r in A.leggi(ds, ["Result", "Evento", "Anno", "Disciplina", "Athlete", RATING], f"Risultati {db}"):
            manuali.append(dict(r, _db=db, _atleti=[x["id"] for x in r["Athlete"] or []]))
    A.log(f"Lette: {len(athletes)} pagine di Athletes, {len(manuali)} righe di Risultati A e B")

    eventi, pronte, solo_mano = leggi_eventi(), [], []
    for nome, sport in scelti.items():
        p, s = lavora(nome, sport, eventi, anno, athletes, manuali)
        pronte, solo_mano = pronte + p, solo_mano + s
    A.log(f"\n{'=' * 78}\nRIEPILOGO")
    for nome in scelti:
        riepilogo(nome, pronte, solo_mano)
    A.log("\nNotion non è stato modificato.")
    salva_csv("ponte_righe.csv", pronte)
    salva_csv("ponte_solo_a_mano.csv", solo_mano)
    Path("rapporto_ponte.txt").write_text("\n".join(A._log) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
