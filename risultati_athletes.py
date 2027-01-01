#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Risultati in Athletes · repo map-q-la28                                              versione 0.2 (01/01/2027)

CHE COSA FA
  Nella pagina di ogni atleta di «Athletes» mette la stessa tabella dei risultati che athletes2.py scrive in
  «Agents Athletes» (Data · Gara · Disciplina · Risultato), dentro un titolo richiudibile «🏅 Risultati dagli agenti».
  Se l'atleta ha risultati nuovi la tabella si aggiorna da sola. Un atleta appena creato a mano in Athletes riceve
  la tabella al primo lancio successivo, se gli agenti lo conoscono.

NOVITÀ DELLA 0.2 (pagine che restavano senza tabella)
  - i titoli scritti dopo il nome («OLY», «WC», «2x OLY 3x WC») non impediscono più di riconoscere l'atleta;
  - pagina senza NOC ma con nome identico: si accetta se in quello sport c'è un solo atleta con quel nome;
  - CONFERMATI: elenco di pagine scritte in modo diverso dalla fonte, controllate una per una;
  - SQUADRE: anche le pagine delle nazionali («ITA Men's Epee», «Team ITA», «ITA M4x»…) ricevono i loro risultati.

COME FUNZIONA
  1. Legge i database degli agenti e ricostruisce le gare con le STESSE funzioni di athletes2.py: le tabelle sono
     identiche a quelle di Agents Athletes, senza dover rileggere le sue 49.000 pagine.
  2. Legge Athletes e riconosce le pagine: codice federale, poi nome + NOC + genere, poi l'elenco CONFERMATI.
     Le nazionali si riconoscono da NOC + disciplina. Nei casi dubbi NON scrive.
  3. SOLO nel lancio vero (DRY_RUN=false) scrive la tabella nelle pagine nuove o cambiate.

SICUREZZA: CHE COSA PUÒ FARE IN ATHLETES
  Tutte le chiamate passano da controllo(). Sono ammesse solo:
    - le letture;
    - l'aggiunta, in fondo a una pagina di Athletes, del blocco «🏅 Risultati dagli agenti»;
    - la cancellazione di un vecchio blocco «🏅 Risultati dagli agenti», dopo aver verificato che contenga solo la tabella.
  Le proprietà (colonne), il testo scritto da Gualtiero, la creazione e la cancellazione di pagine sono BLOCCATI.
  Prima si aggiunge la tabella nuova, poi si toglie la vecchia: se il lancio si interrompe non si perde nulla.
  Una tabella non si accorcia mai da sola: a volte Notion non mostra tutte le righe (README, regola 12).

USO
  NOTION_TOKEN=... DRY_RUN=true SPORT=tutti MASSIMO=0 python risultati_athletes.py
  MASSIMO=5 scrive al massimo 5 pagine (per la prima prova vera). RICONTROLLA=true ignora la memoria, rilegge tutte le
  pagine e permette anche di accorciare una tabella. Servono athletes2.py e ponte_risultati.py nella stessa cartella.
"""
import csv
import datetime as dt
import json
import os
import re
import sys
import threading
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import athletes2 as A            # lettura di Notion, gare degli atleti, confronto dei nomi
import ponte_risultati as P      # nomi del beach volley e soprannomi già confermati da Gualtiero

CARTELLA = Path(__file__).resolve().parent
NOME_CACHE = "risultati_athletes_cache.json"     # memoria: {pagina: [impronta, numero di gare]}
TITOLO = A.TITOLO_RIS                            # «🏅 Risultati dagli agenti», come in Agents Athletes
MAX_RIGHE = 800                                  # Notion accetta al massimo 1.000 blocchi per chiamata
PAGINE_ATHLETES = set()                          # le pagine lette da Athletes: le sole in cui si può aggiungere
BLOCCHI_NOSTRI = set()                           # i vecchi blocchi verificati: i soli che si possono cancellare

SQUADRE = True                                   # False = le pagine delle nazionali restano senza tabella

# Titoli aggiunti a mano dopo il nome: «Kelsey MITCHELL OLY», «Max WHITLOCK 2x OLY 3x WC». Si ignorano nel confronto.
# Valgono solo in fondo al nome (o prima di «/» nelle coppie), così non si tocca un cognome.
TITOLI = re.compile(r"(?:\s+(?:\d+\s*x\s*)?(?:OLY|WC))+(?=\s*(?:/|$))")

# (Sport, nome in Athletes) -> come lo scrivono gli agenti. Controllati uno per uno il 01/01/2027: stesso sport, genere
# e disciplina. Più nomi = la fonte scrive la stessa persona in più modi, e la tabella li riunisce.
CONFERMATI = {
    ('Badminton', 'Sabar GUTAMA/Muhammad ISFAHANI'): ['Sabar Karyaman GUTAMA/Moh Reza Pahlevi ISFAHANI'],
    ('Boxing', 'Alfonso BLANCO PARRA'): ['ALFONSO BLANCO', 'Alfonso PARRA'],
    ('Boxing', 'Altantsegtseg LUTSAIKHAN'): ['Altantsetseg LUTSAIKHAN'],
    ('Boxing', 'Atheyna BYLON'): ['Atheyna Bibeichi BYLON'],
    ('Boxing', 'Bilbars ZHEXEN'): ['ZHEXEN BIIBARS'],
    ('Boxing', 'Diego PEREYRA MEJIAS'): ['DIEGO PEREYRA', 'Diego MEJIAS'],
    ('Boxing', 'Garyn MCALLISTER'): ['Garyn McALLISTER'],
    ('Boxing', 'Ingrit Lorena VALENCIA'): ['Ingrit Lorena VALENCIA VICTORIA'],
    ('Boxing', 'Kaci ROCK'): ['Kaci ROCK'],
    ('Boxing', 'Katherina Jessica BERA'): ['KATHERINE JESSICA BERA', 'Katherine Jessica Bera Cabral', 'KATHERINE JESSICA BERA KATHERINE'],
    ('Boxing', 'Luiz Gabriel DE OLIVEIRA'): ['Luiz Gabriel OLIVEIRA', 'Luiz Gabriel Do DE OLIVEIRA N. C.', 'LUIZ GABRIEL', 'OLIVEIRA LUIZ GABRIEL NASCIMENTO'],
    ('Boxing', 'Minerva MONTIEL MERELES'): ['MINERVA MONTIEL', 'Minerva MERELES'],
    ('Boxing', 'Nicole CLYDE'): ['Nicole CLYDE'],
    ('Boxing', 'Svetlana STANEVA'): ['STANEVA SVETLANA KAMENOVA'],
    ('Boxing', 'Tatiana Regina CHAGAS'): ['Tatiana CHAGAS'],
    ('Boxing', 'Victoria PENNEY'): ['Viktoria Madelyne PENNEY'],
    ('Boxing', 'William MCCARTAN'): ['William John McCARTAN'],
    ('Canoe Slalom', 'Alsu MINAZAVA'): ['Alsu MINAZOVA'],
    ('Canoe Slalom', 'Antoine GALUSKOVA'): ['Antonie GALUSKOVA'],
    ('Canoe Slalom', 'Carole Diana BOUZIDI'): ['Carole BOUZIDI'],
    ('Canoe Slalom', 'Martin SREBOTNIK'): ['Martin SRABOTNIK'],
    ('Canoe Sprint', 'Angels MORENO/Viktoriia YARCHEVSKA'): ['Angels MORENO/Viktoria YARCHEVSKA'],
    ('Canoe Sprint', 'Jakob SCHOPF/Max LEMKE'): ['Jacob SCHOPF/Max LEMKE'],
    ('Canoe Sprint', 'Karina MORALES/Beatriz BRIONES FRAGOZA'): ['Karina ALANIS MORALES/Beatriz BRIONES FRAGOZA'],
    ('Canoe Sprint', 'Levent KURUCZ/Mark OPAVSZKY'): ['Levente KURUCZ/Mark OPAVSZKY'],
    ('Canoe Sprint', 'Shakhriyot MAKHKAMOV/Oleksandr ZARUBIN'): ['Shakhriyor MAKHKAMOV/Oleksandr ZARUBIN'],
    ('Canoe Sprint', 'Sloan MACKENZIE/Elizabeth DESROSIERS-MCARTHUR'): ['Sloan MACKENZIE/Elizabeth MCARTHUR'],
    ('Canoe Sprint', 'Uladzislau KRAVETS/Dzimitry NATYNCHYK'): ['Uladzislau KRAVETS/Dzmitry NATYNCHYK'],
    ('Canoe Sprint', 'Yarisleidis CIRILO/Yinnoly LOPEZ LAMADRID'): ['Yarisleidis CIRILO DUBOY/Yinnoly Francheska LOPEZ LAMADRID'],
    ('Cycling', 'Aaron GATE'): ['Aaron Murray GATE'],
    ('Cycling', 'Alfredo Jose CAMPO'): ['Alfredo CAMPO'],
    ('Cycling', 'Amalie DIDERIKSEN/Hjollund KLINGE'): ['Amalie DIDERIKSEN/Ellen KLINGE'],
    ('Cycling', 'Caty MARCHANT'): ['Katy MARCHANT'],
    ('Cycling', 'Ivo ALVES OLIVEIRA/Rui Felipe OLIVEIRA'): ['Ivo Emanuel ALVES OLIVEIRA/Rui Filipe ALVES OLIVEIRA'],
    ('Cycling', 'Kim Lea MUELLER'): ['Kim Lea MÜLLER'],
    ('Cycling', 'Knut ROEHME'): ['Knut RØHME'],
    ('Cycling', 'Mieke KROEGER'): ['Mieke KRÖGER'],
    ('Cycling', 'Richard CARAPAZ'): ['Richard Antonio CARAPAZ MONTENEGRO'],
    ('Cycling', 'Sam WELSFORD'): ['Samuel WELSFORD'],
    ('Cycling', 'Sebastian MORA VEDRI/Albert TORRES'): ['Sebastian MORA VEDRI/Albert TORRES BARCELO'],
    ('Cycling', 'Sophie Madelaine LEECH'): ['Madelaine LEECH'],
    ('Cycling Track', 'Mark STEWART/Joshua Michael TABERLING'): ['Mark STEWART/Joshua Michael TARLING'],
    ('Diving', 'Alexander KOLOSKOV/Siarhei MALASHONAK'): ['Alexandr KOLOSKOV/Siarhei MALASHONAK'],
    ('Diving', 'Anna KWONG/Sophia VERZYL'): ['Anna KWONG/Sophie VERZYL'],
    ('Diving', 'Desharne BENT-ASHMEIL/Amy ROLLISON'): ['Desharne BENT-ASHMEIL/Amy ROLLINSON'],
    ('Diving', 'Juan M CELAYA/Osmar OLVERA IBARRA'): ['Juan Manuel CELAYA HERNANDEZ/Osmar OLVERA IBARRA', 'Juan CELAYA/Osmar OLVERA'],
    ('Diving', 'Kevin MUNOZ HEREDIA'): ['Kevin Alexander MUNOZ HEREDIA'],
    ('Diving', 'Lia CUEVA LOBATO/Mia CUEVA LOBATO'): ['Lia Yatzil CUEVA LOBATO/Mia Zazil CUEVA LOBATO', 'Lia Yatzil CUEVA LOBATO/Mia CUEVA LOBATO'],
    ('Diving', 'Sofia VYSTAVKINA'): ['Sofiia VYSTAVKINA'],
    ('Diving', 'Valeria ANTOLINO PACHECO'): ['Valeria ANTOLINO', 'Valeria Ang. ANTOLINO PACHECO', 'Valeria Angelina ANTOLINO PACHECO'],
    ('Diving', 'Valeria ANTOLINO PACHECO/Ana CARVAJAL'): ['Valeria ANTOLINO/Ana CARVAJAL', 'Valeria Ang. ANTOLINO PACHECO/Ana CARVAJAL SAN MIGUEL', 'Valeria Angelina ANTOLINO PACHECO/Ana CARVAJAL SAN MIGUEL'],
    ('Diving', 'Viktoria KAZANTSEVA/Anna KONANYKHINA'): ['Viktoriia KAZANTSEVA/Anna KONANYKHINA'],
    ('Equestrian', 'Jessica v BREDOW-WERNDL'): ['Jessica von Bredow-Werndl'],
    ('Rowing', 'CHEN Yuxia/ZHANG Ling'): ['Yunxia CHEN/Ling ZHANG'],
    ('Rowing', 'Dimitra KONTOU/Zoi FITSIOU'): ['Dimitra Eleni KONTOU/Zoi FITSIOU'],
    ('Rowing', 'Eleonor BRINKHOFF/Megan SLABBERT'): ['Eleanor BRINKHOFF/Megan SLABBERT'],
    ('Rowing', 'Elodie RAVERA/Emma LUNATTI'): ['Elodie RAVERA SCARAMOZZINO/Emma LUNATTI'],
    ('Rowing', 'Konan PAZZAIA/Fintan MCCARTHY'): ['Fintan MC CARTHY/Konan PAZZAIA'],
    ('Rowing', 'Patrick LONCARIC/Anton LONCARIC'): ['Patrik LONCARIC/Anton LONCARIC'],
    ('Rowing', 'Teal COHEN/Kate KNIFTON'): ['Teal COHEN/Kaitlin KNIFTON'],
    ('Rowing Coastal', 'Cam BUCHAN/Natacha SEARSON'): ['Cameron BUCHAN/Natacha SEARSON'],
    ('Sailing', 'Mikolaj STANIUL/Jakub SZTORCH'): ['Mikolaj STANIUL/Jakub SZTORCH'],      # codice scritto in minuscolo nella fonte
    ('Sailing', 'Danai PONTIFIX'): ['Danae PONTIFEX'],
    ('Sailing', 'Diego BOTIN le CHEVER/Florian TRITTEL P'): ['Diego BOTIN/Florian TRITTEL PAUL'],
    ('Shooting', 'Andelija STEVANOVIC/Aleksa RAKONJAC'): ['Andjelija STEVANOVIC/Aleksa RAKONJAC'],
    ('Shooting', 'Cecilia OSSI/Peter FIORI'): ['Cecelia OSSI/Peter Matthew FIORI'],
    ('Shooting', 'Inder Singh SURUCHI/KAMALJEET'): ['Inder Singh SURUCHI/Kamaljeet KAMALJEET'],
    ('Shooting', 'Maria Ines COELHO de BARROS'): ['Ines DE BARROS'],
    ('Shooting', 'Mohammed AL-RUMAIHI/Kholoud AL-KHALAF'): ['AL-RUMAIHI/Kholoud AL-KHALAF'],
    ('Squash', 'Marwan EL SHORBAGY'): ['Marwan ELSHORBAGY'],
    ('Squash', 'Miguel A RODRIGUEZ'): ['Miguel RODRIGUEZ'],
    ('Squash', 'Mohamed EL SHORBAGY'): ['Mohamed ELSHORBAGY'],
    ('Trampoline', 'Anzhela BLADTCEVA'): ['Anzhela BLADTSEVA'],
    ('Weightlifting', 'Ajah PRITCHARD-LOLO'): ['Ajah PRITCHARD LOLO'],
    ('Weightlifting', 'Andrea COSTRUTA'): ['Andreea COTRUTA'],
    ('Weightlifting', 'Beatriz PIRON CANDELARIO'): ['Beatriz Elizabeth PIRON CANDELARIO'],
    ('Weightlifting', 'Bernardin KINGUE MATAM'): ['Bernardin Ledoux KINGUE MATAM'],
    ('Weightlifting', 'Erick ESTUPINAN VACACELA'): ['Erick Wellington ESTUPINAN VACACELA'],
    ('Weightlifting', 'Faris Ibrahim EL-BAKH'): ['Fares Ibrahim E H ELBAKH'],
    ('Weightlifting', 'Noureldin Mohamed Mahmoud ZAKY'): ['Mohamed Mahmoud NOURELDIN', 'Noureldin ZAKY'],
    ('Weightlifting', 'Rahma Ahmed ELSAYED'): ['Ahmed Abdelrazek Hassan ELSAYED RAHMA'],
    ('Weightlifting', 'Sohalia CORTEZ GONZALEZ'): ['Sohaila CORTEZ GONZALEZ'],
    ('Wrestling', 'Amirreza Fardin MASOUMI'): ['Amirreza Fardin MASOUMI VALADI'],
    ('Wrestling', 'Anthony MONTERO CHIRINOS'): ['Anthony Jose MONTERO CHIRINOS'],
    ('Wrestling', 'Chirag CHIKKARA'): ['Chirag CHIRAG'],
    ('Wrestling', 'Pedro GONCALVES'): ['Pedro Samuel GONCALVES DA SILVA'],
}


# ====================================================================== SICUREZZA
def controllo(metodo, percorso, corpo=None):
    """Prende il posto del controllo di athletes2.py: passa solo ciò che è scritto in cima al file."""
    if metodo == "GET" or (metodo == "POST" and re.fullmatch(r"data_sources/[0-9a-f-]+/query(\?.*)?", percorso)):
        return
    m = re.fullmatch(r"blocks/([0-9a-f-]+)/children", percorso)
    if metodo == "PATCH" and m and m.group(1) in PAGINE_ATHLETES and set(corpo or {}) == {"children"}:
        blocchi = corpo["children"]
        if len(blocchi) == 1 and blocchi[0].get("type") == "heading_2" \
                and blocchi[0]["heading_2"]["rich_text"][0]["text"]["content"] == TITOLO:
            return
    if metodo == "DELETE" and percorso.startswith("blocks/") and percorso[7:] in BLOCCHI_NOSTRI and corpo is None:
        return
    raise PermissionError(f"SCRITTURA BLOCCATA: {metodo} {percorso}. In Athletes si può solo scrivere la tabella dei risultati.")


A.controlla_scrittura = controllo                # da qui in poi ogni chiamata di athletes2.py usa questo controllo


# ====================================================================== LETTURA DEGLI AGENTI
def leggi_agenti(agenti):
    """Le gare di tutti gli atleti, come in athletes2.py. Restituisce (atleti, squadre, agenti non letti)."""
    elenco, squadre, saltati, gia_letti = [], [], [], {}
    for a in agenti:
        colonne = {c for voce in a["chi"] for c in voce if c} | set(a.get("altre", []))
        colonne |= {a.get("data", "Data"), a.get("torneo", "Torneo")}
        colonne |= ({a["id_membri"]} if a.get("id_membri") else set()) | (set() if a.get("senza_genere") else {"Gender"})
        facolt = tuple(sorted(set(a.get("facolt", [])) - colonne))
        chiave = (a["ds"], tuple(sorted(colonne)), facolt)        # canottaggio: un db per due sport, letto una volta
        try:
            if chiave not in gia_letti:
                gia_letti[chiave] = A.leggi(a["ds"], sorted(colonne), f"Agente {a['nome']}", facoltative=facolt)
        except RuntimeError as e:
            saltati.append(a["nome"])
            A.log(f"  {a['nome']:<16} NON LETTO: {e}")
            continue
        atleti = A.raccogli(a, [dict(r) for r in gia_letti[chiave]])
        elenco.append(atleti)
        nazionali = raccogli_squadre(a, [dict(r) for r in gia_letti[chiave]]) if SQUADRE else []
        squadre += nazionali
        A.log(f"  {a['nome']:<16} {len(atleti):>5} atleti" + (f" · {len(nazionali)} squadre" if nazionali else ""))
    atleti, _ = A.unisci_agenti(elenco)
    return atleti, squadre, saltati


# ====================================================================== LE NAZIONALI
# Per ogni agente: quali righe sono gare di squadra. La disciplina è quella di athletes2.py, tranne dove è indicata.
# Se una nazione ha due equipaggi nella stessa gara, nella tabella resta il piazzamento migliore.
GARE_SQUADRA = {
    "Archery": (lambda r: "Team" in (r["Categoria"] or ""), None),                      # uomini, donne e misto
    "Scherma": (lambda r: r["Gara"] == "Squadre", lambda r: f"{A.G.get(r['Gender'], '?')} Team {A.ARMI.get(r['Arma'], '?')}"),
    "Cycling Track": (lambda r: r["Specialità"] in ("Team Sprint", "Team Pursuit"), None),
    "Canoe Sprint": (lambda r: " K4 " in (r["Specialità"] or ""), None),
    "Equestrian": (lambda r: r["Tipo"] == "Squadra" and r["Cavaliere"] != "Next competitor", lambda r: f"{r['Disciplina']} Team"),
    "Gym Artistic": (lambda r: r["Specialità"] in ("MAG Team", "WAG Team"), None),
    "Gym Rhythmic": (lambda r: r["Specialità"] == "Group All-Around", None),
    "Rowing": (lambda r: r["Disciplina"] == "Rowing" and bool(re.search(r"\((M|W)(4|8)", r["Specialità"] or "")), None),
    "Triathlon": (lambda r: r["Disciplina"] == "Staffetta mista", None),
}


def raccogli_squadre(a, righe):
    """Le gare delle nazionali di un agente: una voce per NOC e disciplina, con la stessa forma degli atleti."""
    if a["nome"] not in GARE_SQUADRA:
        return []
    vale, disciplina = GARE_SQUADRA[a["nome"]]
    disciplina = disciplina or a["disc"]
    gruppi = defaultdict(list)
    for r in righe:
        if vale(r):
            gruppi[disciplina(r)].append(r)
    fuori = []
    for d, sue in gruppi.items():
        # lo stesso agente, ma al posto del nome dell'atleta c'è la sigla della nazione
        finto = {k: v for k, v in a.items() if k not in ("squadra", "coppia", "tieni", "prepara", "dopo", "varianti", "id_membri")}
        finto |= {"id": None, "chi": [(voce[1], voce[1], None, None) for voce in a["chi"]], "disc": lambda r, d=d: d}
        for x in A.raccogli(finto, sue).values():
            if re.fullmatch(r"[A-Z]{3}", x["noc"]) and x["noc"] not in A.SENZA_NAZIONE:
                x["nome"] = f"{x['noc']} · {d}"
                fuori.append(x)
    return fuori


def collega_squadre(squadre, righe, gia_prese):
    """{pagina: [squadra]}. La pagina deve avere la sigla nel nome («ITA Men's Epee», «Team ITA»), lo stesso NOC,
    lo stesso Sport e la stessa Disciplina; con due pagine uguali valgono tutte e due."""
    per_chiave = {(x["sport"], x["noc"], A.norma_disc(d)): x for x in squadre for d in x["disc"]}
    trovate = {}
    for r in righe:
        noc, nome = A.codice_noc(r["NOC"]), A.pulisci(r["Cognome e Nome"])
        if r["_page"] in gia_prese or not noc or "/" in nome or not re.fullmatch(rf"Team {noc}|{noc} .+", nome):
            continue
        chi = [per_chiave[k] for k in {(r["Sport"], noc, A.norma_disc(d)) for d in r["Disciplina"] or []} if k in per_chiave]
        if len(chi) == 1:
            trovate[r["_page"]] = [dict(chi[0], come="squadra: NOC + disciplina")]
    return trovate


# ====================================================================== CHI È CHI IN ATHLETES
def senza_titoli(nome):
    """«Kelsey MITCHELL OLY» -> «Kelsey MITCHELL»."""
    return TITOLI.sub("", nome or "")


def noc_e_genere(x, r):
    """Stessa nazione (esatta) e genere compatibile, senza il codice federale di un altro atleta."""
    return bool(r["_noc"]) and r["_noc"] in x["nocs"] and A.compatibile(x, r)


def stessa_nascita(x, r):
    """False se la pagina r ha una data di nascita diversa dalle altre pagine già date all'atleta."""
    return not r["DOB"] or all(y["DOB"] in (None, "", r["DOB"]) for y in x["righe_a"])


def unici(coppie):
    """Tiene solo le coppie (atleta, pagina) senza alternative né da una parte né dall'altra."""
    per_x, per_r = Counter(id(x) for x, _ in coppie), Counter(r["_page"] for _, r in coppie)
    return [(x, r) for x, r in coppie if per_x[id(x)] == 1 and per_r[r["_page"]] == 1]


def collega(atleti, righe):
    """{pagina di Athletes: [atleti degli agenti]} e {pagina: motivo} per i casi dubbi, in cui non si scrive.

    Di norma a una pagina corrisponde un atleta. Sono due solo se fa due sport vicini (es. canottaggio e beach
    sprint) e in Athletes ha una pagina sola: la tabella allora li contiene tutti e due."""
    pagine, dubbi, confermate = defaultdict(list), {}, set()
    confermati = {(s, A.chiave_nome(n)): {A.chiave_nome(v) for v in veri} for (s, n), veri in CONFERMATI.items()}
    # copie delle righe con il nome senza titoli: l'originale resta com'è per i rapporti
    righe = [dict(r, **{"Cognome e Nome": senza_titoli(r["Cognome e Nome"])}) for r in righe]
    per_sport = defaultdict(list)
    for x in atleti:
        if x["ris"]:
            per_sport[x["sport"]].append(x)
    for sport, xx in sorted(per_sport.items()):
        vicine = [r for r in righe if r["Sport"] in A.stesso_sport(sport)]
        # 1) le regole di athletes2.py: codice; nome + NOC + genere; nome quasi uguale con un solo candidato
        A.abbina(xx, vicine)
        presi = {r["_page"] for x in xx for r in x["righe_a"]}
        liberi = [x for x in xx if not x["righe_a"]]
        libere = [r for r in vicine if r["_page"] not in presi and r["Sport"] == sport]
        # 2) beach volley (il VIS scrive solo i cognomi) e soprannomi già confermati nello script ponte
        if sport == "Beachvolley":
            trovate = [(x, r) for x in liberi for r in libere if noc_e_genere(x, r)
                       and P.stessa_coppia_beach(x["nome"], r["Cognome e Nome"])]
        else:
            trovate = []
        for x in liberi:
            veri = {A.chiave_nome(P.SOPRANNOMI[k]) for k in x["chiavi"] if k in P.SOPRANNOMI}
            trovate += [(x, r) for r in libere if r["_k"] in veri and A.compatibile(x, r) and (x, r) not in trovate]
        for x, r in unici(trovate):
            x["righe_a"], x["come"] = [r], "nome della fonte"
        # 3) altre pagine dello stesso atleta (Athletes ne ha a volte una per disciplina): nome e NOC identici
        presi = {r["_page"] for x in xx for r in x["righe_a"]}
        per_nome = defaultdict(list)
        for x in xx:
            for k in x["chiavi"]:
                per_nome[k].append(x)
        for r in libere:
            if r["_page"] not in presi:
                chi = [x for x in per_nome.get(r["_k"], []) if noc_e_genere(x, r)]
                if len(chi) == 1 and chi[0]["righe_a"]:
                    chi[0]["righe_a"].append(r)
                elif chi:
                    dubbi[r["_page"]] = "più atleti possibili con lo stesso nome"
                elif not r["_noc"]:        # pagina senza NOC: serve un solo atleta con quel nome in tutto lo sport
                    chi = [x for x in per_nome.get(r["_k"], []) if A.compatibile(x, r)]
                    if len(chi) == 1 and chi[0]["righe_a"] and stessa_nascita(chi[0], r):
                        chi[0]["righe_a"].append(r)
        # 4) pagine scritte in modo diverso dalla fonte, controllate una per una (CONFERMATI)
        presi = {r["_page"] for x in xx for r in x["righe_a"]}
        for r in vicine:
            veri = confermati.get((r["Sport"], r["_k"]))
            if veri and r["_page"] not in presi and (r["_page"] not in pagine or r["_page"] in confermate):
                # pagina «Cycling» di un pistard: si usa l'atleta della pista se su strada non ce n'è uno con quel nome
                suo = any(x["chiavi"] & veri for x in per_sport.get(r["Sport"], []))
                chi = [x for x in xx if x["chiavi"] & veri and (x["sport"] == r["Sport"] or not suo or not x["righe_a"])
                       and not (r["_gen"] and x["genere"] and r["_gen"] != x["genere"]) and stessa_nascita(x, r)]
                for x in chi:
                    x["righe_a"].append(r)
                    x["come"] = "nome confermato" if len(x["righe_a"]) == 1 else x["come"]
                    confermate.add(r["_page"])
        for x in xx:
            # se c'è una pagina proprio di questo sport si usa quella, non quella dello sport vicino
            sue = [r for r in x["righe_a"] if r["Sport"] == sport] or x["righe_a"]
            sue += [r for r in x["righe_a"] if r["_page"] in confermate and r not in sue]
            if len({r["DOB"] for r in sue if r["DOB"]}) > 1:       # date di nascita diverse: due persone omonime
                dubbi.update({r["_page"]: "omonimi con date di nascita diverse" for r in sue})
                continue
            for r in sue:
                pagine[r["_page"]].append(x)
    for pagina, xx in list(pagine.items()):
        if len({x["sport"] for x in xx}) < len(xx) and pagina not in confermate:      # due atleti dello stesso sport sulla stessa pagina
            dubbi[pagina] = "due atleti degli agenti per la stessa pagina"
        if pagina in dubbi:
            del pagine[pagina]
    return pagine, dubbi


def righe_della_pagina(xx):
    """Le righe della tabella, dalla gara più recente."""
    unito = {"ris": {}}
    for x in xx:
        A.unisci_risultati(unito, x)
    return A.righe_risultati(unito)[:MAX_RIGHE]


# ====================================================================== LA TABELLA
def blocco_risultati(righe):
    """Un solo blocco: titolo richiudibile con dentro la riga dell'impronta e una tabella per ogni agente."""
    dentro = [{"type": "paragraph", "paragraph": {"rich_text": A.rt(
        f"{len(righe)} gare · aggiornato il {dt.date.today():%d/%m/%Y} da risultati_athletes.py: questa parte si riscrive "
        f"da sola, scrivi le tue note fuori da qui · #{A.impronta(righe)}", grigio=True, corsivo=True)}}]
    agenti = list(dict.fromkeys(r[0] for r in righe))
    for agente in agenti:
        sue = [r[1:] for r in righe if r[0] == agente]
        if len(agenti) > 1:
            dentro.append({"type": "heading_3", "heading_3": {"rich_text": A.rt(agente)}})
        for i in range(0, len(sue), 99):                           # una tabella ha al massimo 100 righe
            celle = [("Data", "Gara", "Disciplina", "Risultato")] + sue[i:i + 99]
            dentro.append({"type": "table", "table": {
                "table_width": 4, "has_column_header": True, "has_row_header": False,
                "children": [{"type": "table_row", "table_row": {"cells": [A.rt(c or " ") for c in riga]}} for riga in celle]}})
    return {"type": "heading_2", "heading_2": {"rich_text": A.rt(TITOLO), "is_toggleable": True, "children": dentro}}


def figli(blocco):
    """Tutti i blocchi contenuti in una pagina o in un blocco (solo il primo livello)."""
    blocchi, cursore = [], None
    while True:
        r = A.chiama("GET", f"blocks/{blocco}/children?page_size=100" + (f"&start_cursor={cursore}" if cursore else ""))
        blocchi += r["results"]
        if not r.get("has_more"):
            return blocchi
        cursore = r["next_cursor"]


def sezioni(pagina):
    """I blocchi «🏅 Risultati dagli agenti» della pagina: [(id, impronta, gare, intatta)].

    «intatta» è False se dentro c'è qualcosa che lo script non ha scritto (es. una nota): allora non si tocca."""
    trovate = []
    for b in figli(pagina):
        if b["type"] == "heading_2" and A.testo_blocco(b).strip() == TITOLO:
            dentro = figli(b["id"]) if b.get("has_children") else []
            prima = A.testo_blocco(dentro[0]) if dentro and dentro[0]["type"] == "paragraph" else ""
            m = re.match(r"(\d+) gare · .*#([0-9a-f]{10})$", prima.strip())
            intatta = bool(m) and all(c["type"] in ("table", "heading_3") for c in dentro[1:])
            trovate.append((b["id"], m.group(2) if m else "", int(m.group(1)) if m else 0, intatta))
    return trovate


# ====================================================================== MEMORIA
def carica_cache():
    if os.getenv("RICONTROLLA", "").strip().lower() == "true":
        return {}
    try:
        return json.loads((CARTELLA / NOME_CACHE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def salva_cache(cache):
    (CARTELLA / NOME_CACHE).write_text(json.dumps(cache, sort_keys=True), encoding="utf-8")


# ====================================================================== SCRITTURA
def scrivi(da_fare, cache, accorcia):
    """Scrive le tabelle nuove o cambiate. da_fare = {pagina: (nome, righe)}. Restituisce True se non ci sono errori."""
    esiti, errori, avvisi, conta = Counter(), [], [], threading.Lock()

    def lavora(pagina, nome, righe):
        if A.minuti() > A.TEMPO_MAX_MINUTI:
            with conta:
                esiti["rimandate"] += 1
            return
        try:
            imp, vecchie = A.impronta(righe), sezioni(pagina)
            if any(not s[3] for s in vecchie):
                with conta:
                    esiti["modificate a mano"] += 1
                    avvisi.append(f"{nome}: nel riquadro dei risultati c'è qualcosa scritto a mano, non lo tocco")
                return
            giusta = next((s for s in vecchie if s[1] == imp), None)
            if not giusta and not accorcia and any(s[2] > len(righe) for s in vecchie):
                with conta:
                    esiti["non accorciate"] += 1
                    avvisi.append(f"{nome}: la tabella ha {max(s[2] for s in vecchie)} gare, ora ne trovo {len(righe)}")
                return
            if not giusta:
                A.chiama("PATCH", f"blocks/{pagina}/children", {"children": [blocco_risultati(righe)]})
            for s in vecchie:                                      # solo adesso si toglie la vecchia
                if s is not giusta:
                    with conta:
                        BLOCCHI_NOSTRI.add(s[0])
                    try:
                        A.chiama("DELETE", f"blocks/{s[0]}")
                    except RuntimeError as e:
                        if "non trova" not in str(e):              # già cancellata: va bene
                            raise
            with conta:
                cache[pagina] = [imp, len(righe)]
                esiti["già giuste" if giusta else "aggiornate" if vecchie else "nuove"] += 1
                fatte = esiti["aggiornate"] + esiti["nuove"]
                if not giusta and fatte % 500 == 0:
                    salva_cache(cache)
                    A.log(f"  {fatte} pagine scritte · {A.minuti():.0f} minuti")
        except (RuntimeError, PermissionError) as e:
            with conta:
                errori.append(str(e)[:200])

    with ThreadPoolExecutor(A.OPERAI) as gruppo:
        for f in [gruppo.submit(lavora, p, *v) for p, v in da_fare.items()]:
            f.result()
    salva_cache(cache)
    A.log("Tabelle " + " · ".join(f"{k}: {esiti[k]}" for k in (
        "nuove", "aggiornate", "già giuste", "non accorciate", "modificate a mano", "rimandate")) + f" · errori: {len(errori)}")
    for t in avvisi[:30]:
        A.log(f"  {t}")
    for e, n in Counter(errori).most_common(10):
        A.log(f"  {n} × {e}")
    if esiti["rimandate"]:
        A.log("RILANCIA lo script: riprende dalle pagine che mancano.")
    return not errori


def primo_carico_fatto(pagine):
    """Il lancio automatico scrive solo se Gualtiero ha già fatto un lancio vero a mano: cerca una tabella già scritta."""
    return any(sezioni(p) for p in list(pagine)[:60])


# ====================================================================== PROGRAMMA
def main():
    if not os.environ.get("NOTION_TOKEN", "").strip():
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    prova = os.getenv("DRY_RUN", "true").strip().lower() != "false"
    automatico = os.getenv("AUTOMATICO", "").strip().lower() == "true"
    massimo = int(os.getenv("MASSIMO") or 0)
    scelto = (os.getenv("SPORT") or "tutti").strip()
    agenti = [a for a in A.AGENTI if scelto.lower() == "tutti" or a["sport"] in A.stesso_sport(scelto)]
    if not agenti:
        sys.exit(f"ERRORE: nessun agente per lo sport «{scelto}».")
    A.log(f"RISULTATI IN ATHLETES · versione 0.2 · sport: {scelto} · " + ("SOLO PROVA (non scrivo)" if prova else "LANCIO VERO"))

    # 1. Athletes, letto nei due versi: una riga nascosta in una lettura compare nell'altra (README, regola 12)
    colonne = ["Cognome e Nome", "Sport", "NOC", "Disciplina", "DOB"] + A.COLONNE_ID
    righe = list({r["_page"]: r for verso in ("ascending", "descending")
                  for r in A.leggi(A.DS_ATHLETES, colonne, "Athletes", verso)}.values())
    PAGINE_ATHLETES.update(r["_page"] for r in righe)
    A.log(f"Pagine in Athletes: {len(righe)}\n\nATLETI NEI DATABASE DEGLI AGENTI")

    # 2. Gli agenti. Se uno non si legge ci si ferma: le tabelle sarebbero incomplete
    atleti, squadre, saltati = leggi_agenti(agenti)
    if saltati:
        A.log(f"FERMATO: agenti non letti: {', '.join(saltati)}. In Notion non è stato scritto nulla.")
        return 1

    # 3. Chi è chi, e quali pagine sono nuove o cambiate
    pagine, dubbi = collega(atleti, righe)
    nazionali = collega_squadre(squadre, righe, set(pagine) | set(dubbi))
    pagine.update(nazionali)
    A.log(f"\nPagine di squadre nazionali riconosciute: {len(nazionali)}")
    tabelle = {p: righe_della_pagina(xx) for p, xx in pagine.items()}
    per_pagina = {r["_page"]: r for r in righe}
    cache = carica_cache()
    da_fare = {p: (per_pagina[p]["Cognome e Nome"], t) for p, t in tabelle.items() if (cache.get(p) or [""])[0] != A.impronta(t)}

    sport_letti = {a["sport"] for a in agenti}
    A.log("\nPAGINE DI ATHLETES (con la tabella · in tutto)")
    for s in sorted(sport_letti):
        tutte = [r for r in righe if r["Sport"] == s]
        A.log(f"  {s:<18} {sum(r['_page'] in tabelle for r in tutte):>5} · {len(tutte):>5}")
    con_agente = {a["sport"] for a in A.AGENTI}
    fuori = []
    for r in righe:
        if r["_page"] in tabelle or (r["Sport"] in con_agente and r["Sport"] not in sport_letti):
            continue
        motivo = dubbi.get(r["_page"]) or ("Sport vuoto" if not r["Sport"] else "sport non presente in Agents Athletes"
                                           if r["Sport"] not in con_agente else "nessun atleta corrispondente negli agenti")
        fuori.append([r["Cognome e Nome"], r["Sport"] or "", r["NOC"] or "", " / ".join(r["Disciplina"] or []), motivo,
                      f"https://app.notion.com/p/{r['_page'].replace('-', '')}"])
    A.log("\nPAGINE SENZA TABELLA (elenco in risultati_athletes_senza.csv)")
    for motivo, n in Counter(f[4] for f in fuori).most_common():
        A.log(f"  {motivo}: {n}")
    with open(CARTELLA / "risultati_athletes_senza.csv", "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows([["Nome", "Sport", "NOC", "Disciplina", "Motivo", "Pagina"]] + sorted(fuori, key=lambda x: (x[4], x[1], x[0])))
    # abbinamenti fatti con un nome non identico: da scorrere a occhio dopo la prova
    with open(CARTELLA / "risultati_athletes_abbinati.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Nome in Athletes", "Nome negli agenti", "Sport", "NOC", "Trovato per", "Nome identico", "Gare", "Pagina"])
        for p, xx in sorted(pagine.items(), key=lambda v: (per_pagina[v[0]]["Sport"] or "", per_pagina[v[0]]["Cognome e Nome"])):
            r = per_pagina[p]
            w.writerow([r["Cognome e Nome"], " + ".join(x["nome"] for x in xx), r["Sport"], r["NOC"] or "", " + ".join(x["come"] for x in xx),
                        "squadra" if p in nazionali else "sì" if all(A.chiave_nome(senza_titoli(r["Cognome e Nome"])) in x["chiavi"] for x in xx) else "NO", len(tabelle[p]), f"https://app.notion.com/p/{p.replace('-', '')}"])
    esempi = sorted(tabelle, key=lambda p: (A.codice_noc(per_pagina[p]["NOC"]) != "ITA", -len(tabelle[p])))[:40]
    with open(CARTELLA / "risultati_athletes_esempio.txt", "w", encoding="utf-8") as f:
        for p in esempi:
            f.write(f"\n=== {per_pagina[p]['Cognome e Nome']} · {per_pagina[p]['Sport']} · {len(tabelle[p])} gare · #{A.impronta(tabelle[p])}\n")
            f.writelines(f"  {d:<10}  {g[:60]:<60}  {disc[:28]:<28}  {e}   [{ag}]\n" for ag, d, g, disc, e in tabelle[p])

    A.log(f"\nTabelle pronte: {len(tabelle)} · da scrivere o controllare: {len(da_fare)} · già in memoria: {len(tabelle) - len(da_fare)}"
          f" · tempo stimato: {len(da_fare) * 2 * A.INTERVALLO / 60:.0f} minuti")
    if prova:
        A.log("Prova terminata: in Notion non è stato scritto nulla.")
        return 0
    if automatico and da_fare and not cache and not primo_carico_fatto(tabelle):
        A.log("LANCIO AUTOMATICO FERMATO: il primo carico si fa a mano (Run workflow senza «Solo prova»).")
        return 0
    if massimo:
        da_fare = dict(list(da_fare.items())[:massimo])
        A.log(f"Limite richiesto: scrivo al massimo {massimo} pagine: " + ", ".join(v[0] for v in list(da_fare.values())[:20]))
    return 0 if scrivi(da_fare, cache, os.getenv("RICONTROLLA", "").strip().lower() == "true") else 1


if __name__ == "__main__":
    codice = 1
    try:
        codice = main()
    except SystemExit as e:
        codice = e.code if isinstance(e.code, int) else 1
        if not isinstance(e.code, int):
            A.log(str(e.code))
    except Exception:
        import traceback
        A.log(traceback.format_exc())
    finally:
        A.log(f"\nDurata: {A.minuti():.1f} minuti")
        (CARTELLA / "rapporto_risultati_athletes.txt").write_text("\n".join(A._log) + "\n", encoding="utf-8")
    sys.exit(codice)
