import secrets
import sqlite3
from pathlib import Path

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

from begegnungs_model import Begegnungsdatenbank, schwierigkeit_berechnen, testangriff_berechnen
from begegnungsplaner.MonsterVorlagen import MONSTERVORLAGEN, monster_wuerfeln, zufallsbegegnung_wuerfeln

begegnungen = Blueprint("begegnungen", __name__, url_prefix="/begegnungsplaner")


def datenbank_oeffnen():
    konto_id = session["konto_id"]
    ordner = Path(current_app.config["PLANER_DATENORDNER"])
    datenbank = Begegnungsdatenbank(ordner / f"Planer-{konto_id}.db")
    datenbank.datenbank_initialisieren()
    return datenbank


def monsteruebersicht_laden(datenbank):
    monsterliste = []
    for nummer, name, tp, rk in datenbank.monster_auflisten():
        monsterliste.append({
            "id": nummer, "name": name, "tp": tp, "rk": rk,
            "cr": datenbank.herausforderungsgrad_laden(nummer),
            "angriffe": datenbank.angriffe_auflisten(nummer),
            "gegenstaende": datenbank.gegenstaende_auflisten(nummer),
        })
    return monsterliste


def kampagnenuebersicht_laden(datenbank, begegnungsliste, zuordnungen):
    kampagnen = []
    for nummer, name, notizen in datenbank.kampagnen_auflisten():
        kampagne = {
            "id": nummer,
            "name": name,
            "notizen": notizen,
            "begegnungen": [],
            "charaktere": datenbank.charaktere_auflisten(nummer),
        }
        for begegnung in begegnungsliste:
            if zuordnungen.get(begegnung["id"]) == nummer:
                kampagne["begegnungen"].append(begegnung)
        kampagnen.append(kampagne)
    return kampagnen


def seite_anzeigen(
    datenbank, ergebnis=None, bewertete_begegnung=None, charakter_ids=None,
    entwurf=None, entwurfsfehler=None,
):
    if "begegnungs_token" not in session:
        session["begegnungs_token"] = secrets.token_urlsafe(24)

    begegnungsliste = datenbank.begegnungsuebersicht_laden()
    zuordnungen = datenbank.kampagnenzuordnungen_laden()
    kampagnen = kampagnenuebersicht_laden(datenbank, begegnungsliste, zuordnungen)
    kampagnencharaktere = {
        kampagne["id"]: kampagne["charaktere"]
        for kampagne in kampagnen
    }
    return render_template(
        "begegnungsplaner.html",
        monsterliste=monsteruebersicht_laden(datenbank),
        monstervorlagen=MONSTERVORLAGEN,
        entwurf=entwurf,
        entwurfsfehler=entwurfsfehler,
        begegnungsliste=begegnungsliste,
        kampagnen=kampagnen,
        kampagnencharaktere=kampagnencharaktere,
        charakter_ids=charakter_ids,
        zuordnungen=zuordnungen,
        token=session["begegnungs_token"],
        ergebnis=ergebnis,
        bewertete_begegnung=bewertete_begegnung,
    )


def fehlerseite(meldung, status=400):
    return render_template("begegnungsplaner.html", fehler=meldung), status


def gastplaner_anzeigen():
    vorlage = request.args.get("vorlage")
    aktion = request.args.get("wuerfeln")
    monster = None
    gegner = ()
    fehler = None
    try:
        if aktion == "monster":
            monster = monster_wuerfeln(vorlage)
        elif aktion == "begegnung":
            gegner = zufallsbegegnung_wuerfeln()
    except ValueError as ausnahme:
        fehler = str(ausnahme)

    return render_template(
        "planer_gast.html", vorlagen=MONSTERVORLAGEN, vorlage=vorlage,
        monster=monster, gegner=gegner, fehler=fehler,
    )


@begegnungen.get("")
def planer():
    if "konto_id" not in session or request.args.get("wuerfeln"):
        return gastplaner_anzeigen()
    try:
        return seite_anzeigen(datenbank_oeffnen())
    except sqlite3.Error:
        current_app.logger.exception("Begegnungsdatenbank konnte nicht geladen werden")
        return fehlerseite("Die Begegnungsdatenbank ist gerade nicht verfügbar.", 503)


def gruppenstufen_bestimmen(datenbank, begegnungs_id, stufen_text, charakter_ids):
    if not stufen_text.strip():
        if charakter_ids == []:
            raise ValueError("Wähle mindestens einen Spielercharakter aus.")
        stufen = datenbank.gruppenstufen_laden(begegnungs_id, charakter_ids)
        if not stufen:
            raise ValueError("Gib die Gruppenstufen ein oder speichere Spielercharaktere in der zugeordneten Kampagne.")
        return stufen

    stufen = []
    try:
        for stufe in stufen_text.split(","):
            stufen.append(int(stufe.strip()))
    except ValueError:
        raise ValueError("Gib die Stufen als ganze Zahlen ein, zum Beispiel 3,3,3,2.") from None
    return stufen


