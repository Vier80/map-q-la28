#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ponte risultati · dagli agenti a Risultati A e B – repo map-q-la28        versione 0.41 (1/1/2027)

DUE MODI DI LANCIO (variabile MODO)
  prova    (predefinito) legge e scrive solo il rapporto: Notion non cambia.
  scrivi   aggiunge a Risultati A e B SOLO le righe che mancano. Non modifica e non cancella mai nulla:
           «controllo» blocca qualsiasi altra chiamata a Notion.

CHE COSA FA
  1. Legge i risultati dai database degli agenti (Pentathlon, Trampoline, Badminton, Scherma, Tiro,
     Ginnastica artistica e ritmica, Canottaggio e beach sprint, Surf, Equitazione, Pugilato, Lotta, Tuffi, Tennistavolo, Vela, Tiro con l'arco, Arrampicata, Judo, Taekwondo, Tennis ATP e WTA, Triathlon, Canoa slalom e sprint, Skateboarding, Beach volley, BMX Racing e Freestyle, Mountain bike, Ciclismo su pista e su strada, Sollevamento pesi, Squash).
  2. Tiene i primi 8 di ogni gara (nella ritmica i primi 10, ai Mondiali i primi 18) e TUTTI gli italiani (decisione del 29/12/2026; nella scherma, per ora,
     gli italiani oltre l'8° posto si contano soltanto; nel tiro e nell'artistica si scrivono in Risultati A e si contano in B).
  3. Trova la pagina dell'atleta in Athletes: prima con il codice federale, poi con nome + NOC.
     Chi non ha una pagina, o ha un nome solo simile, resta nel rapporto: lo sistema Gualtiero.
  4. Prepara la riga: Result, Evento, Anno, Mese, Disciplina, Athlete, Nations, 🏟️ Rating (badminton, scherma, tennistavolo, vela, arco, arrampicata, judo, taekwondo e triathlon), PFM (ginnastica), Draw (pugilato e lotta), Score (tuffi), KG (sollevamento pesi).
  5. La confronta con le righe che ci sono già e scrive un rapporto.

GLI STATI DI UNA RIGA
  UGUALE / RESULT DIVERSO   c'è già in Notion, con lo stesso piazzamento o con un altro
  NUOVA                     manca: è l'unico stato che viene scritto con MODO=scrivi
  ANNO SBAGLIATO            c'è già, ma con un Anno che non corrisponde all'Evento: scriverla farebbe un doppione
  DA CONTROLLARE            quel posto è già occupato da un altro atleta
  SENZA RATING              badminton, scherma, tennistavolo, vela, arco, arrampicata, judo, taekwondo e triathlon: il Rating non si può calcolare
  IN ATTESA                 torneo finito da meno di 2 giorni: i dati possono ancora cambiare
  OLTRE L'8°                scherma, e tiro, artistica, tennistavolo e arco in Risultati B: italiano dopo l'8° posto, solo contato (vedi «oltre» in SPORT)
  SOLO CONFRONTO            torneo che Gualtiero inserisce solo in parte (quinta colonna «confronta» in ponte_eventi.csv)
  DISCIPLINA ASSENTE        in Risultati A o B manca l'opzione della Disciplina: va aggiunta da Gualtiero
  INCERTO / DA CREARE       atleta non riconosciuto con certezza / senza pagina in Athletes

IL RATING
  Scherma: fisso secondo il livello della gara (tabella RATING_SCHERMA), come nelle righe messe a mano.
  Badminton, tennistavolo, arco (solo individuale), arrampicata, judo, taekwondo e triathlon: formula di Gualtiero: gli 8 partecipanti messi meglio in classifica, un punteggio per ognuno, somma.
  Come classifica si usa l'ELO PRIMA del torneo (decisione del 29/12/2026), letto da badminton-elo.json
  e da tennistavolo-elo.json; per l'arco da archery-performance.json;
  per l'arrampicata da sportclimbing-performance.json; per il judo da judo-elo.json; per il taekwondo da taekwondo-performance.json.
  Doppi del tennistavolo: le coppie con un ELO sono poche, quindi il valore verrebbe troppo alto. Si moltiplica per un
  fattore ricavato dalle gare del 2026 (FATTORE_DOPPI_TT); non nelle WTT Finals, dove il Rating a mano è quasi il massimo.
  Se per quella gara c'è già un Rating messo a mano, si usa quello.

LA SCHERMA
  Solo gare INDIVIDUALI: le squadre restano a mano. La FIE dà lo stesso nome a due edizioni dello stesso
  anno (Berna di maggio e di novembre): in ponte_eventi.csv il torneo porta quindi anche il mese, «… 2026 · 05».
  Chi esce nei gironi non è nel database dell'agente, quindi non compare. I Giochi asiatici non sono sul sito FIE.

IL TIRO
  Classifica di una gara: prima i finalisti, poi gli altri nell'ordine della qualificazione (come l'ELO, scheda 60).
  Squadre miste: la pagina è quella della coppia («Nome COGNOME/Nome COGNOME»); si tengono le 4 finaliste e le italiane.
  Lo skeet a squadre miste non si prepara: Gualtiero non lo inserisce.

LA GINNASTICA ARTISTICA E RITMICA
  Il piazzamento è la colonna Posizione dell'agente; in più si scrive il punteggio in PFM (finale, o qualificazione
  per chi non è arrivato in finale). Solo Senior. Le squadre usano le pagine «ITA MAG Team», «ITA WAG Team»…
  Ritmica: solo i due concorsi generali, come nell'agente; i gruppi usano le pagine «ITA RGI Group».
  Gli Eventi «26WC_…», NCAA, campionati nazionali ecc. sono l'elenco dei migliori punteggi di Gualtiero: non si toccano.

IL PUGILATO
  Ogni riga dell'agente è un incontro e il Player 1 è sempre il vincitore. Finale = 1 e 2, poi SF, QF, R16, R32, R64.
  Solo le 16 categorie che Gualtiero inserisce (PESI). Una categoria senza la finale non si prepara.
  Giochi del Mediterraneo, centroamericani e sudamericani: solo le 4 medaglie, più tutti gli italiani.
  Draw = numero di pugili della categoria. I nomi scritti in modo troppo diverso sono nella tabella SOPRANNOMI.

LA LOTTA
  Ogni riga dell'agente è un incontro. 1 e 2 dalla finale, 3 e 5 dalle finali per il bronzo; dal 7° posto in giù
  l'ordine lo danno i punti di classifica UWW (5 schienata, 4 superiorità, 3 ai punti…), come sul sito UWW.
  Atleti riconosciuti dal codice «ID UWW». Primi 8 ai Mondiali, 4 ai Panamericani e ai Giochi asiatici, 6 negli altri,
  più tutti gli italiani. Il nome del torneo in ponte_eventi.csv porta l'anno («Zagreb Open · 2026»), perché UWW lo ripete.

I TUFFI
  Il posto è la colonna Posizione dell'agente; i ritirati non hanno un posto e non si preparano. Score = punteggio dell'ultima
  fase disputata (finale, altrimenti semifinale, altrimenti preliminari). Primi 12 nelle gare individuali di Europei e
  Mondiali, primi 8 altrove, più tutti gli italiani. L'agente non ha codici atleta: vale il nome, e in Athletes ogni
  tuffatore ha una pagina per disciplina.

IL TENNISTAVOLO
  Ogni riga dell'agente è un incontro e il Player 1 è il vincitore: 1 e 2 dalla finale, poi SF e QF. Per gli italiani anche
  R16, R32, R64, R128 e, negli Smash, q1, q2, q3, q4 (turno di qualificazione in cui escono), come nelle righe a mano.
  Doppi di Contender e Star Contender: solo le prime 4 coppie, più le italiane. Atleti riconosciuti dal codice «ID ITTF».
  Se manca un incontro (Europe Smash 2026, una semifinale), chi ha vinto il turno prima e non compare più è uscito al turno dopo.
  Italiani oltre l'8° posto: si scrivono in Risultati A e si contano soltanto in B.

LA VELA
  Il posto è la colonna Posizione dell'agente (classifica finale assoluta); le barche mai partite non si preparano.
  49er, 49er FX, 470 e Nacra 17: la pagina è quella dell'equipaggio («Timoniere/Prodiere»). Barche riconosciute dal codice
  «ID WS», poi dal nome + NOC, poi dall'abbinamento già fatto dallo script ELO (vela-elo.json). Primi 10 a Mondiali ed Europei, primi 8 nelle altre regate, più gli italiani
  arrivati nei primi 25 (decisione del 30/12/2026).
  In Risultati A la classe ILCA 6 è scritta «Women's Laser Radial ILCA6», in B «Women's Laser Radial ILCA 6».
  Rating, formula di Gualtiero: 36 / (somma dei posti in classifica delle 8 migliori barche presenti) x 300 + numero di barche.
  36 è la somma 1+2+…+8: con le prime 8 del mondo in gara viene 300 + barche. Come classifica si usa l'ELO di vela-elo.json.

IL TIRO CON L'ARCO
  Solo le 6 gare di LA28 (ricurvo individuale, a squadre e misto; misto compound). Finale = 1 e 2, finale per il bronzo = 3 e 4,
  poi QF; per gli italiani anche R16, R32, R64. Nelle Coppe del Mondo le squadre, e nella Finale di Coppa gli individuali,
  hanno i posti dal 5° all'8° invece di QF: conta la media dei punti per volée nel quarto di finale perso; a pari media è davanti chi ha
  perso allo shoot-off, altrimenti stesso posto.
  Giochi del Mediterraneo, centroamericani e sudamericani: solo i primi 4. Squadre: pagine «ITA Men's Recurve», «ITA Recurve Mixed»;
  il misto compound usa la pagina della coppia. Il Rating c'è solo nell'individuale. Italiani oltre l'8°: scritti in A, contati in B.

L'ARRAMPICATA
  Il posto è la colonna Piazzamento dell'agente (classifica ufficiale), sempre in cifre. L'agente ha una riga per turno: se ne tiene
  una per atleta. Primi 8 più gli italiani: in Risultati A tutti; in Risultati B tutti solo nello Speed, in Boulder e Lead quelli
  oltre l'8° si contano soltanto (è come li inserisce Gualtiero). Senza la finale la gara non si prepara.
  Nel confronto con le righe a mano dello Speed QF vale dal 5° all'8° posto e R16 dal 9° al 16°.

IL JUDO
  Ogni riga dell'agente è un incontro; conta l'ultimo incontro registrato. Finale 1 e 2; finale per il bronzo 3 (vinta) e 5 (persa);
  ripescaggio perso 7; poi R16, R32, R64. Se la finale non si è disputata i due finalisti hanno 2; se il turno dopo manca
  (forfait) vale il posto di chi lo perde. Primi 7 a Mondiali ed Europei, primi 5 nei Grand Slam e al World Masters, il podio ai
  campionati e Giochi asiatici, i primi 2 negli altri continentali e Giochi, più tutti gli italiani. Le squadre miste restano a mano.

IL TAEKWONDO
  Ogni riga dell'agente è un incontro (Player 1 = vincitore); conta l'ultimo turno raggiunto: 1, 2, 3 ai due semifinalisti battuti
  (3 e 4 dove c'è la finale per il bronzo: Grand Prix Final e Grand Slam), QF, R16, R32, R64. Primi 8 a Mondiali, Europei, Grand Prix
  e Grand Slam, il podio negli altri continentali, ai Giochi asiatici e negli Open, i primi 2 ai Centroamericani, più gli italiani
  (oltre quei posti: scritti in A, solo contati in B). Dove ci sono solo le 8 categorie olimpiche «Men +80kg» e «Women +67kg»
  diventano «Men's +87kg» e «Women's +73kg», come nelle righe a mano. Negli Open l'agente non ha i codici: si copiano dalle altre gare.

IL TENNIS (ATP E WTA)
  Solo il singolare e solo il tabellone principale: i doppi restano a mano, l'agente non li ha. Ogni riga è un incontro e il Player 1
  è il vincitore: 1 e 2 dalla finale, poi SF, QF e, per gli italiani, R16, R32, R64, R128 (il turno in cui perdono). Gli italiani
  oltre l'8° posto si scrivono in Risultati A (Slam) e si contano soltanto in B, come nelle righe a mano. Chi perde nelle
  qualificazioni non si prepara. Atleti riconosciuti da «ID ATP» e «ID TML», poi nome + NOC. Il tennis non usa il Rating.

IL TRIATHLON
  Il posto è la colonna Posizione dell'agente (classifica finale). Individuale: primi 8 più gli italiani (oltre l'8°: scritti in A,
  solo contati in B). Staffetta mista: tutte le prime squadre, anche doppiate (LAP), ritirate (DNF), squalificate (DSQ) e non partite (DNS), con le
  pagine «Team ITA»; le seconde squadre (NC) no. In ponte_eventi.csv la staffetta è un torneo a parte («… · Staffetta mista»),
  perché Gualtiero può inserirla in un altro Evento. Nell'agente non c'è un codice che sia anche in Athletes: vale il nome + NOC.
  Rating solo nell'individuale, con la formula comune. Un file con l'ELO del triathlon non esiste ancora: la classifica la calcola
  EloTriathlon da tutte le gare dell'agente (dal 2025), con le regole proposte nella scheda 79 §9 e K 96.

LA CANOA SLALOM
  K1, C1 e kayak cross. L'agente ha una riga per turno: se ne tiene una per atleta, con il Piazzamento finale (classifica ufficiale).
  Mondiali, Europei e Finale di Coppa del Mondo: primi 12 (kayak cross di Mondiali ed Europei: primi 16); altre Coppe del Mondo: primi 8;
  più gli italiani, scritti in Risultati A e solo contati in B. Il codice ICF non è in Athletes: vale il nome + NOC, anche contenuto
  nell'altro. Non usa il Rating.

LA CANOA SPRINT
  Le 10 prove di LA28. L'agente ha una riga per gara (batteria, semifinale, finale): vale il Piazzamento finale, che c'è solo per chi
  ha corso una finale. Si tengono i primi 9 (la finale A); ai Campionati Asiatici i primi 4; più gli italiani, scritti in Risultati A
  e solo contati in B. K1 e C1 = pagina dell'atleta; K2 e C2 = pagina della coppia; K4 = pagina della nazione («ITA Men's K4 500»):
  se una nazione ha due K4 vale il migliore, che conserva il suo posto ufficiale. Non usa il Rating.

LO SKATEBOARDING
  Park e Street. L'agente ha una riga per skater, con la Posizione della classifica finale. Mondiali, Coppa del Mondo (WST) e Giochi: primi 8;
  Street League: primi 10 in ogni tappa (decisione del 31/12/2026); più gli italiani, scritti in Risultati A e solo contati in B. Chi non è partito e non ha una posizione
  non si prepara. Nessun codice atleta: vale il nome + NOC, anche contenuto nell'altro. Non usa il Rating.

IL BEACH VOLLEY
  Ogni riga dell'agente è un incontro e la Coppia 1 è sempre la vincitrice. Il posto è scritto dal VIS (Piazzamento vincitore e sconfitto):
  1, 2, 3, 4, poi QF (5°), R16 (9°), R32 (17°). Nell'Elite16 chi esce nei gironi non ha giocato un turno R32: per lui si scrive il numero.
  Primi 8, più gli italiani, scritti in Risultati A e solo contati in B. Le qualificazioni non contano. Una gara senza la finale non si prepara.
  Il VIS ripete ogni anno lo stesso nome: in ponte_eventi.csv il torneo porta anche l'anno («BPT Elite Gstaad · 2026»).
  La pagina è quella della coppia. Il VIS abbrevia i nomi («Crabb Tr./Budinger», «Anouk/Zoé»): vedi «stessa_coppia_beach». Non usa il Rating.

IL BMX RACING
  L'agente ha una riga per corridore, con la Posizione della classifica finale. Coppa del Mondo ed Europei: primi 8; Mondiali: primi 20; più gli
  italiani, scritti in Risultati A e solo contati in B. Chi cade in finale (DNF) non ha una Posizione, ma prende i punti UCI del suo posto:
  se tra i primi 8 manca un posto, il ponte lo dà a lui (vedi «da_bmx»). Nessun codice in Athletes: vale il nome + NOC. Non usa il Rating.

IL BMX FREESTYLE
  Solo il Park. Una riga per corridore, con la Posizione della classifica finale (vale anche per chi non è partito nella finale). Primi 8, più gli
  italiani, scritti in Risultati A e solo contati in B. L'atleta si riconosce dall'ID UCI, poi da nome + NOC. Non usa il Rating.

LA MOUNTAIN BIKE
  Solo il cross-country olimpico (XCO). Una riga per corridore, con la Posizione della classifica finale: i doppiati (LAP) sono classificati.
  Coppa del Mondo: primi 8; Europei: primi 10; Mondiali: primi 20; più gli italiani, scritti in Risultati A e solo contati in B. A Mondiali ed
  Europei si scrive anche l'italiano ritirato (DNF). L'atleta si riconosce dall'ID UCI, se c'è, poi da nome + NOC. Non usa il Rating.

IL CICLISMO SU PISTA
  Sprint, Keirin, Omnium, Madison, velocità e inseguimento a squadre: è la Posizione della classifica finale. Coppa del Mondo e Giochi del
  Commonwealth: primi 8; Mondiali ed Europei: primi 10; più gli italiani, scritti in Risultati A e solo contati in B.
  Squadre con le pagine «ITA Men's Team Pursuit»: se una nazione ne ha due vale la migliore. Madison: la pagina è quella della coppia.
  Ai Giochi del Commonwealth niente squadre: per l'UCI Inghilterra, Scozia e Galles sono tutte GBR, quindi le inserisce Gualtiero.
  In Athletes le pagine sono divise tra Sport «Cycling Track» e «Cycling»: si cercano in tutti e due. Non usa il Rating.

