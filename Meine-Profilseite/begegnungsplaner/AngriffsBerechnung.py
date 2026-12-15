import re
from collections import Counter



def schadenswurf_lesen(schadenswurf):
    eingabe = "".join(schadenswurf.upper().split())
    muster = r"(?P<anzahl>[0-9]{0,2})W(?P<seiten>[0-9]{1,3})(?P<zuschlag>[+-][0-9]{1,3})?"
    treffer = re.fullmatch(muster, eingabe)
    if treffer is None:
        raise ValueError("Gib den Schaden als Wurf ein, zum Beispiel 1W6+2.")

    anzahl = int(treffer["anzahl"] or "1")
    seiten = int(treffer["seiten"])
    zuschlag = int(treffer["zuschlag"] or "0")
    if not 1 <= anzahl <= 20 or not 2 <= seiten <= 100:
        raise ValueError("Erlaubt sind 1 bis 20 Würfel mit 2 bis 100 Seiten.")
    return anzahl, seiten, zuschlag


def durchschnittsschaden(anzahl, seiten, zuschlag):
    if anzahl + zuschlag >= 0:
        durchschnitt_pro_wuerfel = (seiten + 1) / 2
        return anzahl * durchschnitt_pro_wuerfel + zuschlag
    if anzahl * seiten + zuschlag <= 0:
        return 0

    haeufigkeiten = Counter({0: 1})
    for _ in range(anzahl):
        neue_haeufigkeiten = Counter()
        for summe, haeufigkeit in haeufigkeiten.items():
            for augenzahl in range(1, seiten + 1):
                neue_haeufigkeiten[summe + augenzahl] += haeufigkeit
        haeufigkeiten = neue_haeufigkeiten

    schaden_aller_wuerfe = 0
    for summe, haeufigkeit in haeufigkeiten.items():
        schaden = max(0, summe + zuschlag)
        schaden_aller_wuerfe += schaden * haeufigkeit

    anzahl_moeglicher_wuerfe = seiten ** anzahl
    return schaden_aller_wuerfe / anzahl_moeglicher_wuerfe


def testangriff_berechnen(angriffsbonus, schadenswurf, ruestungsklasse):
    if type(ruestungsklasse) is not int or ruestungsklasse < 1:
        raise ValueError("Die Rüstungsklasse muss eine positive ganze Zahl sein.")
    anzahl, seiten, zuschlag = schadenswurf_lesen(schadenswurf)
    normale_treffer = 0
    for augenzahl in range(2, 20):
        if augenzahl + angriffsbonus >= ruestungsklasse:
            normale_treffer += 1

    kritische_treffer = 1
    w20_ergebnisse = 20
    trefferchance = (normale_treffer + kritische_treffer) / w20_ergebnisse
    normaler_schaden = durchschnittsschaden(anzahl, seiten, zuschlag)
    kritischer_schaden = durchschnittsschaden(2 * anzahl, seiten, zuschlag)
    gesamtschaden = normale_treffer * normaler_schaden + kritische_treffer * kritischer_schaden
    schaden_pro_angriff = gesamtschaden / w20_ergebnisse
    schaden_pro_treffer = schaden_pro_angriff / trefferchance
    return trefferchance, schaden_pro_treffer, schaden_pro_angriff