def begegnung_auswerten(datenbank, nummer, stufen_text, charakter_ids=None):
    monsterwerte = datenbank.begegnungswerte_laden(nummer)
    fehlende_grade = []
    gegner = []
    for name, grad, anzahl in monsterwerte:
        if grad is None:
            fehlende_grade.append(name)
        else:
            gegner.append((grad, anzahl))
    if fehlende_grade:
        raise ValueError("Challenge Rating fehlt für: " + ", ".join(fehlende_grade))

    stufen = gruppenstufen_bestimmen(datenbank, nummer, stufen_text, charakter_ids)
    schwierigkeit, gesamt, richtwert, hoechster = schwierigkeit_berechnen(stufen, gegner)
    return (
        f"CR-Sch\u00e4tzung (Hausregel): {schwierigkeit}",
        f"Gesamt-CR {gesamt} | Gruppenrichtwert {richtwert} | H\u00f6chster einzelner CR {hoechster}",
    )


def monsterentwurf_lesen(formular):
    return {
        "vorlage": formular.get("vorlage", ""),
        "name": formular["name"],
        "tp": formular["tp"],
        "rk": formular["rk"],
        "cr": formular["cr"],
        "angriffe": list(zip(
            formular.getlist("angriffsname"), formular.getlist("angriffsbonus"),
            formular.getlist("schadenswurf"), strict=True,
        )),
        "gegenstaende": list(zip(
            formular.getlist("gegenstandsname"), formular.getlist("gegenstandsart"),
            formular.getlist("gegenstandsanzahl"), strict=True,
        )),
    }


def monsterentwurf_speichern(datenbank, entwurf):
    angriffe = []
    for name, bonus, wurf in entwurf["angriffe"]:
        if name.strip():
            angriffe.append((name, int(bonus), wurf))

    gegenstaende = []
    for name, art, anzahl in entwurf["gegenstaende"]:
        if name.strip():
            gegenstaende.append((name, art, int(anzahl)))

    return datenbank.monster_anlegen(
        entwurf["name"], int(entwurf["tp"]), int(entwurf["rk"]), entwurf["cr"].strip() or None,
        angriffe=angriffe, gegenstaende=gegenstaende,
    )


def monster_speichern(datenbank, formular):
    werte = (
        formular["name"], int(formular["tp"]), int(formular["rk"]),
        formular["cr"].strip() or None,
    )
    if formular.get("id"):
        datenbank.monster_bearbeiten(int(formular["id"]), *werte)
    else:
        datenbank.monster_anlegen(*werte)


def kampagne_speichern(datenbank, formular):
    name, notizen = formular["name"], formular["notizen"]
    if formular.get("id"):
        datenbank.kampagne_bearbeiten(int(formular["id"]), name, notizen)
    else:
        datenbank.kampagne_anlegen(name, notizen)


def charakter_speichern(datenbank, formular):
    name = formular["name"]
    stufe = int(formular["stufe"])
    if formular.get("id"):
        datenbank.charakter_bearbeiten(int(formular["id"]), name, stufe)
    else:
        datenbank.charakter_anlegen(int(formular["kampagnen_id"]), name, stufe)


def kampagnenzuordnung_speichern(datenbank, formular):
    begegnungs_id = int(formular["id"])
    kampagne = formular["kampagnen_id"]
    kampagnen_id = int(kampagne) if kampagne else None
    datenbank.begegnung_kampagne_zuordnen(begegnungs_id, kampagnen_id)


def begegnung_speichern(datenbank, formular):
    name, notizen = formular["name"], formular["notizen"]
    if formular.get("id"):
        datenbank.begegnung_bearbeiten(int(formular["id"]), name, notizen)
    else:
        datenbank.begegnung_anlegen(name, notizen)


def monsteranzahl_speichern(datenbank, formular):
    datenbank.monsteranzahl_setzen(
        int(formular["id"]), int(formular["monster_id"]), int(formular["anzahl"])
    )


def angriff_speichern(datenbank, formular):
    werte = formular["name"], int(formular["bonus"]), formular["wurf"]
    if formular.get("id"):
        datenbank.angriff_bearbeiten(int(formular["id"]), *werte)
    else:
        datenbank.angriff_anlegen(int(formular["monster_id"]), *werte)


def gegenstand_speichern(datenbank, formular):
    werte = formular["name"], formular["art"], int(formular["anzahl"])
    if formular.get("id"):
        datenbank.gegenstand_bearbeiten(int(formular["id"]), *werte)
    else:
        datenbank.gegenstand_hinzufuegen(int(formular["monster_id"]), *werte)