IL CICLISMO SU STRADA
  Gara in linea e cronometro, con la Posizione ufficiale; le classifiche generali dei giri non si preparano (in Notion non c'è una Disciplina).
  Le crono dentro i giri sono tornei a parte: nella tabella il nome ha in fondo la tappa («Tour de France 2026 (FRA) · Stage 16»).
  Mondiali ed Europei: primi 10 e tutti gli italiani classificati; classiche e crono dei giri: solo i primi 8, gli altri italiani si contano.
  L'atleta si riconosce da nome + NOC, anche nelle pagine della pista (Sport «Cycling Track»). Non usa il Rating.

IL SOLLEVAMENTO PESI
  Vale il Totale, con la Posizione calcolata dall'agente; il Totale va anche nella colonna «KG 🏋🏻‍♀️» (solo Risultati A).
  Quanti posti: Mondiali 5, Europei 8, altri continentali e Mondiali Junior 3; Qualifier 8 nelle categorie di LA28 e 3 nelle altre; più tutti
  gli italiani, con «NM» se non hanno un Totale. La categoria si scrive con i nomi di Risultati A (70 kg = «Men's -71kg IWF», vedi CATEGORIE_PESI).
  Rating fisso come a mano: continentali 350, Mondiali Junior 300, gli altri nessuno. A parità di Totale la fonte non dice chi l'ha raggiunto prima:
  vale il posto scritto in POSTI_UFFICIALI; se non c'è, la riga nuova non si scrive (DA CONTROLLARE). Nessun codice, e spesso manca il NOC: vale il nome, e nel dubbio non si sceglie.

LO SQUASH
  Ogni riga dell'agente è un incontro: conta l'ultimo turno in cui compare il giocatore. 1, 2, SF, QF; per gli italiani anche R16, R32, R64,
  scritti in Risultati A e solo contati in B. Nella finale il vincitore lo dà il punteggio (funzione «lato_squash» di athletes2.py).
  Senza la finale il genere non si prepara. Nessun codice in Athletes: vale il nome + NOC, anche contenuto nell'altro. Non usa il Rating.
  Nelle righe a mano la disciplina può essere anche «Men's Individual» / «Women's Individual» (5 tornei del 2026): vale come «Men's Squash» /
  «Women's Squash» (altri_nomi). Le righe nuove si scrivono sempre con «… Squash».

LE RIGHE CHE LA RICERCA DI NOTION NON MOSTRA (dalla 0.41)
  A volte Notion non mostra nelle ricerche alcune righe scritte da poco, anche per molte ore: sembrerebbero mancare e nascerebbe
  un doppione. Prima di dire che una riga è NUOVA il ponte apre la pagina dell'atleta e guarda le righe collegate
  («MASTER RESULTS» per Risultati A, «MASTER MINOR» per B): lì il collegamento c'è sempre.

IL LANCIO AUTOMATICO (dalla 0.40)
  Ogni giorno il workflow lancia tutti gli sport con MODO=scrivi e AUTOMATICO=si. Le protezioni:
  - MAX_NUOVE vale per ogni sport: chi ne ha di più viene saltato e segnalato, gli altri si scrivono;
  - se uno sport va in errore gli altri continuano, e il lancio risulta fallito;
  - un torneo dell'anno in corso collegato a un Evento di un anno passato («2026…») non si scrive: è segnalato;
  - un torneo che non è in ponte_eventi.csv non si scrive mai: compare tra i TORNEI NUOVI.
  Se c'è il secret NTFY_TOPIC arriva una notifica: quando sono state scritte righe, quando qualcosa non va e il lunedì
  se ci sono tornei nuovi da collegare o atleti senza pagina. Negli altri casi nessun messaggio.

FILE NELLA STESSA CARTELLA
  athletes2.py        lettura di Notion e confronto dei nomi (funzioni già collaudate, non si modifica)
  ponte_eventi.csv    tabella «torneo dell'agente -> tuo Evento -> database A o B»
  badminton-elo.json, tennistavolo-elo.json, vela-elo.json, archery-performance.json, sportclimbing-performance.json, judo-elo.json, taekwondo-performance.json   storico degli ELO, scritto dagli script ELO

USO    NOTION_TOKEN=... SPORT=tutti ANNO=2026 MODO=prova python ponte_risultati.py
"""
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from collections import Counter, defaultdict
from pathlib import Path

import athletes2 as A          # si riusano solo le funzioni di lettura e di confronto dei nomi

CARTELLA = Path(__file__).resolve().parent
DS_RISULTATI = {"A": "2caf48c9-aad9-80f2-ac49-000b94979383",     # Risultati A (MASTER RESULTS)
                "B": "2cbf48c9-aad9-8095-bd49-000bf60d6cdf"}     # Risultati B (MASTER MINOR)
MODO = (os.getenv("MODO") or "prova").strip().lower()             # «prova» oppure «scrivi»
MAX_NUOVE = int(os.getenv("MAX_NUOVE") or 100)                    # oltre questo numero di righe nuove uno sport non si scrive
AUTOMATICO = (os.getenv("AUTOMATICO") or "").strip().lower() == "si"   # lancio di ogni giorno, senza nessuno che guarda
AVVISI = {"nuovi": Counter(), "problemi": []}                      # per la notifica: tornei da collegare e cose che non vanno
GIORNI_ATTESA = 2              # un torneo si scrive solo se è finito da almeno 2 giorni
# opzioni di Disciplina scritte in un altro modo in Risultati A o B: si usano solo se il nome giusto non esiste.
# Se un giorno Gualtiero corregge l'opzione in Notion, lo script usa da solo il nome corretto.
VARIANTI = {"3️⃣MixedRelay": "3️⃣Mixed Relay",           # staffetta del triathlon: il nome è diverso in Risultati A
            "Women's 10m Air Rifle": "Women's 10m Air Rilfe",      # refuso presente in Risultati B
            "Women's Laser Radial ILCA 6": "Women's Laser Radial ILCA6"}   # vela: in Risultati A è scritta senza spazio
PRIMI = 8                      # quanti classificati tenere per ogni gara, oltre agli italiani
CASA = "ITA"
RATING = "🏟️ Rating"
PUNTI = "PFM"                  # colonna di testo in cui Gualtiero scrive il punteggio della ginnastica («14.466»)


# ====================================================================== SICUREZZA
DRAW = "Draw"                  # numero di atleti nella categoria (pugilato e lotta)
SCORE = "Score"                # punteggio dei tuffi (numero)
KG = "KG 🏋🏻‍♀️"                 # Totale del sollevamento pesi (numero, solo in Risultati A)
COLONNE_SCRITTE = {"Result", "Evento", "Anno", "Mese", "Disciplina", "Athlete", "Nations", RATING, PUNTI, DRAW, SCORE, KG}


def controllo(metodo, percorso, corpo=None):
    """Prende il posto del controllo di athletes2.py. Passano le letture e, solo con MODO=scrivi,
    la creazione di righe in Risultati A e B con le colonne previste. Tutto il resto si ferma."""
    if metodo == "GET" or (metodo == "POST" and re.fullmatch(r"data_sources/[0-9a-f-]+/query(\?.*)?", percorso)):
        return
    if (MODO == "scrivi" and metodo == "POST" and percorso == "pages"
            and set(corpo) == {"parent", "properties"}
            and corpo["parent"].get("data_source_id") in DS_RISULTATI.values()
            and set(corpo["properties"]) <= COLONNE_SCRITTE):
        return
    raise PermissionError(f"SCRITTURA BLOCCATA: {metodo} {percorso}. Il ponte può solo aggiungere righe a Risultati A e B.")


A.controlla_scrittura = controllo


# ====================================================================== PIAZZAMENTI
# Ogni funzione restituisce (riga, lato, Result) per i primi 8 e per gli italiani
def da_tenere(posto, noc, primi=PRIMI):
    return posto <= primi or A.pulisci_noc(noc) == CASA


def da_classifica(righe, primi=PRIMI):
    """Sport a classifica: la colonna Posizione è già il piazzamento finale."""
    return [(r, 1, str(int(r["Posizione"]))) for r in righe if r["Posizione"] and da_tenere(r["Posizione"], r["NOC"], primi)]


def da_fasi(righe):
    """Pentathlon: prima i finalisti, poi gli eliminati in semifinale e in qualificazione, in ordine di punti.

    Ricostruisce il piazzamento generale: ai Mondiali 2026 dà gli stessi posti scritti a mano (8 italiani su 8)."""
    livello = {"Finale": 0, "Semifinale": 1, "Qualificazione": 2}
    fuori = []
    for genere in ("Men", "Women"):
        rr = [r for r in righe if r["Gender"] == genere and r["Fase"] in livello and r["Posizione"]]
        if not any(r["Fase"] == "Finale" for r in rr):
            continue                                          # senza la finale la classifica non è completa
        migliore = {}                                         # atleta -> (ordine, riga) della fase più avanzata
        for r in rr:
            liv, punti = livello[r["Fase"]], r["Totale"] or 0
            ordine = (liv, r["Posizione"] if liv == 0 else -punti)
            chi = A.chiave_id(r["ID UIPM"]) or A.chiave_nome(r["Player"])
            if chi not in migliore or ordine < migliore[chi][0]:
                migliore[chi] = (ordine, r)
        ordini = sorted(o for o, _ in migliore.values())
        for ordine, r in migliore.values():
            posto = int(r["Posizione"]) if ordine[0] == 0 else ordini.index(ordine) + 1
            if da_tenere(posto, r["NOC"]):
                fuori.append((r, 1, str(posto)))
    return fuori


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
    turni = {"Round of 16": "R16", "Round of 32": "R32", "Round of 64": "R64", "Round of 128": "R128"}
    for r in righe:                                          # italiani eliminati prima dei quarti
        if r["Turno"] in turni and A.pulisci_noc(r["NOC 2"]) == CASA:
            fuori.append((r, 2, turni[r["Turno"]]))
    return fuori


TURNI_TT = [("Round of 128", "R128"), ("Round of 64", "R64"), ("Round of 32", "R32"), ("Round of 16", "R16"),
            ("Quarter Final", "QF"), ("Semi Final", "SF"), ("Final", "2")]      # turno -> Result di chi perde
QUALIFICAZIONI_TT = {f"Qualifying Round {n}": f"q{n}" for n in range(1, 5)}


# correzione del Rating dei doppi, ricavata dalle gare del 2026 con il Rating a mano (scheda 96 §5); WD va già bene così
FATTORE_DOPPI_TT = {"MD": 0.58, "XD": 0.55}


def correggi_rating_tt(valore, spec, righe):
    """Rating dei doppi del tennistavolo: valore dall'ELO x fattore, arrotondato. WTT Finals e singolari restano uguali."""
    if not valore or righe[0]["Categoria"] == "WTT Finals":
        return valore
    return round(valore * FATTORE_DOPPI_TT.get(spec, 1))


def da_tennistavolo(righe):
    """Tennistavolo: per ogni giocatore o coppia conta l'ultimo turno in cui compare.

    Se in quel turno ha perso, è il suo risultato. Se ha vinto e poi non compare più, manca un incontro nel sito:
    è uscito al turno dopo. I gironi (World Cup, qualificazioni dei Contender) non danno un risultato."""
    ordine = {t: i for i, (t, _) in enumerate(TURNI_TT)}
    ordine.update({t: -10 + i for i, t in enumerate(QUALIFICAZIONI_TT)})        # le qualificazioni vengono prima
    fuori = []
    for spec in sorted({r["Disciplina"] for r in righe}):
        rr = [r for r in righe if r["Disciplina"] == spec and r["Turno"] in ordine]
        if not any(r["Turno"] == "Final" for r in rr):
            continue                                          # senza la finale la gara non è completa
        ultimo = {}                                           # chi -> (ordine del turno, riga, lato)
        for r in rr:
            for lato in (1, 2):
                chi = A.chiave_id(r[f"ID ITTF {lato}"]) or A.chiave_nome(r[f"Player {lato}"])
                if chi not in ultimo or ordine[r["Turno"]] > ultimo[chi][0]:
                    ultimo[chi] = (ordine[r["Turno"]], r, lato)
        pochi = len(spec) == 2 and spec[1] == "D" and "Contender" in (rr[0]["Categoria"] or "")   # doppi: solo 4 coppie
        for turno, r, lato in ultimo.values():
            italiano = CASA in (r[f"NOC {lato}"] or "").split("/")
            if turno < 0:                                     # eliminato in qualificazione: solo italiani, solo negli Smash
                if italiano and lato == 2 and r["Categoria"] == "Smash":
                    fuori.append((r, lato, QUALIFICAZIONI_TT[r["Turno"]]))
                continue
            if r["Turno"] == "Final":
                risultato = "1" if lato == 1 else "2"
            else:
                risultato = TURNI_TT[turno + (1 if lato == 1 else 0)][1]
            if risultato in ("1", "2", "SF") or risultato == "QF" and not pochi or italiano:
                fuori.append((r, lato, risultato))
    return fuori


def da_assalti(righe):
    """Scherma: come il badminton (il vincitore è in Player 1), con le sigle usate da Gualtiero.

    Chi perde nel «Preliminare da 64» resta fuori dai 64: è R128. Nel «Preliminare da 128» è R256."""
    perdente = {"Finale": "2", "Semifinale": "SF", "Quarti di finale": "QF", "Tabellone da 16": "R16",
                "Tabellone da 32": "R32", "Tabellone da 64": "R64", "Tabellone da 128": "R128",
                "Preliminare da 64": "R128", "Preliminare da 128": "R256", "Preliminare da 256": "R512"}
    fuori = []
    for r in righe:
        if r["Turno"] == "Finale":
            fuori.append((r, 1, "1"))
        if r["Turno"] in ("Finale", "Semifinale", "Quarti di finale") or (
                r["Turno"] in perdente and A.pulisci_noc(r["NOC 2"]) == CASA):
            fuori.append((r, 2, perdente[r["Turno"]]))
    return fuori


def individuali_per_edizione(righe):
    """Scherma: tiene le gare individuali e aggiunge al nome del torneo il mese in cui la gara finisce."""
    righe = [r for r in righe if r["Gara"] == "Individuale"]
    gara = lambda r: "|".join((r["ID univoco"] or "").split("|")[:2])          # stagione|competitionId (scheda 26)
    fine = {}
    for r in righe:
        fine[gara(r)] = max(fine.get(gara(r), ""), r["Data"])
    return [dict(r, Torneo=f"{r['Torneo']} · {fine[gara(r)][5:7]}") for r in righe]


def codice_tiro(r):
    """«3280|ARM|F|SHCHNM…» -> «ARM», il codice ISSF della specialità."""
    return ((r["ID univoco"] or "").replace("\\", "").split("|") + [""])[1]


def prepara_tiro(righe):
    """Tiro: nelle squadre miste il nome diventa quello dei due tiratori e il codice si toglie."""
    fuori = []
    for r in righe:
        if codice_tiro(r) not in A.TIRO or codice_tiro(r) == "SKMT":
            continue
        chi = "|".join((r["ID univoco"] or "").replace("\\", "").split("|")[3:])      # tiratore o squadra, uguale nelle due fasi
        r = dict(r, _chi=chi)
        if r["Gender"] == "Mixed":
            r.update(Nome="/".join(x.strip() for x in (r["Membri"] or r["Nome"]).split("/")), **{"ID ISSF": ""})
        fuori.append(r)
    return fuori


def da_tiro(righe):
    """Prima i finalisti, nell'ordine della finale; poi gli altri, nell'ordine della qualificazione."""
    fuori = []
    for codice in sorted({codice_tiro(r) for r in righe}):
        rr = [r for r in righe if codice_tiro(r) == codice and r["Pos"]]
        finale = sorted((r for r in rr if r["Fase"] == "Finale"), key=lambda r: r["Pos"])
        if not finale:
            continue                                          # senza la finale la classifica non è completa
        in_finale = {r["_chi"] for r in finale}
        # nelle righe lette da un PDF le posizioni possono essere doppie: lì vale il punteggio (scheda 60 §3.5)
        altri = sorted((r for r in rr if r["Fase"] == "Qualificazione" and r["_chi"] not in in_finale),
                       key=lambda r: (-(r["Punteggio"] or 0) if "PDF:" in r["_chi"] else 0, r["Pos"]))
        primi = 4 if rr[0]["Gender"] == "Mixed" else PRIMI
        classifica = [(r, int(r["Pos"])) for r in finale] + [(r, i) for i, r in enumerate(altri, len(finale) + 1)]
        fuori += [(r, 1, str(posto)) for r, posto in classifica if da_tenere(posto, r["NOC"], primi)]
    return fuori


def prepara_ginnastica(righe):
    """Ginnastica: solo Senior; squadre e gruppi prendono il nome che hanno in Athletes («ITA MAG Team», «ITA RGI Group»)."""
    righe = [dict(r) for r in righe if r["Fascia"] == "Senior"]
    gare = defaultdict(set)                                   # torneo -> gare FIG che portano lo stesso nome
    for r in righe:
        r["_gara"] = (r["ID univoco"] or "").replace("\\", "").split("|")[1]
        gare[r["Torneo"]].add(r["_gara"])
    for r in righe:
        if len(gare[r["Torneo"]]) > 1:                        # uomini e donne in due gare diverse (Asiatici): due Eventi
            r["Torneo"] += " · uomini" if r["Gender"] == "Men" else " · donne"
        if "Team" in r["Specialità"]:
            nome = r["Ginnasta"] if r["Ginnasta"] != r["NOC"] else r["NOC"]
            r["Ginnasta"] = f"{nome} {r['Specialità']}"
        elif r["Specialità"].startswith("Group"):
            r["Ginnasta"] = f"{r['Ginnasta']} RGI Group"
    return righe


def primi_ritmica(righe):
    """Ritmica: ai Mondiali si tengono i primi 18, negli altri tornei i primi 10 (decisione di Gualtiero, 30/12/2026)."""
    return 18 if righe[0]["Livello"] == "Campionati del Mondo" else 10


def punti_ginnastica(r):
    """Il punteggio della finale; per chi non ci è arrivato, quello della qualificazione. Sempre 3 decimali."""
    p = r["Finale punti"] if r["Finale punti"] is not None else r["Qualificazione punti"]
    return f"{p:.3f}" if p else ""


# nome della prova nell'agente (e in Athletes) -> nome in Risultati A e B; le altre prove si chiamano allo stesso modo
GINNASTICA = {"Men's All-Around": "Men's All Around", "Women's All-Around": "Women's All Around",
              "Men's Still Rings": "Men's Rings", "Women's Beam": "Women's Balance Beam"}

# ---- canottaggio
TURNI = {"Time Trial": 1, "Heat": 1, "Preliminary Race": 1, "Repechage": 2, "Last 16": 3, "Quarterfinal": 4, "Semifinal": 5}   # le finali valgono 6
BARCHE = {"M4-": "Men's Four", "M8+": "Men's Eight", "W4-": "Women's Four", "W8+": "Women's Eight", "M4x": "M4x", "W4x": "W4x"}
BEACH = {"Men's Solo (CM1x)": "Men's Solo", "Women's Solo (CW1x)": "Women's Solo",
         "Mixed Double Sculls (Mix2x)": "Mixed Double Sculls (CX2x)"}     # nome in Athletes -> nome in Risultati A


def prepara_canottaggio(quale):
    """Tiene «Rowing» oppure «Rowing Coastal»; quattro, quattro di coppia e otto usano le pagine «ITA M4x», «ITA Men's Eight»."""
    def prepara(righe):
        fuori = []
        for r in righe:
            if r["Disciplina"] == quale:
                sigla = re.search(r"\(([^)]*)\)", r["Specialità"])[1]
                nome = f"{r['NOC']} {BARCHE[sigla]}" if sigla in BARCHE else "/".join(x.strip() for x in (r["Equipaggio"] or "").split("/"))
                fuori.append(dict(r, Equipaggio=nome, _barca=sigla in BARCHE))
        return fuori
    return prepara


def primi_canottaggio(righe):
    """Mondiali: i primi 12 (finali A e B); altri tornei: i 6 della finale A. È come li inserisce Gualtiero."""
    return 12 if righe[0]["Livello"] == "Campionati del Mondo" else 6


def da_canottaggio(righe):
    """Il piazzamento finale è già nell'agente ed è uguale su tutte le righe della barca."""
    fuori, viste, primi = [], set(), primi_canottaggio(righe)
    for r in sorted((r for r in righe if r["Piazzamento finale"]), key=lambda r: r["Piazzamento finale"]):
        barca = (r["Specialità"], r["NOC"] if r["_barca"] else r["Barca"])      # due «quattro» dello stesso paese: vale il migliore
        if barca not in viste:
            viste.add(barca)
            if da_tenere(r["Piazzamento finale"], r["NOC"], primi):
                fuori.append((r, 1, str(int(r["Piazzamento finale"]))))
    return fuori


def da_beach_sprint(righe):
    """Beach sprint: 1-4 dalle finali; chi esce prima prende il turno: QF, R16. Chi si ferma alle prove a tempo non si inserisce."""
    ultime = {}                                               # barca -> riga del turno più avanzato
    for r in righe:
        chiave, grado = (r["Specialità"], r["Barca"]), TURNI.get(r["Turno"], 6)
        if chiave not in ultime or grado > ultime[chiave][0]:
            ultime[chiave] = (grado, r)
    fuori = []
    for grado, r in ultime.values():
        esito = {3: "R16", 4: "QF"}.get(grado) or (str(int(r["Piazzamento finale"])) if r["Piazzamento finale"] and grado >= 5 else "")
        if esito and da_tenere(numero(esito), r["NOC"]):
            fuori.append((r, 1, esito))
    return fuori


# ---- surf
def copia_codici(righe, nome, codice):
    """Alcune fonti non danno il codice federale: se la stessa persona (nome + NOC) lo ha in altre righe, si copia."""
    chi, codici = (lambda r: (A.chiave_nome(r[nome]), r["NOC"])), defaultdict(set)
    for r in righe:
        if A.chiave_id(r[codice]):
            codici[chi(r)].add(r[codice])
    unico = lambda r: next(iter(codici[chi(r)])) if len(codici.get(chi(r), ())) == 1 else ""
    return [r if A.chiave_id(r[codice]) else dict(r, **{codice: unico(r)}) for r in righe]


def da_surf(righe):
    """Surf: conta l'ultimo turno raggiunto. Il posto è 1 + quanti surfisti sono andati più avanti.

    Tappe WSL: 1, 2, SF, QF, R16, R32, R64. Mondiali ISA: il posto in cifre; chi esce nello stesso turno
    di ripescaggio con la stessa posizione nella heat è a pari merito."""
    fuori = []
    for genere in ("Men", "Women"):
        rr = [r for r in righe if r["Gender"] == genere]
        if not any(r["Turno"] == "Final" for r in rr):
            continue                                          # senza la finale la classifica non è completa
        isa = rr[0]["Circuito"] == "ISA"
        ultime = {}                                           # surfista -> riga del turno più avanzato
        for r in rr:
            chi = A.chiave_id(r["ID WSL"]) or (A.chiave_nome(r["Surfista"]), r["NOC"])
            if chi not in ultime or r["Ordine turno"] > ultime[chi]["Ordine turno"]:
                ultime[chi] = r
        # ordine: turno più avanzato; la posizione nella heat conta solo in finale e ai Mondiali ISA
        ordine = {chi: (-r["Ordine turno"], (r["Posizione"] or 99) if isa or r["Turno"] == "Final" else 0) for chi, r in ultime.items()}
        tutti = sorted(ordine.values())
        for chi, r in ultime.items():
            posto = tutti.index(ordine[chi]) + 1
            esito = str(posto) if isa or posto <= 2 else next(
                t for limite, t in ((4, "SF"), (8, "QF"), (16, "R16"), (32, "R32"), (64, "R64"), (999, "R128")) if posto <= limite)
            if da_tenere(posto, r["NOC"]):
                fuori.append((r, 1, esito))
    return fuori


# ---- equitazione
RITIRI = {"EL": "EL", "RT": "RET", "RET": "RET", "WD": "WD", "DNS": "DNS", "DSQ": "DSQ"}     # sigle usate da Gualtiero
CAMPIONATI = ("Campionati del Mondo", "Campionati Europei")


def giri(r):
    """Penalità dei giri di una prova di salto dal Dettaglio: «4 · 1 / (0 + 1) · = 5» -> [4, 1]. None = eliminato o ritirato."""
    fuori = []
    for pezzo in ((r or {}).get("Dettaglio") or "").split("·"):
        pezzo = pezzo.strip()
        if pezzo.startswith("="):
            break
        if pezzo:
            m = re.match(r"\d+(?:\.\d+)?", pezzo)
            fuori.append(float(m[0]) if m else None)
    return fuori


def generale_salto(righe):
    """Campionati di salto: la classifica individuale somma le penalità di tre gare, che l'agente ha separate.

    Sta davanti chi ha fatto più giri (la finale ne ha due, il secondo solo per i migliori 12); a parità di giri,
    la somma delle penalità; chi non ha finito l'ultimo giro va in fondo al suo gruppo."""
    gare = [{A.chiave_id(r["ID FEI"]) or r["Cavaliere"]: r for r in righe if f"{n} Competition" in r["Prova"]} for n in ("First", "Second", "Third")]
    if not all(gare):
        return []                                             # manca una gara: la classifica non è completa
    ordine = {}
    for chi, prima in gare[0].items():
        m = re.search(r"\d+(?:\.\d+)?", prima["Punteggio"] or "")   # prima gara: tempo già convertito in penalità
        if prima["Stato"] or not m:
            continue
        fatti = giri(gare[1].get(chi)) + giri(gare[2].get(chi))
        ordine[chi] = (-len(fatti), None in fatti, round(float(m[0]) + sum(x or 0 for x in fatti), 2))
    tutti = sorted(ordine.values())
    return [dict(gare[0][chi], Posizione=tutti.index(o) + 1, Stato="") for chi, o in ordine.items()]


def prepara_equitazione(righe):
    """Tiene solo le gare che Gualtiero inserisce: campionati, Finale di Coppa del Mondo, Rolex Grand Slam e completo a 5 stelle.

    Dressage: ai campionati il Grand Prix Special, e il Freestyle come torneo a parte («… · Freestyle»); in Finale il Freestyle."""
    righe, fuori, salto = copia_codici(righe, "Cavaliere", "ID FEI"), [], defaultdict(list)
    for r in righe:
        prova, livello, disc = r["Prova"] or "", r["Livello"], r["Disciplina"]
        if r["Tipo"] == "Squadra":
            if livello in CAMPIONATI:
                fuori.append(dict(r, Cavaliere=f"{r['NOC']} {disc} Team"))
        elif livello in ("Rolex Grand Slam", "CCI5*-L") or livello in CAMPIONATI and disc == "Eventing":
            fuori.append(r)
        elif livello in CAMPIONATI and disc == "Dressage" and re.search("Special|Freestyle", prova):
            fuori.append(dict(r, Torneo=r["Torneo"] + (" · Freestyle" if "Freestyle" in prova else "")))
        elif livello in CAMPIONATI and disc == "Jumping":
            salto[r["Torneo"]].append(r)
        elif livello == "Finale Coppa del Mondo" and ("Freestyle" in prova if disc == "Dressage" else "Third Final Competition" in prova):
            fuori.append(r)
    return fuori + [x for rr in salto.values() for x in generale_salto(rr)]


def primi_equitazione(righe):
    """Quanti posti inserisce Gualtiero: campionati 20 squadre (e 15 cavalieri, vedi sotto), Rolex Grand Slam 12, altri 8."""
    return {"Campionati del Mondo": 20, "Campionati Europei": 20, "Rolex Grand Slam": 12}.get(righe[0]["Livello"], 8)


def da_equitazione(righe):
    """Classifica: di un cavaliere con due cavalli vale il migliore. Gli italiani ritirati o eliminati solo nei campionati."""
    fuori, visti = [], set()
    for r in sorted(righe, key=lambda r: r["Posizione"] or 9999):
        chi = (r["Disciplina"], r["Tipo"], r["Cavaliere"], r["NOC"])
        if chi in visti:
            continue
        limite = 15 if r["Livello"] in CAMPIONATI and r["Tipo"] != "Squadra" else primi_equitazione(righe)
        if r["Posizione"] and da_tenere(r["Posizione"], r["NOC"], limite):
            fuori.append((r, 1, str(int(r["Posizione"]))))
        elif not r["Posizione"] and r["Livello"] in CAMPIONATI and A.pulisci_noc(r["NOC"]) == CASA and r["Stato"] in RITIRI:
            fuori.append((r, 1, RITIRI[r["Stato"]]))
        visti.add(chi)
    return fuori


# ---- pugilato
PESI = {f"Men's {k}kg" for k in ("50", "55", "60", "65", "70", "80", "90", "+90")} | {
    f"Women's {k}kg" for k in ("48", "51", "54", "57", "60", "65", "70", "75")}          # le 16 categorie che Gualtiero inserisce

# Nome scritto dall'agente -> nome della pagina in Athletes, quando sono troppo diversi per riconoscerli da soli.
# Tutti confermati dalle righe a mano del 2026: stessa gara, stessa categoria, stesso risultato.
SOPRANNOMI = {"ANNABERDIYEV Rustem": "Rustem ANNABERDIYEW",      # pesi: stesso posto e stesso Totale a mano
              "ABOKAHLA Karim Ibrahim Ibrahim Aly": "Karim Ibrahim Ali ABOKAHLA", "VIKINGSSON SJOEBLOM Joen Carl Erik": "Joen VIKINGSSON SJOBLOM",
              "IZAGUIRRE INSAUSTI Ion": "Ion IZAGIRRE",      # strada: stesso posto nella riga a mano
              "BURLAKOVA Iana": "Yana BURLAKOVA", "SAVEKIN Ilia": "Ilya SAVEKIN", "TAMME Veronika": "Veronika JABORNIKOVA",      # pista: stessi posti a mano
              "MAY Bella": "Isabell MAY",      # BMX Racing: stessi posti nelle righe a mano
              "Daubas/Aye, C.": "Rèmi BASSEREAU/Aye CALVIN", "Savvy/Newberry": "Savannah CORY/Devon NEWBERRY",      # beach volley: stessi posti nelle righe a mano
              "Ana Patrícia/Duda": "Eduarda SANTOS/Ana Patricia RAMOS", "Chouikh/Genevieve-Gardoque": "Elouan CHOUIKH/Joadel GARDOQUE",
              "GONZALEZ Jhanka": "Jhancarlos GONZALEZ", "MIDLER Alexander": "Alex MIDLER", "JEANGAGLIARDI Julian": "Julian AGLIARDI",      # skateboarding
              "CIRILO DUBOY Yarisleidis": "Yarisleidis CIRILO DUBOYS", "YARCHEVSKA Viktoria": "Viktoriia YARCHEVSKA",      # canoa sprint
              "GDULOVA Martina": "Martina SATKOVA",      # canoa slalom: stessi posti nelle righe a mano
              "Josh OFORI": "Joshua OFORI", "Ikhriiar NISHONOV": "Ikhtiiar NISHONOV", "Bayram NURMUHAMMEDOV": "Bayramdurdy NURMUHAMMEDOV",
              "Nyousha NAKHJIRI": "Nyousha NAKHUJIRI", "Gustiniano MINA": "Giustiniano MINA", "Melanie MARTINEZ": "Melani MARTINEZ",
              "Keylor Dariel GARCIA RODRIGUEZ": "Keylor Daniel GARCIA RODRIGUEZ", "Parmida KHOSHKHABAR OGHANI": "Parmida KOSHKHABAR",
              "Dimeji SHITTU": "Oladimeji SHITTU", "GREENTREE": "Emma Sue GREENTREE", "Juci CERQUEIRA": "Jucielen CERQUEIRA ROMEU",
              "Maryelis BURGUILLOS": "Maryelis YRIZA", "Leonie MUELLER": "Leonie Ayisha MULLER", "Davide FIOREFIORE": "Davide FIORE",
              "KATHERINE JESSICA BERA KATHERINE": "Katherina Jessica BERA", "Katherine Jessica Bera Cabral": "Katherina Jessica BERA",
              "KATHERINE JESSICA BERA": "Katherina Jessica BERA",
              "AIDAROVA Kristina / KUZINA Elizaveta": "Elizaveta KUZINA/Kristina ILINYKH"}      # tuffi: stessa coppia, stesso posto e punteggio a mano
SOPRANNOMI = {A.chiave_nome(k): v for k, v in SOPRANNOMI.items()}


def prepara_pugilato(righe):
    """Toglie le categorie che non servono e conta i pugili di ogni categoria (colonna Draw)."""
    pugili = defaultdict(set)
    for r in righe:
        for n in (1, 2):
            pugili[r["Torneo"], r["Categoria"]].add((A.chiave_nome(r[f"Player {n}"]), r[f"NOC {n}"]))
    return [dict(r, _draw=len(pugili[r["Torneo"], r["Categoria"]])) for r in righe if r["Categoria"] in PESI]


def primi_pugilato(righe):
    """Giochi regionali (Livello «Giochi continentali» senza Asia): Gualtiero inserisce solo le 4 medaglie. Altrove i primi 8."""
    return 4 if re.search("centroamericani|sudamericani|Mediterraneo", righe[0]["Torneo"]) else 8


def da_pugilato(righe):
    """Il vincitore è sempre Player 1. Chi perde prende il turno in cui esce: 2, SF, QF, R16, R32, R64."""
    perdente = {"Finale": "2", "Semifinale": "SF", "Quarti di finale": "QF", "Tabellone da 16": "R16",
                "Tabellone da 32": "R32", "Tabellone da 64": "R64", "Tabellone da 128": "R128"}
    complete, primi, fuori = {r["Categoria"] for r in righe if r["Turno"] == "Finale"}, primi_pugilato(righe), []
    for r in righe:
        if r["Categoria"] not in complete or r["Turno"] not in perdente:
            continue                                          # senza la finale la categoria non è completa
        if r["Turno"] == "Finale":
            fuori.append((r, 1, "1"))
        if da_tenere(numero(perdente[r["Turno"]]), r["NOC 2"], primi):
            fuori.append((r, 2, perdente[r["Turno"]]))
    return fuori


# ---------------------------------------------------------------------- tennis
def da_tennis(righe):
    """Il vincitore è sempre Player 1. Chi perde prende il turno in cui esce: 2, SF, QF, R16, R32, R64, R128."""
    perdente = {"Finale": "2", "Semifinale": "SF", "Quarti di finale": "QF", "Tabellone da 16": "R16",
                "Tabellone da 32": "R32", "Tabellone da 64": "R64", "Tabellone da 128": "R128"}
    righe, fuori = [r for r in righe if r["Fase"] == "Tabellone principale"], []
    if not any(r["Turno"] == "Finale" for r in righe):
        return fuori                                          # senza la finale il torneo non è completo
    for r in righe:
        if r["Turno"] not in perdente:
            continue                                          # gironi delle Finals e gare a squadre: nessun piazzamento
        if r["Turno"] == "Finale":
            fuori.append((r, 1, "1"))
        if da_tenere(numero(perdente[r["Turno"]]), r["NOC 2"]):
            fuori.append((r, 2, perdente[r["Turno"]]))
    return fuori


# ---------------------------------------------------------------------- triathlon
STAFFETTA = " · Staffetta mista"


def prepara_triathlon(righe):
    """La staffetta diventa un torneo a parte e le squadre prendono il nome che hanno in Athletes («Team ITA»)."""
    fuori = []
    for r in righe:
        if r["Disciplina"] == "Staffetta mista":
            if r["Stato"] == "NC":
                continue                                      # seconde squadre, fuori classifica
            r = dict(r, Torneo=r["Torneo"] + STAFFETTA, Atleta=f"Team {A.pulisci_noc(r['NOC'])}")
        fuori.append(r)
    return fuori


def da_triathlon(righe):
    fuori = []
    for r in righe:
        if r["Disciplina"] == "Staffetta mista":
            fuori.append((r, 1, str(int(r["Posizione"])) if r["Posizione"] else r["Stato"] or ""))
        elif r["Posizione"] and da_tenere(r["Posizione"], r["NOC"]):
            fuori.append((r, 1, str(int(r["Posizione"]))))
    return [x for x in fuori if x[2]]


class EloTriathlon:
    """ELO del triathlon individuale, calcolato dalle righe dell'agente. Ogni atleta «batte» chi arriva dietro di lui.

    Regole della scheda 79 §9: partenza 1500; variazione = K x coefficiente / (N - 1) x somma (risultato - atteso); x 1,5 nelle
    prime 3 gare; i doppiati (LAP) contano come ultimi a pari merito; ritirati, squalificati e non partiti non contano."""
    K = 96
    COEFFICIENTI = {"Giochi Olimpici": 1.4, "Finale WTCS": 1.3, "WTCS": 1.1, "Coppa del Mondo": 0.9,
                    "Campionati continentali": 0.85, "Giochi multisport": 0.8}

    def __init__(self, righe):
        gare = defaultdict(list)
        for r in righe:
            if r["Disciplina"] == "Individuale" and r["Data"]:
                gare[r["Gender"], r["Data"], r["Torneo"], r["Livello"]].append(r)
        self.prima, elo, quante = {}, defaultdict(dict), Counter()     # prima: (torneo, genere) -> ELO alla vigilia
        for (genere, _, torneo, livello), rr in sorted(gare.items(), key=lambda x: x[0][:3]):
            valori = elo[genere]
            self.prima[torneo, genere] = dict(valori)
            arrivi = [(int(r["Posizione"]), r["Codice WT"]) for r in rr if r["Posizione"]]
            arrivi += [(9999, r["Codice WT"]) for r in rr if r["Stato"] == "LAP"]
            if len(arrivi) < 2:
                continue
            adesso = {c: valori.get(c, 1500) for _, c in arrivi}
            for posto, c in arrivi:
                somma = sum((1 if posto < altro else 0.5 if posto == altro else 0) - 1 / (1 + 10 ** ((adesso[o] - adesso[c]) / 400))
                            for altro, o in arrivi if o != c)
                peso = self.COEFFICIENTI.get(livello, 1) * (1.5 if quante[genere, c] < 3 else 1)
                valori[c] = adesso[c] + self.K * peso * somma / (len(arrivi) - 1)
            quante.update((genere, c) for _, c in arrivi)

    def rating_gare(self, righe):
        """Rating di ogni genere in un torneo: la somma dei punti degli 8 partecipanti messi meglio in classifica."""
        fuori = {}
        for genere in {r["Gender"] for r in righe if r["Disciplina"] == "Individuale"}:
            rr = [r for r in righe if r["Gender"] == genere and r["Stato"] != "DNS"]
            classifica = sorted(self.prima[rr[0]["Torneo"], genere].items(), key=lambda x: -x[1])
            partecipanti = {r["Codice WT"] for r in rr}
            posti = [i for i, (c, _) in enumerate(classifica, 1) if c in partecipanti]
            fuori[genere] = rating(posti) if len(posti) >= 8 else None
        return fuori


# ---------------------------------------------------------------------- canoa slalom
def primi_slalom(righe):
    r = righe[0]
    if r["Livello"] in ("Campionati del Mondo", "Campionati continentali"):
        return 16
    return 12 if "FINAL" in r["Torneo"].upper() else PRIMI


def da_slalom(righe):
    """Una riga per atleta e specialità: il Piazzamento finale è lo stesso in tutte le righe dei suoi turni."""
    primi, viste, fuori = primi_slalom(righe), set(), []
    for r in righe:
        chi = (r["Gender"], r["Specialità"], A.chiave_nome(r["Atleta"]), r["NOC"])
        if chi in viste or not r["Piazzamento finale"]:
            continue
        viste.add(chi)
        if da_tenere(r["Piazzamento finale"], r["NOC"], primi if r["Specialità"] == "Kayak Cross" else min(primi, 12)):
            fuori.append((r, 1, str(int(r["Piazzamento finale"]))))
    return fuori


# ---------------------------------------------------------------------- canoa sprint
def prepara_sprint(righe):
    """K4: la pagina è quella della nazione («ITA Men's K4 500»); coppie senza spazi attorno alla barra."""
    fuori = []
    for r in righe:
        nome = "/".join(x.strip() for x in (r["Equipaggio"] or "").split("/"))
        fuori.append(dict(r, _barca=nome, Equipaggio=f"{r['NOC']} {r['Specialità']}" if " K4 " in r["Specialità"] else nome))
    return fuori


def primi_sprint(righe):
    return 4 if "ASIAN CHAMPIONSHIPS" in righe[0]["Torneo"].upper() else 9


def da_sprint(righe):
    fuori, viste, primi = [], set(), primi_sprint(righe)
    for r in sorted((r for r in righe if r["Piazzamento finale"]), key=lambda r: (r["Piazzamento finale"], r["_barca"])):
        chi = (r["Specialità"], r["NOC"], r["Equipaggio"])            # K4: due barche della stessa nazione = una pagina, vale la migliore
        if chi not in viste:
            viste.add(chi)
            if da_tenere(r["Piazzamento finale"], r["NOC"], primi):
                fuori.append((r, 1, str(int(r["Piazzamento finale"]))))
    return fuori


# ---------------------------------------------------------------------- skateboarding
def primi_skate(righe):
    """Street League: primi 10 in ogni tappa. Altri tornei: 8."""
    return 10 if righe[0]["Livello"] == "Street League" else PRIMI


def da_skate(righe):
    """Una riga per skater: la Posizione della classifica finale."""
    primi = primi_skate(righe)
    return [(r, 1, str(int(r["Posizione"]))) for r in righe if r["Posizione"] and da_tenere(r["Posizione"], r["NOC"], primi)]


# ---------------------------------------------------------------------- beach volley
SIGLE_BEACH = {5: "QF", 9: "R16", 17: "R32"}     # gli altri posti restano numeri


def prepara_beach(righe):
    """Il VIS dà lo stesso nome a ogni edizione («BPT Elite Gstaad»): si aggiunge l'anno, altrimenti il 2027 finirebbe nell'Evento del 2026."""
    return [dict(r, Torneo=f"{' '.join(r['Torneo'].split())} · {r['Data'][:4]}") for r in righe]


def da_beach(righe):
    """Il piazzamento finale è nell'incontro che lo decide: quello del vincitore solo nelle due finali, quello di chi perde quando esce."""
    righe = [r for r in righe if r["Fase"] != "Qualificazione"]
    complete, viste, fuori = {r["Gender"] for r in righe if r["Turno"] == "Finale"}, set(), []
    for r in righe:
        for lato, colonna in ((1, "Piazzamento vincitore"), (2, "Piazzamento sconfitto")):
            posto = int(r[colonna] or 0)
            chi = (r["Gender"], posto, chiave_coppia_beach(r, lato))
            if not posto or r["Gender"] not in complete or chi in viste or not da_tenere(posto, r[f"NOC {lato}"]):
                continue
            viste.add(chi)
            girone = (r["Turno"] or "").startswith("Girone")
            fuori.append((r, lato, str(posto) if girone else SIGLE_BEACH.get(posto, str(posto))))
    return fuori


def chiave_coppia_beach(r, lato):
    """I due codici VIS dei giocatori, in ordine fisso; se mancano, i nomi."""
    return "/".join(sorted((r[f"ID VIS {lato}"] or r[f"Coppia {lato}"]).split(",")))


# ---------------------------------------------------------------------- BMX Racing
def primi_bmx(righe):
    return 20 if righe[0]["Livello"] == "Campionati del Mondo" else PRIMI


def da_bmx(righe):
    """Classifica finale. Un posto vuoto tra i primi 8 è di chi non ha finito la finale: lo si riconosce dai punti UCI, più alti di
    quelli del primo escluso (Coppa del Mondo: 7° = 202, 8° = 174, 9° = 165). Gli altri DNF, caduti nei turni prima, hanno meno punti."""
    primi, fuori = primi_bmx(righe), []
    for genere in ("Men", "Women"):
        rr = [r for r in righe if r["Gender"] == genere]
        posti = {int(r["Posizione"]): r for r in rr if r["Posizione"]}
        if 1 not in posti:
            continue                                          # senza un vincitore la classifica non è completa
        fuori += [(r, 1, str(int(r["Posizione"]))) for r in rr if r["Posizione"] and da_tenere(r["Posizione"], r["NOC"], primi)]
        esclusi = [p for p in posti if p > 8]
        vuoti = [p for p in range(1, 9) if p not in posti]
        if esclusi and vuoti:
            soglia = posti[min(esclusi)]["Punti UCI"] or 0
            caduti = sorted((r for r in rr if r["Stato"] and (r["Punti UCI"] or 0) > soglia), key=lambda r: -r["Punti UCI"])
            if len(caduti) == len(vuoti):                     # se i conti non tornano non si indovina
                fuori += [(r, 1, str(p)) for p, r in zip(vuoti, caduti)]
    return fuori


# ---------------------------------------------------------------------- mountain bike
def primi_mtb(righe):
    livello = righe[0]["Livello"]
    return 20 if livello == "Campionati del Mondo" else 10 if livello == "Campionati continentali" else PRIMI


def da_mtb(righe):
    """Classifica finale; a Mondiali ed Europei anche gli italiani ritirati, con la sigla DNF come nelle righe a mano."""
    fuori = da_classifica(righe, primi_mtb(righe))
    if righe[0]["Livello"] in ("Campionati del Mondo", "Campionati continentali"):
        fuori += [(r, 1, "DNF") for r in righe if not r["Posizione"] and r["Stato"] == "DNF" and A.pulisci_noc(r["NOC"]) == CASA]
    return fuori


# ---------------------------------------------------------------------- ciclismo su pista
PISTA = {f"{g} {s}" for g in ("Men's", "Women's") for s in ("Sprint", "Keirin", "Omnium", "Madison", "Team Sprint", "Team Pursuit")}


def prepara_pista(righe):
    """Squadre con il nome della pagina («ITA Men's Team Pursuit»), Madison con i nomi della coppia («KLUGE Roger/AUGENSTEIN Moritz»)."""
    fuori = []
    for r in righe:
        if r["Specialità"].startswith("Team"):
            if "Commonwealth" in r["Torneo"] or "(" in r["Corridore"]:      # «Australia (2)» = seconda squadra
                continue
            r = dict(r, Corridore=f"{r['NOC']} {A.G[r['Gender']]} {r['Specialità']}")
        elif r["Specialità"] == "Madison":
            r = dict(r, Corridore="/".join(x.strip() for x in (r["Componenti"] or "").split("/")) or r["Corridore"])
        fuori.append(r)
    return fuori


def primi_pista(righe):
    return 10 if righe[0]["Livello"] in ("Campionati del Mondo", "Campionati continentali") else PRIMI


# ---------------------------------------------------------------------- ciclismo su strada
def prepara_strada(righe):
    """Solo gara in linea e cronometro. La crono di un giro porta la tappa nel nome del torneo: in Notion ogni crono ha il suo Evento."""
    return [dict(r, Torneo=f"{r['Torneo']} · {r['Tappa']}" if r["Tappa"] else r["Torneo"])
            for r in righe if r["Specialità"] in ("Road Race", "Time Trial")]


def oltre_strada(r):
    """Italiani oltre i primi: si scrivono solo a Mondiali ed Europei (in Risultati A); nelle classiche si contano soltanto."""
    return "A" if r["Livello"] in ("Campionati del Mondo", "Campionati continentali") else "nessuno"


# ---------------------------------------------------------------------- sollevamento pesi
# categoria della gara -> Disciplina di Risultati A: le categorie valide fino a metà 2026 e quelle nuove (70, 95, 49, 57) usano la stessa opzione
CATEGORIE_PESI = {
    "Men 60kg": "Men's -60kg IWF", "Men 65kg": "Men's -65kg", "Men 70kg": "Men's -71kg IWF", "Men 71kg": "Men's -71kg IWF",
    "Men 75kg": "Men's 75kg IWF", "Men 79kg": "Men's -79kg IWF", "Men 85kg": "Men's 85kg IWF", "Men 88kg": "Men's 88kg IWF",
    "Men 94kg": "🔴Men's 94kg", "Men 95kg": "🔴Men's 94kg", "Men 110kg": "Men's 110kg", "Men +110kg": "Men's +110kg",
    "Women 48kg": "Women's -48kg IWF", "Women 49kg": "Women's -48kg IWF", "Women 53kg": "Women's -53kg IWF",
    "Women 57kg": "Women's -58kg IWF", "Women 58kg": "Women's -58kg IWF", "Women 61kg": "Women's 61kg", "Women 63kg": "Women's -63kg IWF",
    "Women 69kg": "Women's -69kg", "Women 77kg": "Women's 77kg", "Women 86kg": "Women's 86kg", "Women +86kg": "Women's +86kg"}
PESI_LA28 = {"Men 65kg", "Men 75kg", "Men 85kg", "Men 95kg", "Men 110kg", "Men +110kg",
             "Women 53kg", "Women 61kg", "Women 69kg", "Women 77kg", "Women 86kg", "Women +86kg"}
# A parità di Totale la fonte non dice chi è davanti: qui i posti dei libri ufficiali (Doha, Batumi) e, per Ningbo, della riga a mano.
# Per un pari Totale che non è in questa tabella il ponte non scrive: lo segnala DA CONTROLLARE.
POSTI_UFFICIALI = {
    ("IWF Qualifier I 2026", "BURUN Muhammed Emin"): 8, ("IWF Qualifier I 2026", "RAINIBOGI Taniela Tuisuva"): 9,
    ("IWF Qualifier I 2026", "LIADI Taiwo"): 10, ("IWF Qualifier I 2026", "KUZMINOVA Varvara"): 11,
    ("IWF Qualifier I 2026", "NGAKE Madias Dodo Nzesso"): 8, ("IWF Qualifier I 2026", "DAJOMES BARRERA Neisi Patricia"): 9,
    ("European Championships 2026", "KOSTADINOVA Boyana Todorova"): 3, ("European Championships 2026", "KILIC Ezgi"): 4,
    ("European Championships 2026", "STRZYKALA Mara"): 7, ("European Championships 2026", "ARVA Cintia Andrea"): 8,
    ("European Championships 2026", "MALAKMADZE Archil"): 5, ("European Championships 2026", "LIKHARAD Vadzim"): 6,
    ("2026 IWF World Championships", "IBANEZ Emily"): 5, ("2026 IWF World Championships", "MATIAS MARCIAL Fransheska Mari"): 6}
RATING_PESI = {"Campionati continentali": 350, "Mondiali Junior": 300}      # come nelle righe a mano


def prepara_pesi(righe):
    """I Mondiali Junior diventano un livello a parte: hanno un altro Rating e meno posti."""
    quanti, fuori = Counter((r["Torneo"], r["Categoria"], r["Totale"]) for r in righe if r["Totale"]), []
    for r in righe:
        posto = POSTI_UFFICIALI.get((r["Torneo"], r["Atleta"]))
        r = dict(r, _pari=not posto and bool(r["Totale"]) and quanti[r["Torneo"], r["Categoria"], r["Totale"]] > 1)
        if posto:
            r["Posizione"] = posto
        if r["Fascia"] == "Junior" and r["Livello"] == "Campionati del Mondo":
            r["Livello"] = "Mondiali Junior"
        fuori.append(r)
    return fuori


def primi_pesi(righe):
    r = righe[0]
    if r["Livello"] == "Campionati del Mondo":
        return 5
    return PRIMI if r["Livello"] == "Qualificazione olimpica" or "European" in r["Torneo"] else 3


def da_pesi(righe):
    """Classifica del Totale. Gli italiani senza un Totale valido prendono «NM» (no mark), come nelle righe a mano del Qualifier."""
    primi, fuori = primi_pesi(righe), []
    for r in righe:
        limite = 3 if r["Livello"] == "Qualificazione olimpica" and r["Categoria"] not in PESI_LA28 else primi
        if r["Posizione"]:
            if da_tenere(r["Posizione"], r["NOC"], limite):
                fuori.append((r, 1, str(int(r["Posizione"]))))
        elif A.pulisci_noc(r["NOC"]) == CASA:
            fuori.append((r, 1, "NM"))
    return fuori


def uguale_pesi(a, b):
    """Chi non ha un Totale a mano è «NM», «-» oppure vuoto."""
    return (b or "").strip() in ("NM", "-", "") if a == "NM" else stesso_risultato(a, b)


# ---------------------------------------------------------------------- squash
TURNI_SQUASH = {"Final": 0, "Semi Final": 1, "Quarter Final": 2}


def da_squash(righe):
    """Ultimo turno raggiunto. I primi turni si contano a ritroso dai quarti: l'ultimo prima dei quarti è l'R16, quello prima l'R32."""
    fuori = []
    for genere in ("Men", "Women"):
        rr = [r for r in righe if r["Gender"] == genere]
        finale = [r for r in rr if r["Turno"] == "Final"]
        lato_vince = A.lato_squash(finale[0]) if len(finale) == 1 else 0
        if not lato_vince:
            continue                                          # finale non ancora giocata, o vincitore non chiaro
        primi_turni = sorted({r["Turno"] for r in rr if r["Turno"] not in TURNI_SQUASH}, reverse=True)      # Round 3, Round 2, Round 1
        ordine = dict(TURNI_SQUASH, **{t: 3 + i for i, t in enumerate(primi_turni)})
        visti = set()
        for r in sorted(rr, key=lambda r: ordine[r["Turno"]]):
            for lato in (1, 2):
                chi = (A.chiave_nome(r[f"Player {lato}"]), r[f"NOC {lato}"])
                if chi in visti or not chi[0]:
                    continue
                visti.add(chi)
                livello = ordine[r["Turno"]]
                esito = ("1" if lato == lato_vince else "2") if livello == 0 else ("SF", "QF", "R16", "R32", "R64")[livello - 1]
                if livello <= 2 or A.pulisci_noc(r[f"NOC {lato}"]) == CASA:
                    fuori.append((r, lato, esito))
    return fuori


# ---------------------------------------------------------------------- lotta
# Le 18 categorie olimpiche; le altre 12 in Notion hanno 🔴 davanti
LOTTA_OLIMPICA = {f"Men's {k}kg FS" for k in (57, 65, 74, 86, 97, 125)} | {f"Men's {k}kg GR" for k in (60, 67, 77, 87, 97, 130)} | {
    f"Women's {k}kg WW" for k in (50, 53, 57, 62, 68, 76)}
# Punti di classifica UWW per tipo di vittoria: (a chi vince, a chi perde)
PUNTI_UWW = {"VFA": (5, 0), "VFO": (5, 0), "VIN": (5, 0), "DSQ": (5, 0), "VCA": (5, 0), "2DSQ": (0, 0),
             "VSU": (4, 0), "VSU1": (4, 1), "VPO": (3, 0), "VPO1": (3, 1)}


def categoria_lotta(r):
    """«Freestyle» + «57 kg» -> «Men's 57kg FS»; le categorie non olimpiche prendono il 🔴."""
    d = f"{A.G[r['Gender']]} {r['Categoria'].replace(' ', '')} {A.STILI[r['Stile']]}"
    return d if d in LOTTA_OLIMPICA else "🔴" + d


def chi_lotta(r, lato):
    """Il lottatore: il codice UWW (due indiani possono avere lo stesso nome), altrimenti il nome."""
    return r[f"ID UWW {lato}"] or r[f"Player {lato}"]


def prepara_lotta(righe):
    """UWW ripete ogni anno lo stesso nome («Senior World Championships»): si aggiunge l'anno.
    Conta anche i lottatori della categoria (Draw) e toglie gli incontri doppi."""
    viste, buone, lottatori = set(), [], defaultdict(set)
    for r in sorted(righe, key=lambda r: r["ID Univoco"] or ""):       # ordine fisso: a parità completa di punti il posto non cambia da un lancio all'altro
        if r["ID Univoco"] and r["ID Univoco"] in viste:
            continue
        viste.add(r["ID Univoco"])
        r = dict(r, Torneo=f"{' '.join(r['Torneo'].split())} · {r['Data'][:4]}", _disc=categoria_lotta(r),
                 _lato=1 if r["Vincitore"] == r["Player 1"] else 2 if r["Vincitore"] == r["Player 2"] else 0)
        buone.append(r)
        lottatori[r["Torneo"], r["_disc"]] |= {chi_lotta(r, 1), chi_lotta(r, 2)}
    return [dict(r, _draw=len(lottatori[r["Torneo"], r["_disc"]])) for r in buone]


def bilancio_lotta(incontri):
    """Per ogni lottatore: vittorie e i criteri UWW, dal più importante (punti di classifica, schienate, superiorità, punti fatti, punti subiti)."""
    conto = defaultdict(lambda: [0, 0, 0, 0, 0, 0])
    for r in incontri:
        m = re.search(r"(?:(\d+)-(\d+))?\s*\((\w+)\)", r["Score"] or "")
        fatti, tipo = ((int(m[1] or 0), int(m[2] or 0)), m[3]) if m else ((0, 0), "")
        vince, perde = PUNTI_UWW.get(tipo, (3, 1))
        for lato in (1, 2):
            c, ha_vinto = conto[chi_lotta(r, lato)], r["_lato"] == lato
            c[0] += ha_vinto
            c[1] += vince if ha_vinto else perde
            c[2] += ha_vinto and tipo == "VFA"
            c[3] += ha_vinto and tipo.startswith("VSU")
            c[4] += fatti[lato - 1]
            c[5] -= fatti[2 - lato]                           # con il segno meno: chi subisce meno sta davanti
    return conto


def classifica_lotta(incontri):
    """{lottatore: posto} di una categoria, oppure {} se non è finita.

    Tabellone: 1 e 2 dalla finale, 3 e 5 dalle due finali per il bronzo (3 e 4 se la finale è una sola), poi tutti gli
    altri in ordine di punti di classifica. Girone unico: vittorie; a parità tra due lo scontro diretto, poi gli stessi criteri."""
    conto, posti = bilancio_lotta(incontri), {}
    premi = {"Final 1-2": (1, 2), "Gold": (1, 2), "Final 3-5": (3, 5), "Final 3-4": (3, 4)}
    for r in incontri:
        if r["Turno"] in premi and r["_lato"]:
            for lato in (1, 2):
                posti[chi_lotta(r, lato)] = premi[r["Turno"]][0 if lato == r["_lato"] else 1]
    if 1 in posti.values():
        resto = sorted((c for c in conto if c not in posti), key=lambda c: conto[c][1:], reverse=True)
        return posti | {c: len(posti) + i for i, c in enumerate(resto, 1)}
    n = len(conto)
    if not all(re.fullmatch(r"Round \d+", r["Turno"] or "") for r in incontri) or len(incontri) < n * (n - 1) // 2:
        return {}                                             # manca la finale, o il girone non è completo
    ordine = sorted(conto, key=lambda c: conto[c], reverse=True)
    pari = Counter(conto[c][0] for c in conto)
    for i in range(n - 1):
        a, b = ordine[i], ordine[i + 1]
        if conto[a][0] == conto[b][0] and pari[conto[a][0]] == 2 and any(
                {chi_lotta(r, 1), chi_lotta(r, 2)} == {a, b} and r["_lato"] and chi_lotta(r, r["_lato"]) == b for r in incontri):
            ordine[i], ordine[i + 1] = b, a
    return {c: i for i, c in enumerate(ordine, 1)}


def primi_lotta(righe):
    """Quanti classificati inserisce Gualtiero: 8 ai Mondiali, 4 ai Panamericani e ai Giochi (solo medaglie), altrimenti 6."""
    if righe[0]["Tipo Torneo"] in ("Mondiali", "Olimpiadi"):
        return 8
    return 4 if re.search("Pan-American|Asian Games", righe[0]["Torneo"]) else 6


def da_lotta(righe):
    """Una riga per lottatore: i primi della categoria e tutti gli italiani, con il posto in cifre."""
    gare, primi, fuori = defaultdict(list), primi_lotta(righe), []
    for r in righe:
        gare[r["_disc"]].append(r)
    for incontri in gare.values():
        posti = classifica_lotta(incontri)
        dove = {chi_lotta(r, lato): (r, lato) for r in incontri for lato in (1, 2)}
        for c, posto in sorted(posti.items(), key=lambda x: x[1]):
            r, lato = dove[c]
            if da_tenere(posto, r[f"NOC {lato}"], primi):
                fuori.append((r, lato, str(posto)))
    return fuori


# ---------------------------------------------------------------------- tuffi
def primi_tuffi(righe):
    """12 finalisti nelle gare individuali di Europei e Mondiali, altrimenti 8."""
    return 12 if re.search("European Aquatics|World Aquatics Championships", righe[0]["Torneo"]) else 8


def da_tuffi(righe):
    """Posizione dell'agente. Nel sincro si tengono sempre i primi 8."""
    primi, fuori = primi_tuffi(righe), []
    for r in sorted((r for r in righe if r["Posizione"]), key=lambda r: r["Posizione"]):
        if da_tenere(int(r["Posizione"]), r["NOC"], 8 if r["Specialità"].startswith("Synch") else primi):
            fuori.append((r, 1, str(int(r["Posizione"]))))
    return fuori


def punteggio_tuffi(r):
    """Punteggio dell'ultima fase disputata, come lo scrive Gualtiero in Score."""
    return next((r[c] for c in ("Finale punti", "Semifinale punti", "Preliminari punti") if r[c]), "")


def parti_nome(persona):
    """«CELAYA HERNANDEZ Juan Manuel» -> ({CELAYA, HERNANDEZ}, {JUAN, MANUEL}); il cognome è in maiuscolo. Via iniziali, particelle e note («3x WC»)."""
    parole = [p for p in re.sub(r"\d+x WC", "", persona).split()]
    pulisci = lambda pp: {k for p in pp for k in A.chiave_nome(re.sub("[-'’]", " ", p)).split() if len(k) > 1 and k not in PARTICELLE}
    return pulisci(p for p in parole if p.isupper()), pulisci(p for p in parole if not p.isupper())


def stesso_tuffatore(a, b):
    """Il nome proprio di uno è contenuto nell'altro e i cognomi hanno una parola in comune, o differiscono per un refuso.
    Se il cognome è uguale basta un nome lungo quasi uguale (Viktoriia / Viktoria); Lia e Mia CUEVA restano diverse."""
    (ca, na), (cb, nb) = parti_nome(a), parti_nome(b)
    if not (na and nb and ca and cb):
        return False
    if not (na <= nb or nb <= na):
        x, y = " ".join(sorted(na)), " ".join(sorted(nb))
        return bool(ca & cb) and min(len(x), len(y)) >= 5 and SequenceMatcher(None, x, y).ratio() >= 0.8
    return bool(ca & cb) or SequenceMatcher(None, " ".join(sorted(ca)), " ".join(sorted(cb))).ratio() >= 0.85


def stessi_tuffatori(a, b):
    """Singoli oppure coppie del sincro, in qualunque ordine."""
    a, b = [[p.strip() for p in x.split("/")] for x in (a, b)]
    if len(a) != len(b):
        return False
    return all(stesso_tuffatore(x, y) for x, y in zip(a, b)) or len(a) == 2 and all(stesso_tuffatore(x, y) for x, y in zip(a, b[::-1]))


GARE_ARCO = {"Recurve Men": "Men's Individual Recurve", "Recurve Women": "Women's Individual Recurve",     # Categoria -> A e B
             "Recurve Men Team": "Men's Recurve Team", "Recurve Women Team": "Women's Recurve Team",
             "Recurve Mixed Team": "Recurve Mixed Team", "Compound Mixed Team": "Compound Mixed Team"}
SQUADRE_ARCO = {"Recurve Men Team": "Men's Recurve", "Recurve Women Team": "Women's Recurve", "Recurve Mixed Team": "Recurve Mixed"}
TURNI_ARCO = {"Tabellone da 96": "R128", "Tabellone da 128": "R128", "Tabellone da 64": "R64", "Tabellone da 48": "R64",
              "Tabellone da 32": "R32", "Tabellone da 24": "R32", "Tabellone da 16": "R16", "Quarti di finale": "QF",
              "Semifinale": "SF", "Finale 3° posto": "4", "Finale": "2"}      # turno -> Result di chi perde, dal primo all'ultimo


def prepara_arco(righe):
    """Solo le gare di LA28; squadre con il nome della pagina («ITA Men's Recurve»), misto compound con i nomi della coppia."""
    fuori = []
    for r in righe:
        if r["Categoria"] not in GARE_ARCO:
            continue
        for n in (1, 2):
            if r["Categoria"] in SQUADRE_ARCO:
                r[f"Player {n}"], r[f"ID WA {n}"] = f"{r[f'NOC {n}']} {SQUADRE_ARCO[r['Categoria']]}", ""
            elif r["Categoria"] == "Compound Mixed Team":
                r[f"Player {n}"], r[f"ID WA {n}"] = r[f"Componenti {n}"] or r[f"Player {n}"], ""
        fuori.append(r)
    return fuori


def primi_arco(righe):
    return 4 if righe[0]["Livello"] == "Giochi multisport" and "Asian" not in righe[0]["Torneo"] else PRIMI


def media_volee(r):
    """(media dei punti per volée di chi ha perso, True se ha perso allo shoot-off): «57-55 · 53-53» -> (54, False).
    A pari media sta davanti chi ha perso allo shoot-off."""
    punti = [int(v.split("-")[1]) for v in (r["Set"] or "").split(" · ") if re.fullmatch(r"\d+-\d+", v)]
    return (sum(punti) / len(punti) if punti else 0, bool(r["Shoot-off"]))


def da_arco(righe):
    """Tiro con l'arco: conta l'ultimo turno in cui compare l'arciere o la squadra."""
    ordine, fuori = list(TURNI_ARCO), []
    for categoria in GARE_ARCO:
        rr = [r for r in righe if r["Categoria"] == categoria and r["Turno"] in ordine]
        if not any(r["Turno"] == "Finale" for r in rr):
            continue                                          # senza la finale la gara non è completa
        ultimo = {}                                           # chi -> (ordine del turno, riga, lato)
        for r in rr:
            for lato in (1, 2):
                chi = r[f"ID WA {lato}"] or (r[f"Player {lato}"], r[f"NOC {lato}"])
                if chi not in ultimo or ordine.index(r["Turno"]) > ultimo[chi][0]:
                    ultimo[chi] = (ordine.index(r["Turno"]), r, lato)
        livello = rr[0]["Livello"]
        numeri = livello == "Finale Coppa del Mondo" or livello == "Coppa del Mondo" and "Team" in categoria
        quarti = [media_volee(r) for _, r, lato in ultimo.values() if r["Turno"] == "Quarti di finale" and lato == 2]
        for turno, r, lato in ultimo.values():
            if r["Turno"] in ("Finale", "Finale 3° posto"):
                risultato = str(int(TURNI_ARCO[r["Turno"]]) - (1 if lato == 1 else 0))
            elif lato == 1:
                continue                                      # ha vinto ma non compare più: incontro mancante, si guarda a mano
            else:
                risultato = TURNI_ARCO[r["Turno"]]
            if risultato == "QF" and numeri:
                risultato = str(5 + sum(m > media_volee(r) for m in quarti))
            if da_tenere(numero(risultato), r[f"NOC {lato}"], primi_arco(righe)):
                fuori.append((r, lato, risultato))
    return fuori


def prepara_arrampicata(righe):
    """Una riga per atleta e gara (l'agente ne ha una per turno); fuori chi non ha un piazzamento e le gare senza finale."""
    gare = defaultdict(list)
    for r in righe:
        if r["Piazzamento"]:
            gare[r["Torneo"], r["Disciplina"], r["Gender"]].append(r)
    fuori = []
    for rr in gare.values():
        # Boulder e Lead hanno il turno «Finale»; nello Speed la finale è scritta nel Dettaglio delle Eliminatorie
        if not any(r["Turno"] == "Finale" or "Finale " in (r["Dettaglio"] or "") for r in rr):
            continue
        viste = set()
        for r in rr:
            chi = r["ID WC"] or (r["Player"], r["NOC"])
            if chi not in viste:
                viste.add(chi)
                r = dict(r)
                r["ID WC 1"], r["ID WC 2"] = f"{r['Gender'][0]}|{A.chiave_nome(r['Player'])}|{r['NOC']}", ""   # per l'ELO: il suo file non ha i codici
                fuori.append(r)
    return fuori


def da_arrampicata(righe):
    return [(r, 1, str(int(r["Piazzamento"]))) for r in righe if da_tenere(int(r["Piazzamento"]), r["NOC"])]


def uguale_arrampicata(agente, mano):
    """«QF» a mano = dal 5° all'8° posto, «R16» = dal 9° al 16°."""
    fascia = {"QF": (5, 8), "R16": (9, 16)}.get((mano or "").strip())
    return fascia[0] <= int(agente) <= fascia[1] if fascia else stesso_risultato(agente, mano)


TURNI_JUDO = {"Round 1": "R32", "Round of 128": "R128", "Round of 64": "R64", "Round of 32": "R32", "Round of 16": "R16",
              "Quarter-Final": "7", "Repechage": "7", "Semi-Final": "5", "Bronze": "5", "Final": "2"}   # turno -> Result di chi perde, in ordine
DOPO_JUDO = {"Round of 128": "R64", "Round of 64": "R32", "Round of 32": "R16", "Round 1": "R16", "Round of 16": "7",
             "Quarter-Final": "5", "Repechage": "5", "Semi-Final": "2", "Bronze": "3", "Final": "1"}    # ha vinto e non compare più


def primi_judo(righe):
    tipo, torneo = righe[0]["Tipo Torneo"], righe[0]["Torneo"]
    if tipo in ("Olimpiadi", "Mondiali") or torneo.startswith("European Senior"):
        return 7
    if tipo in ("Grand Slam", "World Masters", "Grand Prix"):
        return 5
    return 3 if "Asian" in torneo else 2


def da_judo(righe):
    """Judo: conta l'ultimo turno in cui compare il judoka; una categoria senza semifinali non è completa e non si prepara."""
    ordine, gare, fuori = list(TURNI_JUDO), defaultdict(list), []
    for r in righe:
        if r["Turno"] in ordine:
            gare[r["Gender"], r["Categoria"]].append(r)
    for rr in gare.values():
        if not any(r["Turno"] in ("Semi-Final", "Final") for r in rr):
            continue
        ultimo = {}                                           # chi -> (ordine del turno, riga, lato)
        for r in rr:
            for lato in (1, 2):
                chi = r[f"ID IJF {lato}"] or (r[f"Player {lato}"], r[f"NOC {lato}"])
                turno = ordine.index(r["Turno"])
                if chi not in ultimo or turno > ultimo[chi][0]:
                    ultimo[chi] = (turno, r, lato)
                elif turno == ultimo[chi][0] and r["Winner"] != r[f"Player {lato}"]:
                    ultimo[chi] = (turno, r, lato)            # due ripescaggi di fila: chi ne perde uno è fuori
        for turno, r, lato in ultimo.values():
            vinto = r["Winner"] == r[f"Player {lato}"]
            risultato = (DOPO_JUDO if vinto else TURNI_JUDO)[r["Turno"]]
            if da_tenere(numero(risultato), r[f"NOC {lato}"], primi_judo(righe)):
                fuori.append((r, lato, risultato))
    return fuori


TURNI_TKD = {"Tabellone da 128": "R128", "Tabellone da 64": "R64", "Tabellone da 32": "R32", "Tabellone da 16": "R16",
             "Quarti di finale": "QF", "Semifinale": "3", "Finale 3° posto": "4", "Finale": "2"}      # turno -> Result di chi perde, in ordine
DOPO_TKD = {"Tabellone da 128": "R64", "Tabellone da 64": "R32", "Tabellone da 32": "R16", "Tabellone da 16": "QF",
            "Quarti di finale": "3", "Semifinale": "2", "Finale 3° posto": "3", "Finale": "1"}        # ha vinto e non compare più
QUANTI_TKD = {"1": 1, "2": 1, "3": 2, "4": 1, "QF": 4, "R16": 8, "R32": 16, "R64": 32, "R128": 64}


def prepara_taekwondo(righe):
    """Copia l'«ID WT» nelle gare in cui manca (Open), da un'altra gara o dal file dell'ELO: stesso nome e stesso NOC."""
    codici, file_elo = defaultdict(set), CARTELLA / "taekwondo-performance.json"
    if file_elo.exists():
        for a in json.loads(file_elo.read_text(encoding="utf-8"))["atleti"]:
            if a["id"]:
                codici[A.chiave_nome(a["n"]), a["c"]].add(a["id"])
    for r in righe:
        for n in (1, 2):
            if r[f"ID WT {n}"]:
                codici[A.chiave_nome(r[f"Player {n}"]), r[f"NOC {n}"]].add(r[f"ID WT {n}"])
    fuori = []
    for r in righe:
        r = dict(r)
        for n in (1, 2):
            trovati = codici.get((A.chiave_nome(r[f"Player {n}"]), r[f"NOC {n}"]), ())
            if not r[f"ID WT {n}"] and len(trovati) == 1:
                r[f"ID WT {n}"] = next(iter(trovati))
        fuori.append(r)
    return fuori


def disciplina_tkd(r):
    """«Men -58kg» -> «Men's -58kg»; la -57 kg donne ha «TAE» perché esiste anche nel judo; le 8 olimpiche usano +87 e +73."""
    d = {"Men +80kg": "Men +87kg", "Women +67kg": "Women +73kg"}.get(r["Categoria"], r["Categoria"])
    d = re.sub(r"^(Men|Women) ", r"\1's ", d)
    return d + " TAE" if d == "Women's -57kg" else d


def primi_taekwondo(righe):
    livello, torneo = righe[0]["Livello"], righe[0]["Torneo"]
    if livello in ("Giochi Olimpici", "Campionati del Mondo", "Grand Prix", "Grand Prix Final", "Grand Slam") or "European" in torneo:
        return 8
    return 2 if "Central American" in torneo else 3


def da_taekwondo(righe):
    ordine, gare, fuori = list(TURNI_TKD), defaultdict(list), []
    for r in righe:
        if r["Turno"] in ordine:
            gare[r["Categoria"]].append(r)
    for rr in gare.values():
        if not any(r["Turno"] == "Finale" for r in rr):
            continue                                          # senza la finale la categoria non è completa
        # il sito WT a volte elenca lo stesso incontro due volte, con un nome scritto più corto («KAREEM» e «ABDUL KAREEM»): vale il più lungo
        visti, puliti = set(), []
        for r in sorted(rr, key=lambda r: -len(r["Player 1"] + r["Player 2"])):
            lati = {(r["Turno"], lato, A.chiave_nome(r[f"Player {lato}"]), r[f"NOC {lato}"]) for lato in (1, 2)}
            if not lati & visti:
                puliti.append(r)
                visti |= lati
        rr = puliti
        ultimo = {}                                           # chi -> (ordine del turno, riga, lato)
        for r in rr:
            for lato in (1, 2):
                chi = (A.chiave_nome(r[f"Player {lato}"]), r[f"NOC {lato}"])
                turno = ordine.index(r["Turno"])
                if chi not in ultimo or turno > ultimo[chi][0] or turno == ultimo[chi][0] and lato == 2:
                    ultimo[chi] = (turno, r, lato)
        quanti = dict(QUANTI_TKD, **({"3": 1} if any(r["Turno"] == "Finale 3° posto" for r in rr) else {}))
        conta = Counter()
        # prima gli sconfitti, poi chi ha vinto e non compare più: a volte è la stessa persona scritta in due modi, e il posto è già pieno
        for turno, r, lato in sorted(ultimo.values(), key=lambda x: x[2] == 1 and x[1]["Turno"] not in ("Finale", "Finale 3° posto")):
            risultato = (DOPO_TKD if lato == 1 else TURNI_TKD)[r["Turno"]]
            if conta[risultato] >= quanti[risultato]:
                continue
            conta[risultato] += 1
            if da_tenere(numero(risultato), r[f"NOC {lato}"], primi_taekwondo(righe)):
                fuori.append((r, lato, risultato))
    return fuori


ITALIANI_VELA = 25             # vela: gli italiani si scrivono solo se arrivano nei primi 25


def prepara_vela(righe):
    """Vela: toglie le barche mai partite e mette nome e codice dell'equipaggio nelle colonne del timoniere."""
    fuori = []
    for r in righe:
        if (r["Note"] or "").startswith("mai partita") or not r["Posizione"]:
            continue
        ids = [(r[c] or "").strip().upper() for c in ("ID WS 1", "ID WS 2")]
        ids = ["" if re.fullmatch(r"[A-Z]{3}\d+", x) else x for x in ids]          # «AUS81» è un numero velico, non un codice
        if r["Prodiere"]:
            r["Timoniere"] = f"{r['Timoniere']}/{r['Prodiere']}"
            r["ID WS 1"] = "/".join(ids) if all(ids) else ""
        else:
            r["ID WS 1"] = ids[0]
        fuori.append(r)
    return fuori


def primi_vela(righe):
    return 10 if righe[0]["Tipo Evento"] in ("Mondiali", "Europei") else PRIMI


def da_vela(righe):
    """Posizione finale; gli italiani solo fino al 25° posto."""
    return [x for x in da_classifica(righe, primi_vela(righe)) if int(x[2]) <= ITALIANI_VELA]


def rating_vela(posti, barche):
    """36 / somma dei posti delle 8 migliori x 300 + barche: con le prime 8 del mondo e 74 barche fa 374."""
    return round(36 / sum(posti) * 300 + barche)


# Rating della scherma: verificato su tutte le gare individuali del 2026 messe a mano (scheda 96)
RATING_SCHERMA = {"Coppa del Mondo": 320, "Grand Prix": 480, "Campionati continentali": 520,
                  "Giochi continentali": 520, "Campionati del Mondo": 650}      # Olimpiadi: da decidere nel 2028


# ====================================================================== GLI SPORT (la parte che cambia)
# «oltre»  = False: gli italiani oltre l'8° posto si contano nel rapporto ma NON si scrivono (scherma: il FEN è
#            una somma, e aggiungere piazzamenti ai soli italiani li farebbe salire rispetto agli altri)
#          = può essere anche una funzione della riga (arrampicata: dipende dalla disciplina)
#          = "A": si scrivono solo in Risultati A, in B si contano soltanto (tiro: è come li inserisce Gualtiero)
# «uguale» = funzione che confronta il posto dell'agente con quello a mano, se non basta il confronto comune (arrampicata)
# «con_rating» = funzione che dice se quella gara ha il Rating (arco: solo individuale); se manca, sempre
# «formula» = formula del Rating, se non è quella comune (vela)
# «spec»   = funzione che dà la specialità nel file ELO, se non è la colonna Disciplina (vela: Classe)
# «primi»  = funzione che dice quanti classificati si tengono in un torneo, se non sono 8 (ritmica: 10, ai Mondiali 18)
# «score»  = funzione che dà il punteggio da scrivere in Score (solo tuffi)
# «draw»   = funzione che dà il numero da scrivere in Draw (pugilato e lotta)
# «correggi» = funzione che corregge il Rating calcolato dall'ELO (solo tennistavolo, doppi)
# «punti»  = funzione che dà il punteggio da scrivere in PFM (solo ginnastica); se manca, PFM non si tocca
# Agenti che athletes2.py non conosce ancora: si leggono e basta, athletes2.py non si tocca.
# ds = data source del database Notion; chi = (colonna del nome, colonna del NOC, colonna del codice, componenti)
AGENTI_IN_PIU = [dict(nome="Skateboarding", ds="443f48c9-aad9-8107-99fa-000b7623fb45", chi=[("Skater", "NOC", None, None)]),
                 dict(nome="Cycling Road", ds="439f48c9-aad9-81be-b15c-000b007ff069", chi=[("Corridore", "NOC", "ID UCI", None)])]

# «agente» = nome nella lista AGENTI di athletes2.py (o in AGENTI_IN_PIU); «disc» = Disciplina come è scritta in Risultati A e B
SPORT = {
    "Pentathlon": dict(agente="Pentathlon", sport="Modern Pentathlon", codice="ID UIPM", rating=None,
                       colonne=["Fase", "Posizione", "Totale"], posti=da_fasi,
                       disc=lambda r: f"{A.G[r['Gender']]} Modern Pentathlon"),
    "Trampoline": dict(agente="Trampoline", sport="Trampoline", codice="ID FIG", rating=None,
                       colonne=["Posizione"], posti=da_classifica,
                       disc=lambda r: f"{A.G[r['Gender']]} Trampoline"),
    "Badminton": dict(agente="Badminton", sport="Badminton", codice="ID BWF", rating="badminton-elo.json",
                      colonne=["Disciplina", "Turno"], posti=da_tabellone,
                      disc=lambda r: "🏸" + A.DOPPI[r["Disciplina"]]),
    "Scherma": dict(agente="Scherma", sport="Fencing", codice="ID FIE", rating=RATING_SCHERMA,
                    colonne=["Arma", "Gara", "Turno", "Livello", "ID univoco"], posti=da_assalti,
                    prepara=individuali_per_edizione, oltre=False,
                    disc=lambda r: f"{A.G[r['Gender']]} Individual {A.ARMI[r['Arma']]}"),
    "Shooting": dict(agente="Shooting", sport="Shooting", codice="ID ISSF", rating=None,
                     colonne=["Fase", "Pos", "Punteggio", "ID univoco"], posti=da_tiro, prepara=prepara_tiro,
                     oltre="A", disc=lambda r: A.TIRO[codice_tiro(r)]),
    "Gym Artistic": dict(agente="Gym Artistic", sport="Gym Artistic", codice="ID FIG", rating=None,
                         colonne=["Posizione", "Specialità", "Fascia", "Finale punti", "Qualificazione punti", "ID univoco"],
                         posti=da_classifica, prepara=prepara_ginnastica, oltre="A", punti=punti_ginnastica,
                         disc=lambda r: GINNASTICA.get(r["Specialità"], r["Specialità"])),
    "Gym Rhythmic": dict(agente="Gym Rhythmic", sport="Gym Rhythmic", codice="ID FIG", rating=None,
                         colonne=["Posizione", "Specialità", "Fascia", "Finale punti", "Qualificazione punti", "ID univoco", "Livello"],
                         posti=lambda righe: da_classifica(righe, primi_ritmica(righe)), primi=primi_ritmica, prepara=prepara_ginnastica, punti=punti_ginnastica,
                         disc=lambda r: r["Specialità"]),
    "Surfing": dict(agente="Surfing", sport="Surfing", codice="ID WSL", rating=None,
                    colonne=["Turno", "Ordine turno", "Posizione", "Circuito"], posti=da_surf, prepara=lambda righe: copia_codici(righe, "Surfista", "ID WSL"),
                    disc=lambda r: f"{r['Gender']}'s Surfing"),
    "Equestrian": dict(agente="Equestrian", sport="Equestrian", codice="ID FEI", rating=None,
                       colonne=["Disciplina", "Tipo", "Prova", "Livello", "Posizione", "Stato", "Punteggio", "Dettaglio"], posti=da_equitazione,
                       primi=primi_equitazione, prepara=prepara_equitazione,
                       disc=lambda r: f"{r['Disciplina']} {'Team' if r['Tipo'] == 'Squadra' else 'Individual'}"),
    "Boxing": dict(agente="Boxing", sport="Boxing", codice=None, rating=None, colonne=["Categoria", "Turno"],
                   posti=da_pugilato, primi=primi_pugilato, prepara=prepara_pugilato, draw=lambda r: r["_draw"],
                   disc=lambda r: r["Categoria"]),
    "Wrestling": dict(agente="Wrestling", sport="Wrestling", codice="ID UWW", rating=None,
                      colonne=["Categoria", "Stile", "Turno", "Vincitore", "Score", "Tipo Torneo", "ID Univoco"],
                      posti=da_lotta, primi=primi_lotta, prepara=prepara_lotta, draw=lambda r: r["_draw"],
                      disc=lambda r: r["_disc"]),
    "Diving": dict(agente="Diving", sport="Diving", codice=None, rating=None,
                   colonne=["Specialità", "Posizione", "Finale punti", "Semifinale punti", "Preliminari punti"],
                   posti=da_tuffi, primi=primi_tuffi, score=punteggio_tuffi,
                   disc=lambda r: f"{A.G[r['Gender']]} {r['Specialità']}", disc_atleti=A.disciplina_tuffi),
    "Tennis Tavolo": dict(agente="Tennis Tavolo", sport="Table Tennis", codice="ID ITTF", rating="tennistavolo-elo.json",
                          colonne=["Disciplina", "Turno", "Categoria", "Tabellone"], posti=da_tennistavolo, oltre="A", correggi=correggi_rating_tt,
                          disc=lambda r: "🏓" + A.DOPPI[r["Disciplina"]]),
    "Vela": dict(agente="Vela", sport="Sailing", codice="ID WS", rating="vela-elo.json",
                 colonne=["Classe", "Prodiere", "ID WS 2", "Posizione", "Note", "Tipo Evento", "Barche in classifica"], prepara=prepara_vela,
                 posti=da_vela, primi=primi_vela, spec=lambda r: r["Classe"], formula=rating_vela,
                 disc=lambda r: r["Classe"]),
    "Archery": dict(agente="Archery", sport="Archery", codice="ID WA", rating="archery-performance.json",
                    colonne=["Categoria", "Turno", "Livello", "Set", "Shoot-off", "Componenti 1", "Componenti 2"], prepara=prepara_arco,
                    posti=da_arco, primi=primi_arco, oltre="A", spec=lambda r: r["Categoria"],
                    con_rating=lambda r: r["Categoria"] in ("Recurve Men", "Recurve Women"),
                    disc=lambda r: GARE_ARCO[r["Categoria"]], disc_atleti=lambda r: A.ARCO[r["Categoria"]]),
    "Sport Climbing": dict(agente="Sport Climbing", sport="Sport Climbing", codice="ID WC", rating="sportclimbing-performance.json",
                           colonne=["Disciplina", "Turno", "Piazzamento", "Dettaglio"], prepara=prepara_arrampicata,
                           posti=da_arrampicata, spec=lambda r: f"{r['Disciplina']} {r['Gender']}", uguale=uguale_arrampicata,
                           oltre=lambda r: True if r["Disciplina"] == "Speed" else "A",
                           disc=lambda r: f"{A.G[r['Gender']]} {r['Disciplina']}"),
    "Judo": dict(agente="Judo", sport="Judo", codice="ID IJF", rating="judo-elo.json",
                 colonne=["Categoria", "Turno", "Winner", "Tipo Torneo"], posti=da_judo, primi=primi_judo,
                 spec=lambda r: f"{r['Gender'][0]} {r['Categoria']}",
                 disc=lambda r: f"{A.G[r['Gender']]} {r['Categoria'].replace(' ', '')}"),
    "Taekwondo": dict(agente="Taekwondo", sport="Taekwondo", codice="ID WT", rating="taekwondo-performance.json",
                      colonne=["Categoria", "Turno", "Livello"], prepara=prepara_taekwondo, posti=da_taekwondo, primi=primi_taekwondo,
                      oltre="A", spec=lambda r: r["Categoria"], disc=disciplina_tkd,
                      senza_codice=lambda r, n: f"{A.chiave_nome(r[f'Player {n}'])}|{r[f'NOC {n}']}"),
    "Tennis ATP": dict(agente="Tennis ATP", sport="Tennis", codice="ID ATP", rating=None, colonne=["Turno", "Fase"],
                       posti=da_tennis, oltre="A", disc=lambda r: "🎾Men's Singles"),
    "Tennis WTA": dict(agente="Tennis WTA", sport="Tennis", codice="ID TML", rating=None, colonne=["Turno", "Fase"],
                       posti=da_tennis, oltre="A", disc=lambda r: "🎾Women's Singles"),
    "Triathlon": dict(agente="Triathlon", sport="Triathlon", codice=None, rating=EloTriathlon,
                      colonne=["Disciplina", "Posizione", "Stato", "Livello", "Codice WT"], prepara=prepara_triathlon, posti=da_triathlon,
                      primi=lambda righe: 99 if righe[0]["Disciplina"] == "Staffetta mista" else PRIMI,
                      oltre=lambda r: True if r["Disciplina"] == "Staffetta mista" else "A", spec=lambda r: r["Gender"],
                      con_rating=lambda r: r["Disciplina"] == "Individuale",
                      disc=lambda r: "3️⃣MixedRelay" if r["Disciplina"] == "Staffetta mista" else f"{A.G[r['Gender']]} Triathlon"),
    "Canoe Slalom": dict(agente="Canoe Slalom", sport="Canoe Slalom", codice=None, rating=None,
                         colonne=["Specialità", "Piazzamento finale", "Livello"], posti=da_slalom, primi=primi_slalom, oltre="A",
                         disc=lambda r: f"{A.G[r['Gender']]} {r['Specialità']}"),
    "Canoe Sprint": dict(agente="Canoe Sprint", sport="Canoe Sprint", codice=None, rating=None,
                         colonne=["Specialità", "Piazzamento finale", "Livello"], prepara=prepara_sprint, posti=da_sprint,
                         primi=primi_sprint, oltre="A", disc=lambda r: r["Specialità"]),
    "Skateboarding": dict(agente="Skateboarding", sport="Skateboarding", codice=None, rating=None,
                          colonne=["Specialità", "Posizione", "Fase raggiunta", "Livello"], posti=da_skate, primi=primi_skate, oltre="A",
                          disc=lambda r: f"{A.G[r['Gender']]} {r['Specialità']}"),
    "Beach Volley": dict(agente="Beach Volley", sport="Beachvolley", codice=None, rating=None,
                         colonne=["Turno", "Fase", "Piazzamento vincitore", "Piazzamento sconfitto"], prepara=prepara_beach, posti=da_beach, oltre="A",
                         disc=lambda r: f"Beach Volley {A.G[r['Gender']]}"),
    "BMX-Race": dict(agente="BMX-Race", sport="Cycling", codice=None, rating=None,
                     colonne=["Posizione", "Stato", "Punti UCI", "Livello"], posti=da_bmx, primi=primi_bmx, oltre="A",
                     disc=lambda r: f"{A.G[r['Gender']]} BMX Race"),
    "BMX Freestyle": dict(agente="BMX Freestyle", sport="Cycling", codice="ID UCI", rating=None, colonne=["Posizione"],
                          posti=da_classifica, oltre="A", disc=lambda r: f"{A.G[r['Gender']]} Freestyle Park"),
    "MTB": dict(agente="MTB", sport="Cycling", codice="ID UCI", rating=None, colonne=["Posizione", "Stato", "Livello"],
                posti=da_mtb, primi=primi_mtb, oltre="A", disc=lambda r: f"{A.G[r['Gender']]} MTB Event"),
    "Cycling Track": dict(agente="Cycling Track", sport="Cycling Track", anche="Cycling", anche_disc=PISTA, codice="ID UCI", rating=None,
                          colonne=["Specialità", "Posizione", "Livello"], prepara=prepara_pista, primi=primi_pista, oltre="A",
                          posti=lambda righe: da_classifica(righe, primi_pista(righe)), disc=lambda r: f"{A.G[r['Gender']]} {r['Specialità']}"),
    "Cycling Road": dict(agente="Cycling Road", sport="Cycling", anche="Cycling Track", anche_disc=PISTA, codice="ID UCI", rating=None,
                         colonne=["Specialità", "Tappa", "Posizione", "Livello"], prepara=prepara_strada, primi=primi_pista, oltre=oltre_strada,
                         posti=lambda righe: da_classifica(righe, primi_pista(righe)), disc=lambda r: f"{A.G[r['Gender']]} {r['Specialità']}"),
    "Weightlifting": dict(agente="Weightlifting", sport="Weightlifting", codice=None, rating=RATING_PESI, con_rating=lambda r: r["Livello"] in RATING_PESI,
                          colonne=["Categoria", "Posizione", "Totale", "Livello", "Fascia"], prepara=prepara_pesi, primi=primi_pesi, posti=da_pesi,
                          uguale=uguale_pesi, kg=lambda r: r["Totale"] or "", oltre="A", disc=lambda r: CATEGORIE_PESI.get(r["Categoria"], r["Categoria"])),
    "Squash": dict(agente="Squash", sport="Squash", codice=None, rating=None, colonne=["Turno", "Score"], posti=da_squash, oltre="A",
                   altri_nomi={"Men's Individual": "Men's Squash", "Women's Individual": "Women's Squash"},
                   disc=lambda r: f"{A.G[r['Gender']]} Squash"),
    "Rowing": dict(agente="Rowing", sport="Rowing", codice=None, rating=None,
                   colonne=["Disciplina", "Specialità", "Turno", "Barca", "Piazzamento finale", "Livello"],
                   posti=da_canottaggio, primi=primi_canottaggio, prepara=prepara_canottaggio("Rowing"), oltre="A",
                   disc=lambda r: r["Specialità"]),
    "Rowing Coastal": dict(agente="Rowing Coastal", sport="Rowing Coastal", anche="Rowing", codice=None, rating=None,
                           colonne=["Disciplina", "Specialità", "Turno", "Barca", "Piazzamento finale", "Livello"],
                           posti=da_beach_sprint, prepara=prepara_canottaggio("Rowing Coastal"),
                           disc=lambda r: BEACH[r["Specialità"]], disc_atleti=lambda r: r["Specialità"]),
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
        if "gare" in dati and "individuali" in dati:                                 # arco: gare e categorie sono numeri d'ordine
            self.inizio = {g[1]: g[3] for g in dati["gare"]}
            self.atleti = [{"spec": dati["categorie"][a["k"]], "id_bwf": a["id"], "storico": [(dati["gare"][g][3], v) for g, v in a["st"]]}
                           for a in dati["atleti"] if a.get("id") and a.get("st") and dati["categorie"][a["k"]] in dati["individuali"]]
            return
        if "pz" in dati:                                                           # arrampicata: una scheda per atleta, con un ELO per disciplina
            self.inizio = {g[0]: g[2] for g in dati["gare"]}
            nomi = {"B": "Boulder", "L": "Lead", "S": "Speed"}
            self.atleti = [{"spec": f"{nomi[d]} {'Men' if a['g'] == 'U' else 'Women'}",
                            "id_bwf": f"{'M' if a['g'] == 'U' else 'W'}|{A.chiave_nome(a['n'])}|{a['c']}",
                            "storico": [(dati["gare"][g][2], v) for g, v in e["st"]]}
                           for a in dati["atleti"] for d, e in a["d"].items()]
            return
        if "incontri" in dati and "olimpiche" in dati:                              # taekwondo: gare e categorie sono numeri d'ordine
            self.inizio = {g[1]: g[3] for g in dati["gare"]}
            self.atleti = [{"spec": dati["categorie"][a["k"]], "id_bwf": a["id"] or f"{A.chiave_nome(a['n'])}|{a['c']}",
                            "alias": f"{A.chiave_nome(a['n'])}|{a['c']}",
                            "storico": [(dati["gare"][g][3], v) for g, v in a["st"]]} for a in dati["atleti"] if a.get("st")]
            # la categoria del file è quella di oggi: chi ne ha cambiata una si conta lo stesso tra i partecipanti (dalla 0.24)
            self.unite = {"Men +80kg": ("Men +80kg", "Men -87kg", "Men +87kg"), "Women +67kg": ("Women +67kg", "Women -73kg", "Women +73kg")}
            return
        if "barche" in dati:                                                       # vela: nomi diversi, stesso contenuto
            self.inizio = {e["nome"]: e["inizio"] for e in dati["eventi"]}
            self.atleti = [dict(b, spec=b["classe"], id_bwf=f"{b['classe']}|{A.chiave_nome(b['nome'])}") for b in dati["barche"]]
            self.regate = {(e["nome"], e["classe"]): e["id"] for e in dati["eventi"]}
            return
        self.inizio = {t["nome"]: t["data"] for t in dati["tornei"].values()}      # torneo -> primo giorno
        self.atleti = dati["atleti"]
        if self.atleti and "id_ijf" in self.atleti[0]:                             # judo: la categoria è quella dell'ultimo incontro
            self.atleti = [{"spec": f"{'M' if a['genere'] == 'U' else 'W'} {a['cat']}", "id_bwf": a["id_ijf"], "storico": a["storico"]}
                           for a in dati["atleti"] if a["id_ijf"]]

    def pagina_della_barca(self, torneo, spec, posto, nome):
        """Vela: la pagina che lo script ELO ha già abbinato alla barca arrivata in quel posto (Matt / Matthew WEARN)."""
        regata, buone = self.regate.get((torneo, spec)), []
        for b in self.atleti:
            if b["spec"] == spec and b["notion"] and any(x[2] == regata and x[3] == posto for x in b["storico"]):
                if SequenceMatcher(None, A.chiave_nome(b["nome"]), A.chiave_nome(nome)).ratio() >= 0.7:
                    buone.append(b["notion"].replace("-", ""))
        return buone[0] if len(buone) == 1 else ""

    def rating_torneo(self, torneo, spec, partecipanti, formula=None, iscritti=0):
        """(Rating, quanti dei partecipanti avevano già un ELO)."""
        giorno = self.inizio.get(torneo)
        if not giorno:
            return None, 0
        valori, unite = [], getattr(self, "unite", None)                           # «unite» c'è solo nel taekwondo
        for a in self.atleti:
            if a["spec"] == spec or unite is not None and (a["spec"] in unite.get(spec, ()) or A.chiave_id(a["id_bwf"]) in partecipanti or a["alias"] in partecipanti):
                prima = [v for data, v, *_ in a["storico"] if data < giorno]      # solo le gare precedenti
                if prima:
                    ident = A.chiave_id(a.get("id_bwf") or a.get("id_ittf"))
                    valori.append((prima[-1], a["alias"] if a.get("alias") in partecipanti else ident))
        valori.sort(reverse=True)
        posti = [i for i, (_, ident) in enumerate(valori, 1) if ident in partecipanti]
        if len(posti) < 8:
            return None, len(posti)                                                # meno di 8: decide Gualtiero
        return (formula(posti[:8], iscritti) if formula else rating(posti)), len(posti)


# ====================================================================== ATLETI
def lettere(chiave):
    """Le persone di una coppia, senza spazi: «KANG Min Hyuk» e «KANG Min-hyuk» danno lo stesso valore."""
    return {"".join(sorted(p.replace(" ", ""))) for p in chiave.split("/")}


def stessa_coppia(a, b):
    """True se le due persone di una coppia corrispondono, anche se in una manca un secondo nome."""
    a, b = [set(p.split()) for p in a.split("/")], [set(p.split()) for p in b.split("/")]
    uguali = lambda x, y: len(x & y) >= 2 and (x <= y or y <= x)
    return len(a) == len(b) == 2 and ((uguali(a[0], b[0]) and uguali(a[1], b[1])) or (uguali(a[0], b[1]) and uguali(a[1], b[0])))


def persone(nome):
    """«HILL Alexander» e «Alex HILL» -> [("HILL", "ALEXANDER")] e [("HILL", "ALEX")]: il cognome è la parte in maiuscolo."""
    fuori = []
    for parte in nome.split("/"):
        parole = parte.split()
        cognome = "".join(p for p in parole if p.isupper() and len(p) > 1)
        dato = next((p for p in parole if not p.isupper()), "")
        fuori.append((A.chiave_nome(cognome), A.chiave_nome(dato)))
    return fuori


def stesso_equipaggio(a, b):
    """Canottaggio: stessi cognomi, almeno una persona identica e l'altra con la stessa iniziale (Alex / Alexander)."""
    a, b = sorted(persone(a)), sorted(persone(b))
    if len(a) != len(b) or any(not x[0] or not x[1] or x[0] != y[0] or x[1][:1] != y[1][:1] for x, y in zip(a, b)):
        return False
    return any(x == y for x, y in zip(a, b))


PARTICELLE = {"DE", "DA", "DO", "DOS", "DAS", "DEL", "LA", "LAS", "LOS", "EL", "AL", "VAN", "VON", "DI"}


def nome_contenuto(a, b):
    """Pugilato: «CAMILA CAMILO» e «Camila Gabriela CAMILO BRAVO». Un nome è contenuto nell'altro e hanno in comune
    almeno due parole vere (non «de», «dos», «al»…), oppure sono scritti con le stesse identiche lettere (MC CONNELL / MCCONNELL)."""
    a, b = ({p for p in A.chiave_nome(re.sub("[-'’]", " ", x)).split() if len(p) > 1} for x in (a, b))
    if sorted("".join(a)) == sorted("".join(b)) or a == b:
        return True
    return (a <= b or b <= a) and len((a & b) - PARTICELLE) >= 2


def stessa_coppia_beach(vis, pagina):
    """Beach volley: il VIS scrive solo il cognome o il nome d'arte, a volte con un'iniziale («Crabb Tr./Budinger»).

    Le due persone devono tornare tutte e due, in qualunque ordine. Di ognuna devono esserci in Athletes TUTTE le parole scritte
    dal VIS: quelle lunghe uguali, le iniziali come inizio di una parola («Tr.» = Trevor, non Taylor)."""
    def parole(persona):
        return [p for p in A.chiave_nome(re.sub("[-'’.,]", " ", persona)).split() if p not in PARTICELLE | {"DAL"}]

    def stessa(a, b):
        parole_a, parole_b = parole(a), parole(b)
        tutto_attaccato = A.chiave_nome(b.replace(" ", ""))

        def intera(p):                                         # «DeBerg» = «DE BERG»
            return p in parole_b or len(p) >= 6 and p in tutto_attaccato

        def trovata(p):
            if len(p) <= 2:
                return any(q.startswith(p) for q in parole_b)
            return intera(p) or any(len(q) == 1 and p.startswith(q) for q in parole_b)      # «HOLTING N» = Hölting Nilsson

        return any(len(p) > 2 and intera(p) for p in parole_a) and all(trovata(p) for p in parole_a)

    a, b = vis.split("/"), pagina.split("/")
    return len(a) == len(b) == 2 and (stessa(a[0], b[0]) and stessa(a[1], b[1]) or stessa(a[0], b[1]) and stessa(a[1], b[0]))


def nazione_pugilato(pagina, noc):
    """Ai Giochi del Commonwealth l'Irlanda del Nord gareggia da sola: in Athletes i suoi pugili sono IRL o GBR."""
    return A.noc_compatibili(pagina, noc) or noc == "NIR" and pagina in ("IRL", "GBR") or noc in ("ENG", "SCO", "WAL") and pagina == "GBR"


def trova_atleta(persona, pagine, sport):
    """(esito, pagina, motivo). Codice federale, poi nome + NOC; nel dubbio NON si sceglie."""
    nome, noc, ident, gara = persona
    if sport["sport"] in ("Boxing", "Diving", "Archery", "Canoe Slalom", "Canoe Sprint", "Skateboarding", "Beachvolley", "Cycling", "Cycling Track", "Weightlifting", "Squash"):
        nome = SOPRANNOMI.get(A.chiave_nome(nome), nome)
    if sport["sport"] == "Diving":                             # una pagina per disciplina: si cerca solo lì
        nella_gara = [p for p in pagine if gara in (p["Disciplina"] or []) and A.noc_compatibili(A.codice_noc(p["NOC"]), noc)
                      and stessi_tuffatori(nome, p["Cognome e Nome"])]
        con_noc = [p for p in nella_gara if A.codice_noc(p["NOC"]) == noc]
        scelte = con_noc or nella_gara                         # prima le pagine con il NOC giusto, poi quelle senza NOC
        if len(scelte) == 1:
            return "trovato", scelte[0], "nome + NOC + disciplina"
        if scelte:
            return "incerto", None, f"{len(scelte)} pagine possibili: " + ", ".join(p["Cognome e Nome"] for p in scelte[:3])
        pagine = [p for p in pagine if gara in (p["Disciplina"] or [])]
    if sport["sport"] == "Beachvolley":                        # una pagina per coppia; prima quelle con il NOC giusto
        coppie = [p for p in pagine if A.noc_compatibili(A.codice_noc(p["NOC"]), noc) and (not p["Disciplina"] or gara in p["Disciplina"])
                  and stessa_coppia_beach(nome, p["Cognome e Nome"])]
        scelte = [p for p in coppie if A.codice_noc(p["NOC"]) == noc] or coppie
        if len(scelte) == 1:
            return "trovato", scelte[0], "coppia: nomi del VIS + NOC"
        if scelte:
            return "incerto", None, f"{len(scelte)} pagine possibili: " + ", ".join(p["Cognome e Nome"] for p in scelte[:3])
        return "da creare", None, "nessuna pagina per questa coppia"
    if noc == "AIN" and nome.startswith("AIN "):               # barca neutrale: l'agente non sa se è BLR o RUS
        return "incerto", None, "barca neutrale: guarda l'equipaggio e scegli tu la pagina BLR o RUS"
    if ident and sport["codice"]:                          # triathlon: il codice non è in Athletes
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
    if len(buoni) > 1 and sport.get("anche") and sport["sport"].startswith("Cycling"):    # stesso atleta in «Cycling» e «Cycling Track»: vale la pagina della gara, con il NOC
        for scelta in (lambda p: gara in (p["Disciplina"] or []), lambda p: A.codice_noc(p["NOC"]) == noc, lambda p: p["Sport"] == sport["sport"]):
            buoni = [p for p in buoni if scelta(p)] or buoni
    if len(buoni) == 1:
        return "trovato", buoni[0], "nome + NOC"
    if buoni:
        return "incerto", None, f"{len(buoni)} pagine con lo stesso nome"
    # coppie: «SKINNER Aeriel Alease» e «Aeriel SKINNER» sono la stessa persona; devono tornare tutti e due i nomi
    if "/" in chiave:
        stesse = [p for p in pagine if "/" in p["Cognome e Nome"] and stessa_coppia(chiave, A.chiave_nome(p["Cognome e Nome"]))
                  and A.noc_compatibili(A.codice_noc(p["NOC"]), noc) and (not p["Disciplina"] or gara in p["Disciplina"])]
        if not stesse and sport["sport"] == "Cycling Track":      # «NILSSON JULIEN» = «NILSSON-JULIEN»
            spazi = lambda t: A.chiave_nome(re.sub("[-'’]", " ", t))
            stesse = [p for p in pagine if "/" in p["Cognome e Nome"] and stessa_coppia(spazi(nome), spazi(p["Cognome e Nome"]))
                      and A.noc_compatibili(A.codice_noc(p["NOC"]), noc) and (not p["Disciplina"] or gara in p["Disciplina"])]
        if len(stesse) == 1:
            return "trovato", stesse[0], "coppia: nomi + NOC"
    if sport["sport"].startswith("Rowing") or sport["sport"] == "Canoe Sprint" and "/" in nome:
        stesse = [p for p in pagine if A.noc_compatibili(A.codice_noc(p["NOC"]), noc) and gara in (p["Disciplina"] or [])
                  and stesso_equipaggio(nome, p["Cognome e Nome"])]
        if len(stesse) == 1:
            return "trovato", stesse[0], "equipaggio: cognomi + NOC"
    if sport["sport"] in ("Boxing", "Taekwondo", "Canoe Slalom", "Skateboarding", "Cycling", "Weightlifting", "Squash") or sport["sport"] in ("Archery", "Canoe Sprint", "Cycling Track") and "/" not in nome and " K4 " not in nome:
        stesse = [p for p in pagine if nazione_pugilato(A.codice_noc(p["NOC"]), noc) and nome_contenuto(nome, p["Cognome e Nome"])
                  and (not p["Disciplina"] or any(re.search(rf"\b{genere}\b", d) for d in p["Disciplina"]))]
        if len(stesse) == 1:
            return "trovato", stesse[0], "nome contenuto + NOC"
        if stesse:
            return "incerto", None, f"{len(stesse)} pagine possibili: " + ", ".join(p["Cognome e Nome"] for p in stesse[:3])
    # seconda possibilità: un nome contenuto nell'altro. Si segnala soltanto, non si abbina
    parole = set(chiave.replace("/", " ").split())
    coppia = "/" in chiave                                     # coppie: basta un giocatore uguale; singoli: 2 parole
    senza_noc = sport["sport"] == "Weightlifting" and not noc  # nei pesi la fonte non dà la nazione
    simili = [p for p in pagine if (A.codice_noc(p["NOC"]) == noc or senza_noc) and ("/" in p["Cognome e Nome"]) == coppia
              and (not coppia or not p["Disciplina"] or gara in p["Disciplina"])
              and (len(parole & set(A.chiave_nome(p["Cognome e Nome"]).replace("/", " ").split())) >= 2
                   or coppia and lettere(chiave) & lettere(A.chiave_nome(p["Cognome e Nome"])))]
    if not simili and not coppia:                              # una lettera di differenza: BLADTSEVA / BLADTCEVA
        simili = [p for p in pagine if (A.codice_noc(p["NOC"]) == noc or senza_noc) and "/" not in p["Cognome e Nome"]
                  and SequenceMatcher(None, chiave, A.chiave_nome(p["Cognome e Nome"])).ratio() >= 0.88]
    if uguali or simili:
        return "incerto", None, "somiglia a " + ", ".join(p["Cognome e Nome"] for p in (uguali + simili)[:3])
    return "da creare", None, "nessuna pagina in Athletes"


# ====================================================================== CONFRONTO
def stesso_risultato(a, b):
    """Stesso posto (QF = 5); per EL, RET, WD deve essere uguale la sigla."""
    return numero(a) == numero(b) and (numero(a) is not None or (a or "").strip() == (b or "").strip())


def numero(risultato):
    """SF e 3 sono lo stesso piazzamento, QF e 5 pure: come nelle formule di Notion."""
    t = (risultato or "").strip()
    t = {"SF": "3", "QF": "5", "R16": "9", "R32": "17", "R64": "33", "R128": "65", "R256": "129", "R512": "257"}.get(t, t)
    return int(t) if t.isdigit() else None


def anno_sbagliato(riga, anno):
    """True se la riga porta un Anno che non può essere giusto per il suo Evento.

    «2026🏸BWF» con Anno 2025: sbagliato. «India Open 750» con Anno 2025: giusto, è l'edizione prima."""
    if riga["Anno"] == anno:
        return False
    return str(anno) in riga["Evento"] or not riga["Anno"] or not 2020 <= riga["Anno"] <= 2035


def leggi_eventi():
    """ponte_eventi.csv: sport;torneo;evento;db;modo (l'ultima si può omettere). Righe con # = commenti; evento «-» = torneo da non inserire."""
    testo = (CARTELLA / "ponte_eventi.csv").read_text(encoding="utf-8-sig").splitlines()
    righe = csv.DictReader([r for r in testo if r.strip() and not r.startswith("#")], delimiter=";")
    return {(r["sport"], r["torneo"]): (r["evento"], r["db"], (r["modo"] or "").strip() == "confronta") for r in righe}


def lavora(nome, sport, eventi, anno, athletes, manuali, discipline):
    """Tutto il lavoro di uno sport. Restituisce le righe preparate e quelle presenti solo a mano."""
    agente = next(a for a in A.AGENTI + AGENTI_IN_PIU if a["nome"] == sport["agente"])
    colonne = {c for voce in agente["chi"] for c in voce if c} | set(sport["colonne"]) | {"Torneo", "Data"} | (set() if agente.get("senza_genere") else {"Gender"})
    col_torneo, col_data = agente.get("torneo", "Torneo"), agente.get("data", "Data")      # vela: «Evento» e «Data fine»
    colonne = colonne - {"Torneo", "Data"} | {col_torneo, col_data}
    righe = A.leggi(agente["ds"], sorted(colonne), f"Agente {nome}")
    for r in righe:
        r["Torneo"], r["Data"] = r[col_torneo], r[col_data]
    calcolata = sport["rating"](righe) if isinstance(sport["rating"], type) else None      # triathlon: l'ELO si calcola qui, da tutte le gare
    righe = [r for r in righe if (r["Data"] or "")[:4] == str(anno)]
    if sport.get("prepara"):
        righe = sport["prepara"](righe)
    pagine = [p for p in athletes if p["Sport"] == sport["sport"]
              or sport.get("anche") and p["Sport"] == sport["anche"] and set(p["Disciplina"] or []) & set(sport.get("anche_disc", BEACH))]
    # le pagine create dagli script ELO hanno NOC ma non Nations: si usa la nazione più frequente tra gli atleti con lo stesso NOC
    conta_nazioni = defaultdict(Counter)
    for p in athletes:
        if len(p["Nations"] or []) == 1 and A.codice_noc(p["NOC"]):
            conta_nazioni[A.codice_noc(p["NOC"])][p["Nations"][0]["id"]] += 1
    nazioni = {noc: c.most_common(1)[0][0] for noc, c in conta_nazioni.items()}
    A.log(f"\n{'=' * 78}\n{nome.upper()} · {len(righe)} righe dell'agente nel {anno} · {len(pagine)} pagine in Athletes")
    # «rating» è il nome del file ELO (badminton, tennistavolo), una tabella livello -> valore (scherma) oppure None
    classifica = ClassificaElo(CARTELLA / sport["rating"]) if isinstance(sport["rating"], str) else None
    fisso = sport["rating"] if isinstance(sport["rating"], dict) else {}

    gare = defaultdict(list)
    for r in righe:
        gare[r["Torneo"]].append(r)
    pronte, solo_mano, senza_evento, esclusi = [], [], [], 0
    gia_lette = {m["_page"] for m in manuali}
    limite = (dt.date.today() - dt.timedelta(days=GIORNI_ATTESA)).isoformat()
    for torneo, rr in sorted(gare.items(), key=lambda x: max(r["Data"] for r in x[1])):
        if (nome, torneo) not in eventi:
            senza_evento.append(torneo)
            continue
        evento, db, confronta = eventi[nome, torneo]
        if evento == "-":                                     # torneo che Gualtiero ha deciso di non inserire
            esclusi += 1
            continue
        anni_evento = re.findall(r"20[2-3]\d", evento)
        gia_usato = any(m["Evento"] == evento and m["Anno"] == anno for m in manuali)      # es. Mondiali 2025 disputati nel 2026
        if AUTOMATICO and anni_evento and int(anni_evento[0]) < anno and not gia_usato:    # torneo ancora collegato all'Evento vecchio
            A.log(f"  {evento}: è l'Evento di un altro anno, ma «{torneo}» è del {anno}. Non scrivo: correggi ponte_eventi.csv")
            AVVISI["problemi"].append(f"{nome}: «{torneo}» collegato a {evento}")
            continue
        ultimo = max(r["Data"] for r in rr)
        valori_rating = calcolata.rating_gare(rr) if calcolata else {}
        if classifica:                                        # un Rating per ogni specialità
            partecipanti = defaultdict(set)
            for r in rr:
                if r.get("Tabellone") == "Qualificazione":    # tennistavolo: conta solo il tabellone principale
                    continue
                if hasattr(classifica, "regate"):             # vela: chi ha corso la regata lo dice lo storico dell'ELO
                    spec = r["Classe"]
                    if spec not in partecipanti:
                        regata = classifica.regate.get((torneo, spec))
                        partecipanti[spec] = {A.chiave_id(b["id_bwf"]) for b in classifica.atleti if b["spec"] == spec and any(x[2] == regata for x in b["storico"])}
                    continue
                for lato in (1, 2):
                    partecipanti[sport["spec"](r) if sport.get("spec") else r["Disciplina"]].add(A.chiave_id(r[f"{sport['codice']} {lato}"] ))
                    if sport.get("senza_codice"):             # taekwondo: anche nome + NOC, perché il sito a volte dà due codici alla stessa persona
                        partecipanti[sport["spec"](r)].add(sport["senza_codice"](r, lato))
            iscritti = Counter()                              # vela: barche in classifica per ogni classe
            for r in rr:
                if sport.get("formula"):
                    iscritti[sport["spec"](r)] = max(iscritti[sport["spec"](r)], int(r["Barche in classifica"] or 0))
            valori_rating = {s: classifica.rating_torneo(torneo, s, p, sport.get("formula"), iscritti[s])[0] for s, p in partecipanti.items()}
            if sport.get("correggi"):
                valori_rating = {s: sport["correggi"](v, s, rr) for s, v in valori_rating.items()}
        opzioni, primi = discipline[db], sport["primi"](rr) if sport.get("primi") else PRIMI

        def nome_disciplina(r):
            """La Disciplina con il nome esatto che ha in questo database."""
            d = sport["disc"](r)
            return VARIANTI[d] if d not in opzioni and VARIANTI.get(d) in opzioni else d

        for m in manuali:                       # squash: la stessa gara può avere a mano un altro nome («Men's Individual»)
            if m["Evento"] == evento and m["Disciplina"] in sport.get("altri_nomi", {}):
                m["Disciplina"] = sport["altri_nomi"][m["Disciplina"]]
        stesse = [m for m in manuali if m["_db"] == db and m["Evento"] == evento
                  and m["Disciplina"] in {nome_disciplina(r) for r in rr}]
        a_mano = [m for m in stesse if m["Anno"] == anno]
        fuori_anno = [m for m in stesse if anno_sbagliato(m, anno)]
        # Mese: quello che Gualtiero usa già per questo Evento; se non ci sono sue righe, il mese in cui il torneo finisce
        mesi = Counter(int(m["Mese"]) for m in a_mano if m["Mese"]).most_common(1)
        mese = mesi[0][0] if mesi else int(ultimo[5:7])
        viste = set()
        conta = Counter()
        classificati = sport["posti"](rr)
        uguale = sport.get("uguale", stesso_risultato)
        # Eventi senza l'anno nel nome («GS#Kazakhstan»): se per una gara non c'è nessuna riga di quest'anno, ma ce ne sono almeno 3
        # con un altro Anno e gli stessi atleti agli stessi posti dell'agente, sono le righe di Gualtiero con l'Anno sbagliato
        vecchie = defaultdict(list)
        for m in stesse:
            if m["Anno"] != anno and m not in fuori_anno and not any(x["Disciplina"] == m["Disciplina"] for x in a_mano):
                vecchie[m["Disciplina"], m["Anno"]].append(m)
        for (gara_vecchia, _), rv in vecchie.items():
            if len(rv) >= 3:
                esiti = set()
                for r, lato, x in classificati:
                    if nome_disciplina(r) == gara_vecchia:
                        c = agente["chi"][lato - 1]
                        esito, pagina, _ = trova_atleta((r[c[0]], A.pulisci_noc(r[c[1]]), A.chiave_id(r[c[2]]) if c[2] else "",
                                                         sport.get("disc_atleti", sport["disc"])(r)), pagine, sport)
                        if esito == "trovato":
                            esiti.add((pagina["_page"], numero(x)))
                if all(any((a, numero(m["Result"])) in esiti for a in m["_atleti"]) for m in rv):
                    fuori_anno += rv
        # quanti atleti prevede l'agente per ogni posto (1 vincitore, 2 SF, 4 QF; 2 se c'è un pari merito)
        previsti = Counter((nome_disciplina(r), numero(x)) for r, _, x in classificati)
        for r, lato, risultato in classificati:
            c_nome, c_noc, c_id, _ = agente["chi"][lato - 1]
            disc = nome_disciplina(r)
            persona = (r[c_nome], A.pulisci_noc(r[c_noc]), A.chiave_id(r[c_id]) if c_id else "", sport.get("disc_atleti", sport["disc"])(r))   # in Athletes vale il nome giusto
            esito, pagina, motivo = trova_atleta(persona, pagine, sport)
            if esito != "trovato" and hasattr(classifica, "regate"):                     # vela: l'ha già riconosciuta lo script ELO?
                gia = classifica.pagina_della_barca(torneo, r["Classe"], int(r["Posizione"]), r[c_nome])
                scelta = [p for p in pagine if gia and p["_page"].replace("-", "") == gia]
                if scelta:
                    esito, pagina, motivo = "trovato", scelta[0], "abbinata dallo script ELO"
            nuova = {"sport": nome, "db": db, "Evento": evento, "Anno": anno, "Mese": mese,
                     "Disciplina": disc, "Result": risultato, RATING: fisso.get(r.get("Livello")) or valori_rating.get(sport["spec"](r) if sport.get("spec") else r.get("Disciplina")),
                     "nazione": (",".join(x["id"] for x in pagina["Nations"] or []) or nazioni.get(A.codice_noc(pagina["NOC"]) or persona[1], "")) if pagina else "",
                     "atleta": pagina["Cognome e Nome"] if pagina else r[c_nome], "NOC": persona[1],
                     "pagina": pagina["_page"] if pagina else "", "motivo": motivo, "torneo": torneo,
                     PUNTI: sport["punti"](r) if sport.get("punti") else "",
                     DRAW: sport["draw"](r) if sport.get("draw") else "",
                     "Result a mano": "", "Rating a mano": "", "PFM a mano": "", "Draw a mano": "",
                     SCORE: sport["score"](r) if sport.get("score") else "", "Score a mano": "",
                     KG: sport["kg"](r) if sport.get("kg") else "", "KG a mano": "", "nascosta": ""}
            if esito != "trovato":
                nuova["stato"] = esito.upper()
            else:
                gemelle = [m for m in a_mano if m["Disciplina"] == disc and pagina["_page"] in m["_atleti"]]
                viste |= {m["_page"] for m in gemelle}
                gara = [m for m in a_mano if m["Disciplina"] == disc]
                a_mano_rating = Counter(m[RATING] for m in gara if m[RATING]).most_common(1)
                if not gemelle:
                    if a_mano_rating:                         # la gara ha già il Rating di Gualtiero: vale quello
                        nuova[RATING] = a_mano_rating[0][0]
                    posto = numero(risultato) or 9999         # EL, RET, WD: nessun posto
                    occupati = [m for m in gara if numero(m["Result"]) == posto]
                    sbagliate = [m for m in fuori_anno if m["Disciplina"] == disc and pagina["_page"] in m["_atleti"]]
                    if sbagliate:
                        nuova["stato"] = "ANNO SBAGLIATO"
                        nuova["motivo"] = f"la riga c'è già, con Anno = {sbagliate[0]['Anno'] or 'vuoto'}"
                    elif posto <= primi and len(occupati) >= previsti[disc, posto]:
                        nuova["stato"] = "DA CONTROLLARE"
                        nuova["motivo"] = "posto già occupato in Notion da un altro atleta"
                    elif r.get("_pari"):                       # pesi: un altro atleta ha lo stesso Totale, quindi l'ordine non è sicuro
                        nuova["stato"] = "DA CONTROLLARE"
                        nuova["motivo"] = "un altro atleta ha lo stesso Totale: guarda il posto nel libro dei risultati IWF"
                    elif sport["rating"] and not nuova[RATING] and sport.get("con_rating", lambda r: True)(r):
                        nuova["stato"] = "SENZA RATING"
                        nuova["motivo"] = "livello senza Rating" if fisso else "torneo non ancora nell'ELO, o meno di 8 partecipanti con un ELO"
                    else:
                        nuova["stato"] = "NUOVA" if ultimo <= limite else "IN ATTESA"
                else:
                    # con due righe per la stessa gara (la finale e una «Q») si confronta quella con lo stesso posto
                    m = next((x for x in gemelle if uguale(risultato, x["Result"])), gemelle[0])
                    nuova["Result a mano"], nuova["Rating a mano"] = m["Result"], m[RATING]
                    nuova["PFM a mano"], nuova["Draw a mano"], nuova["Score a mano"] = (m[PUNTI] or "").strip(), m[DRAW] or "", m[SCORE] or ""
                    nuova["KG a mano"] = m.get(KG) or ""
                    nuova["stato"] = "UGUALE" if uguale(risultato, m["Result"]) else "RESULT DIVERSO"
                    if len(gemelle) > 1:
                        nuova["motivo"] += f" · ATTENZIONE: {len(gemelle)} righe a mano per la stessa gara"
            oltre = sport.get("oltre", True)
            oltre = oltre(r) if callable(oltre) else oltre
            if (oltre not in (True, db) and (numero(risultato) or 9999) > primi
                    and nuova["stato"] not in ("UGUALE", "RESULT DIVERSO", "ANNO SBAGLIATO")):
                nuova["stato"] = "OLTRE L'8°"
            if nuova["stato"] == "NUOVA" and disc not in opzioni:
                nuova["stato"], nuova["motivo"] = "DISCIPLINA ASSENTE", f"«{disc}» non è tra le opzioni di Risultati {db}"
            if nuova["stato"] == "NUOVA" and not confronta:
                m = riga_nascosta(pagina["_page"], db, evento, disc, anno, gia_lette, sport.get("altri_nomi", {}))
                if m:                                          # c'è già: la ricerca di Notion non la mostra
                    nuova["stato"] = "UGUALE" if uguale(risultato, m["Result"]) else "RESULT DIVERSO"
                    nuova["nascosta"], nuova["Result a mano"], nuova["Rating a mano"] = "sì", m["Result"], m[RATING]
                    nuova["PFM a mano"], nuova["Draw a mano"], nuova["Score a mano"] = (m[PUNTI] or "").strip(), m[DRAW] or "", m[SCORE] or ""
                    nuova["KG a mano"] = m[KG] or ""
            if confronta and nuova["stato"] not in ("UGUALE", "RESULT DIVERSO", "ANNO SBAGLIATO", "DA CONTROLLARE"):
                nuova["stato"] = "SOLO CONFRONTO"
            conta[nuova["stato"]] += 1
            pronte.append(nuova)
        per_pagina = {p["_page"]: p["Cognome e Nome"] for p in pagine}
        extra = [m for m in a_mano if m["_page"] not in viste]
        for m in extra:
            n = numero(m["Result"])
            solo_mano.append({"sport": nome, "db": db, "Evento": evento, "Disciplina": m["Disciplina"], "Result": m["Result"],
                              "atleta": ", ".join(per_pagina.get(a, a) for a in m["_atleti"]) or "(nessun atleta collegato)",
                              "oltre i primi": "sì" if n and n > primi else ""})
        A.log(f"  {evento:<22} {db}  " + " · ".join(f"{k.lower()} {v}" for k, v in conta.most_common())
              + (f" · solo a mano {len(extra)}" if extra else ""))
    if esclusi:
        A.log(f"\n  Tornei che hai deciso di non inserire (evento «-» nella tabella): {esclusi}")
    if senza_evento:
        AVVISI["nuovi"][nome] = len(senza_evento)
        A.log(f"\n  TORNEI NUOVI ({len(senza_evento)}): non sono in ponte_eventi.csv. Per ognuno aggiungi una riga, con il tuo")
        A.log("  Evento e A o B al posto dei puntini; oppure  -;-  se non lo vuoi inserire:")
        for t in senza_evento:
            A.log(f"    {nome};{t};…;…")
    return pronte, solo_mano


def numero_punti(testo):
    """«13.00» e «13.000» sono lo stesso punteggio."""
    try:
        return round(float(testo.replace(",", ".")), 3)
    except ValueError:
        return testo


def riepilogo(nome, pronte, solo_mano):
    mie, extra = [r for r in pronte if r["sport"] == nome], [r for r in solo_mano if r["sport"] == nome]
    conta = Counter(r["stato"] for r in mie)
    trovate = conta["UGUALE"] + conta["RESULT DIVERSO"]
    A.log(f"\n{nome}: {len(mie)} righe preparate")
    A.log(f"  già inserite da te: {trovate}, di cui uguali {conta['UGUALE']}" +
          (f" ({100 * conta['UGUALE'] / trovate:.1f}%)" if trovate else ""))
    A.log(f"  nuove (da scrivere): {conta['NUOVA']}")
    nascoste = [r for r in mie if r["nascosta"]]
    if nascoste:
        A.log(f"  già in Notion, ma la ricerca non le mostra: {len(nascoste)} (trovate dalla pagina dell'atleta, non si riscrivono)")
        for r in nascoste:
            A.log(f"    {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}")
    for stato in ("ANNO SBAGLIATO", "DA CONTROLLARE", "SENZA RATING", "IN ATTESA", "DISCIPLINA ASSENTE", "OLTRE L'8°", "SOLO CONFRONTO"):
        if conta[stato]:
            A.log(f"  {stato.lower()} (non si scrivono): {conta[stato]}")
    A.log(f"  atleta senza pagina in Athletes: {conta['DA CREARE']} · incerti: {conta['INCERTO']}")
    A.log(f"  presenti solo a mano: {len(extra)}, di cui {sum(1 for r in extra if r['oltre i primi'])} oltre i posti previsti")
    gare = {(r["Evento"], r["Disciplina"]): (r[RATING], r["Rating a mano"]) for r in mie if r["Rating a mano"]}
    scarti = [abs(a - b) for a, b in gare.values() if a and b]
    if scarti:
        A.log(f"  Rating: {len(scarti)} gare confrontate · scarto medio {sum(scarti) / len(scarti):.0f} · "
              f"entro 50 punti {sum(1 for s in scarti if s <= 50)} · massimo {max(scarti)}")
        senza = sum(1 for a, _ in gare.values() if not a)
        if senza:
            A.log(f"  Rating non calcolabile: {senza} gare")
    for r in mie:
        if r["stato"] == "RESULT DIVERSO":
            A.log(f"  DIVERSO  {r['Evento']} · {r['Disciplina']} · {r['atleta']}: agente {r['Result']}, a mano {r['Result a mano']}")
    for r in mie:
        if r["stato"] in ("NUOVA", "ANNO SBAGLIATO", "DA CONTROLLARE", "SENZA RATING", "IN ATTESA", "DISCIPLINA ASSENTE"):
            nota = f" · {r['motivo']}" if r["stato"] not in ("NUOVA", "IN ATTESA") else ""
            A.log(f"  {r['stato']}  {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}{nota}")
    con_punti = [r for r in mie if r[PUNTI] and r["PFM a mano"]]
    if con_punti:
        diversi = [r for r in con_punti if numero_punti(r[PUNTI]) != numero_punti(r["PFM a mano"])]
        A.log(f"  PFM (punteggio): {len(con_punti)} confrontati, {len(con_punti) - len(diversi)} uguali")
        for r in diversi:
            A.log(f"  PFM DIVERSO  {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}: "
                  f"agente {r[PUNTI]}, a mano {r['PFM a mano']}")
    con_score = [r for r in mie if r[SCORE] and r["stato"] in ("UGUALE", "RESULT DIVERSO")]
    if con_score:
        diversi = [r for r in con_score if round(float(r[SCORE]), 2) != round(float(r["Score a mano"] or 0), 2)]
        A.log(f"  Score (punteggio): {len(con_score)} confrontati, {len(con_score) - len(diversi)} uguali")
        for r in diversi:
            A.log(f"  SCORE DIVERSO  {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}: agente {r[SCORE]}, a mano {r['Score a mano'] or 'vuoto'}")
    con_kg = [r for r in mie if r[KG] and r["stato"] in ("UGUALE", "RESULT DIVERSO")]
    if con_kg:
        diversi = [r for r in con_kg if float(r[KG]) != float(r["KG a mano"] or 0)]
        A.log(f"  KG (Totale): {len(con_kg)} confrontati, {len(con_kg) - len(diversi)} uguali")
        for r in diversi:
            A.log(f"  KG DIVERSO  {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}: agente {r[KG]:g}, a mano {r['KG a mano'] or 'vuoto'}")
    con_draw = {(r["Evento"], r["Disciplina"]): (r[DRAW], r["Draw a mano"]) for r in mie if r[DRAW] and r["Draw a mano"]}
    if con_draw:
        A.log(f"  Draw (atleti nella categoria): {len(con_draw)} categorie confrontate, {sum(1 for a, b in con_draw.values() if a == b)} uguali")
        for (evento, disc), (a, b) in con_draw.items():
            if a != b:
                A.log(f"  DRAW DIVERSO  {evento} · {disc}: agente {a}, a mano {b:g}")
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
        if not r["oltre i primi"]:
            A.log(f"  SOLO A MANO  {r['Evento']} · {r['Disciplina']} · {r['Result']} · {r['atleta']}")


def salva_csv(nome, righe):
    """CSV con il punto e virgola: si apre con Excel in italiano."""
    if righe:
        with open(nome, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(righe[0]), delimiter=";")
            w.writeheader()
            w.writerows(righe)


def anni_da_controllare(manuali):
    """Righe di TUTTI gli sport in cui l'anno scritto nell'Evento è diverso da Anno: spesso è un errore di battitura."""
    conta = Counter()
    for m in manuali:
        trovato = re.search(r"20[2-3]\d", m["Evento"] or "")
        if trovato and m["_atleti"] and m["Anno"] != int(trovato.group()):
            conta[m["_db"], m["Evento"], m["Disciplina"] or "", str(m["Anno"] or "vuoto")] += 1
    if conta:
        A.log(f"\n{'=' * 78}\nANNO DA CONTROLLARE (tutti gli sport): {sum(conta.values())} righe\n"
              "Il nome dell'Evento contiene un anno diverso dalla colonna Anno. Non sempre è un errore.")
        for (db, evento, disc, anno), n in conta.most_common():
            A.log(f"  {db}  {evento} · {disc}: Anno = {anno} in {n} righe")


# ====================================================================== SCRITTURA (solo con MODO=scrivi)
def corpo_riga(r):
    """La nuova riga di Risultati A o B, nel formato dell'API di Notion."""
    campi = {"Result": {"title": [{"text": {"content": r["Result"]}}]},
             "Evento": {"select": {"name": r["Evento"]}},
             "Anno": {"number": r["Anno"]},
             "Mese": {"number": r["Mese"]},
             "Disciplina": {"select": {"name": r["Disciplina"]}},
             "Athlete": {"relation": [{"id": r["pagina"]}]}}
    if r["nazione"]:
        campi["Nations"] = {"relation": [{"id": x} for x in r["nazione"].split(",")]}
    if r[RATING]:
        campi[RATING] = {"number": r[RATING]}
    if r[PUNTI]:
        campi[PUNTI] = {"rich_text": [{"text": {"content": r[PUNTI]}}]}
    if r[DRAW]:
        campi[DRAW] = {"number": r[DRAW]}
    if r[SCORE]:
        campi[SCORE] = {"number": float(r[SCORE])}
    if r[KG]:
        campi[KG] = {"number": float(r[KG])}
    return {"parent": {"type": "data_source_id", "data_source_id": DS_RISULTATI[r["db"]]}, "properties": campi}


RELAZIONE = {"A": "MASTER RESULTS", "B": "MASTER MINOR"}      # colonne di Athletes con le righe collegate di Risultati A e B
_collegate, _aperte = {}, {}                                   # memoria: ogni pagina si apre una volta sola


def righe_collegate(atleta, db):
    """Gli id delle righe di Risultati A o B collegate alla pagina dell'atleta. Non passa dalla ricerca di Notion."""
    if (atleta, db) not in _collegate:
        colonna = A.chiama("GET", f"pages/{atleta}")["properties"].get(RELAZIONE[db])
        if not colonna or colonna.get("type") != "relation":
            raise RuntimeError(f"in Athletes non trovo la relazione «{RELAZIONE[db]}»: senza quella non posso escludere i doppioni")
        trovate = [x["id"] for x in colonna["relation"]]
        if colonna.get("has_more"):                            # la pagina ne dà al massimo 25: le altre si leggono a parte
            trovate, cursore = [], ""
            while True:
                p = A.chiama("GET", f"pages/{atleta}/properties/{urllib.parse.quote(urllib.parse.unquote(colonna['id']), safe='')}"
                                    f"?page_size=100{'&start_cursor=' + urllib.parse.quote(cursore) if cursore else ''}")
                trovate += [x["relation"]["id"] for x in p["results"]]
                if not p.get("has_more"):
                    break
                cursore = p["next_cursor"]
        _collegate[atleta, db] = trovate
    return _collegate[atleta, db]


def riga_nascosta(atleta, db, evento, disciplina, anno, gia_lette, altri_nomi):
    """La riga di questa gara che esiste ma che la ricerca non ha mostrato, oppure None."""
    for x in righe_collegate(atleta, db):
        if x in gia_lette:
            continue
        if x not in _aperte:
            _aperte[x] = A.chiama("GET", f"pages/{x}")
        p = _aperte[x]
        if p.get("archived") or p.get("in_trash"):
            continue
        v = {c: A.valore(p["properties"].get(c)) for c in ("Result", "Evento", "Anno", "Disciplina", RATING, PUNTI, DRAW, SCORE, KG)}
        if v["Evento"] == evento and v["Anno"] == anno and altri_nomi.get(v["Disciplina"], v["Disciplina"]) == disciplina:
            return v
    return None


def esiste(r):
    """Ultimo controllo prima di scrivere: cerca di nuovo in Notion lo stesso atleta nella stessa gara."""
    filtro = {"and": [{"property": "Athlete", "relation": {"contains": r["pagina"]}},
                      {"property": "Evento", "select": {"equals": r["Evento"]}},
                      {"property": "Disciplina", "select": {"equals": r["Disciplina"]}},
                      {"property": "Anno", "number": {"equals": r["Anno"]}}]}
    return bool(A.chiama("POST", f"data_sources/{DS_RISULTATI[r['db']]}/query", {"page_size": 1, "filter": filtro})["results"])


def scrivi(nuove):
    """Aggiunge le righe NUOVE, una alla volta. Al primo errore si ferma: il lancio dopo riprende da lì.
    Restituisce (tutto bene?, righe scritte)."""
    troppe = {s: n for s, n in Counter(r["sport"] for r in nuove).items() if n > MAX_NUOVE}
    for s, n in troppe.items():
        A.log(f"\nFERMO {s}: {n} righe nuove sono più del massimo ({MAX_NUOVE}). Per questo sport non ho scritto nulla.")
        AVVISI["problemi"].append(f"{s}: {n} righe nuove, oltre il massimo di {MAX_NUOVE}. Non scritte")
    nuove = [r for r in nuove if r["sport"] not in troppe]
    opzioni = {}
    for db in {r["db"] for r in nuove}:                       # una Disciplina scritta male creerebbe un'opzione nuova
        schema = A.chiama("GET", f"data_sources/{DS_RISULTATI[db]}")["properties"]
        opzioni[db] = {c: {o["name"] for o in schema[c]["select"]["options"]} for c in ("Evento", "Disciplina")}
    scritte, errore = [], None
    for r in nuove:
        if r["Disciplina"] not in opzioni[r["db"]]["Disciplina"]:
            errore = f"la Disciplina «{r['Disciplina']}» non esiste in Risultati {r['db']}"
            break
        try:
            # un Evento che Notion non ha ancora non può avere righe (e la ricerca darebbe errore)
            if r["Evento"] in opzioni[r["db"]]["Evento"] and esiste(r):
                continue
            pagina = A.chiama("POST", "pages", corpo_riga(r))
        except RuntimeError as e:
            errore = str(e)
            break
        opzioni[r["db"]]["Evento"].add(r["Evento"])
        scritte.append(dict(r, **{"riga creata": pagina.get("url") or pagina["id"]}))
    A.log(f"\nSCRITTE IN NOTION: {len(scritte)} righe su {len(nuove)}. L'elenco con i collegamenti è in ponte_scritte.csv.")
    if errore:
        A.log(f"MI SONO FERMATO PER UN ERRORE: {errore}")
        AVVISI["problemi"].append(f"scrittura interrotta: {errore}"[:200])
    salva_csv("ponte_scritte.csv", scritte)
    return not errore and not troppe, scritte


def notifica(scritte, senza_pagina):
    """Un messaggio sul telefono con ntfy (la stessa app del riepilogo delle 8:10). Il nome dell'argomento sta solo nel secret."""
    argomento = (os.getenv("NTFY_TOPIC") or "").strip()
    if not AUTOMATICO or not argomento:
        return
    parti = []
    if scritte:
        parti.append(f"✍️ {len(scritte)} righe scritte: " + ", ".join(f"{s} {n}" for s, n in Counter(r["sport"] for r in scritte).most_common()))
    if AVVISI["problemi"]:
        parti.append("⚠️ Da guardare:\n" + "\n".join(f"- {x}" for x in AVVISI["problemi"][:8]))
    if dt.date.today().weekday() == 0:                         # lunedì: le cose che aspettano Gualtiero
        if AVVISI["nuovi"]:
            parti.append("🆕 Tornei da collegare: " + ", ".join(f"{s} {n}" for s, n in AVVISI["nuovi"].most_common()))
        if senza_pagina:
            parti.append(f"👤 Atleti senza pagina: {senza_pagina}")
    if not parti:
        return
    corpo = json.dumps({"topic": argomento, "title": "🌉 LA28 · Ponte risultati", "message": "\n".join(parti)[:3000]}).encode()
    try:
        urllib.request.urlopen(urllib.request.Request("https://ntfy.sh/", data=corpo, method="POST"), timeout=30).close()
        A.log("Notifica inviata.")
    except OSError as e:                                       # la notifica non deve far fallire il lancio
        A.log(f"Notifica non inviata ({type(e).__name__}).")


def main():
    if not os.environ.get("NOTION_TOKEN", "").strip():
        sys.exit("ERRORE: manca NOTION_TOKEN (secret del repository).")
    scelto, anno = (os.getenv("SPORT") or "tutti").strip(), int(os.getenv("ANNO") or 2026)
    if scelto != "tutti" and scelto not in SPORT:
        sys.exit(f"ERRORE: sport sconosciuto: {scelto}. Ammessi: tutti, {', '.join(SPORT)}")
    if MODO not in ("prova", "scrivi"):
        sys.exit(f"ERRORE: MODO sconosciuto: {MODO}. Ammessi: prova, scrivi")
    scelti = {n: s for n, s in SPORT.items() if scelto in ("tutti", n)}
    A.log(f"PONTE RISULTATI · versione 0.41 · {', '.join(scelti)} · anno {anno} · "
          + ("SCRITTURA delle sole righe nuove" if MODO == "scrivi" else "SOLO PROVA: Notion non cambia"))

    athletes = A.leggi(A.DS_ATHLETES, ["Cognome e Nome", "Sport", "NOC", "Disciplina", "Nations"] +
                       sorted({s["codice"] for s in scelti.values() if s["codice"]}), "Athletes")
    manuali = []
    for db, ds in DS_RISULTATI.items():
        for r in A.leggi(ds, ["Result", "Evento", "Anno", "Mese", "Disciplina", "Athlete", RATING, PUNTI, DRAW, SCORE], f"Risultati {db}", facoltative=(KG,)):
            manuali.append(dict(r, _db=db, _atleti=[x["id"] for x in r["Athlete"] or []]))
    A.log(f"Lette: {len(athletes)} pagine di Athletes, {len(manuali)} righe di Risultati A e B")

    discipline = {db: {o["name"] for o in A.chiama("GET", f"data_sources/{ds}")["properties"]["Disciplina"]["select"]["options"]}
                  for db, ds in DS_RISULTATI.items()}
    eventi, pronte, solo_mano = leggi_eventi(), [], []
    for nome, sport in scelti.items():
        try:
            p, s = lavora(nome, sport, eventi, anno, athletes, manuali, discipline)
        except Exception as e:                                 # negli altri lanci l'errore si vede per intero
            if not AUTOMATICO:
                raise
            A.log(f"\nERRORE in {nome}: {type(e).__name__}: {e}. Passo allo sport dopo.")
            AVVISI["problemi"].append(f"{nome}: errore {type(e).__name__}")
            continue
        pronte, solo_mano = pronte + p, solo_mano + s
    A.log(f"\n{'=' * 78}\nRIEPILOGO")
    for nome in scelti:
        riepilogo(nome, pronte, solo_mano)
    anni_da_controllare(manuali)
    nuove, riuscito, scritte = [r for r in pronte if r["stato"] == "NUOVA"], True, []
    if MODO == "scrivi":
        riuscito, scritte = scrivi(nuove)
    else:
        A.log(f"\nPROVA: Notion non è stato modificato. Con MODO=scrivi aggiungerei {len(nuove)} righe.")
    salva_csv("ponte_righe.csv", pronte)
    salva_csv("ponte_solo_a_mano.csv", solo_mano)
    Path("rapporto_ponte.txt").write_text("\n".join(A._log) + "\n", encoding="utf-8")
    notifica(scritte, len({(r["sport"], r["atleta"]) for r in pronte if r["stato"] == "DA CREARE"}))
    if not riuscito or AVVISI["problemi"]:
        sys.exit(1)                                           # il lancio su GitHub risulta fallito: si vede subito


if __name__ == "__main__":
    main()