def eintrag_loeschen(datenbank, formular):
    aktion = formular["aktion"]
    loeschaktionen = {
        "charakter_loeschen": datenbank.charakter_loeschen,
        "kampagne_loeschen": datenbank.kampagne_loeschen,
        "monster_loeschen": datenbank.monster_loeschen,
        "begegnung_loeschen": datenbank.begegnung_loeschen,
        "angriff_loeschen": datenbank.angriff_loeschen,
        "gegenstand_loeschen": datenbank.gegenstand_loeschen,
    }
    if aktion not in loeschaktionen:
        raise ValueError("Unbekannte Aktion.")
    if formular.get("bestaetigen") != "ja":
        raise ValueError("Best\u00e4tige das L\u00f6schen zuerst.")
    loeschaktionen[aktion](int(formular["id"]))


def speicheraktion_ausfuehren(datenbank, formular):
    funktionen = {
        "charakter_speichern": charakter_speichern,
        "kampagne_speichern": kampagne_speichern,
        "kampagnenzuordnung": kampagnenzuordnung_speichern,
        "monster_speichern": monster_speichern,
        "begegnung_speichern": begegnung_speichern,
        "monsteranzahl": monsteranzahl_speichern,
        "angriff_speichern": angriff_speichern,
        "gegenstand_speichern": gegenstand_speichern,
    }
    funktion = funktionen.get(formular["aktion"])
    if funktion is None:
        eintrag_loeschen(datenbank, formular)
    else:
        funktion(datenbank, formular)


def testangriff_auswerten(formular):
    chance, pro_treffer, pro_angriff = testangriff_berechnen(
        int(formular["bonus"]), formular["wurf"], int(formular["ziel_rk"])
    )
    ergebnis = (
        f"Testangriff: {formular['name']}",
        f"Trefferchance {chance:.0%} | Schaden je Treffer {pro_treffer:.2f} | Schaden je Angriff {pro_angriff:.2f}",
    )
    return ergebnis


def monsterentwurf_abschliessen(datenbank, formular):
    entwurf = monsterentwurf_lesen(formular)
    try:
        monster_id = monsterentwurf_speichern(datenbank, entwurf)
    except ValueError as fehler:
        return seite_anzeigen(datenbank, entwurf=entwurf, entwurfsfehler=str(fehler)), 400
    except OverflowError:
        meldung = "Eine eingegebene Zahl ist zu groß für die Datenbank."
        return seite_anzeigen(datenbank, entwurf=entwurf, entwurfsfehler=meldung), 400
    ziel = url_for("begegnungen.planer", _anchor=f"monster-{monster_id}")
    return redirect(ziel, code=303)


def begegnungsbewertung_anzeigen(datenbank, formular):
    begegnungs_id = int(formular["id"])
    charakter_ids = None
    if formular.get("teilnehmerauswahl") == "ja":
        charakter_ids = [int(nummer) for nummer in formular.getlist("charakter_id")]
    ergebnis = begegnung_auswerten(
        datenbank, begegnungs_id, formular.get("stufen", ""), charakter_ids
    )
    return seite_anzeigen(
        datenbank, ergebnis, bewertete_begegnung=begegnungs_id, charakter_ids=charakter_ids
    )


def planeraktion_ausfuehren(datenbank, formular):
    aktion = formular["aktion"]
    if aktion == "monster_wuerfeln":
        entwurf = monster_wuerfeln(formular["vorlage"])
        return seite_anzeigen(datenbank, entwurf=entwurf)
    if aktion == "monsterentwurf_speichern":
        return monsterentwurf_abschliessen(datenbank, formular)
    if aktion == "testangriff":
        return seite_anzeigen(datenbank, testangriff_auswerten(formular))
    if aktion == "bewerten":
        return begegnungsbewertung_anzeigen(datenbank, formular)

    speicheraktion_ausfuehren(datenbank, formular)
    ziel = url_for("begegnungen.planer", _anchor=formular.get("abschnitt", "monster"))
    return redirect(ziel, code=303)


@begegnungen.post("")
def bearbeiten():
    if "konto_id" not in session:
        return fehlerseite("Melde dich an, um den Planer zu bearbeiten.", 403)

    formular = request.form
    token = session.get("begegnungs_token")
    if not token or not secrets.compare_digest(
        token.encode("utf-8"), formular.get("token", "").encode("utf-8")
    ):
        return fehlerseite("Lade die Seite neu und versuche es erneut.")

    try:
        return planeraktion_ausfuehren(datenbank_oeffnen(), formular)
    except OverflowError:
        return fehlerseite("Die eingegebene Zahl ist zu groß für die Datenbank.")
    except ValueError as fehler:
        return fehlerseite(str(fehler))
    except (KeyError, sqlite3.IntegrityError):
        return fehlerseite("Prüfe die Eingaben und gewählten Einträge.")
    except sqlite3.Error:
        current_app.logger.exception("Begegnungsdatenbank konnte nicht bearbeitet werden")
        return fehlerseite("Die Begegnungsdatenbank ist gerade nicht verfügbar.", 503)
