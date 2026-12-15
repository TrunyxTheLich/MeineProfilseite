import secrets
import sqlite3

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for

from begegnungs_model import Begegnungsdatenbank, schwierigkeit_berechnen, testangriff_berechnen

begegnungen = Blueprint("begegnungen", __name__, url_prefix="/begegnungsplaner")


def datenbank_oeffnen():
    pfad = current_app.config.get("BEGEGNUNGSDATENBANK")
    datenbank = Begegnungsdatenbank(pfad) if pfad else Begegnungsdatenbank()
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


def seite_anzeigen(datenbank, ergebnis=None, bewertete_begegnung=None):
    if "begegnungs_token" not in session:
        session["begegnungs_token"] = secrets.token_urlsafe(24)

    return render_template(
        "begegnungsplaner.html",
        monsterliste=monsteruebersicht_laden(datenbank),
        begegnungsliste=datenbank.begegnungsuebersicht_laden(),
        token=session["begegnungs_token"],
        ergebnis=ergebnis,
        bewertete_begegnung=bewertete_begegnung,
    )


def fehlerseite(meldung, status=400):
    return render_template("begegnungsplaner.html", fehler=meldung), status


@begegnungen.get("")
def planer():
    try:
        return seite_anzeigen(datenbank_oeffnen())
    except sqlite3.Error:
        current_app.logger.exception("Begegnungsdatenbank konnte nicht geladen werden")
        return fehlerseite("Die Begegnungsdatenbank ist gerade nicht verfügbar.", 503)


def begegnung_auswerten(datenbank, nummer, stufen_text):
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

    stufen = []
    try:
        for stufe in stufen_text.split(","):
            stufen.append(int(stufe.strip()))
    except ValueError:
        raise ValueError("Gib die Stufen als ganze Zahlen ein, zum Beispiel 3,3,3,2.") from None
    schwierigkeit, gesamt, richtwert, hoechster = schwierigkeit_berechnen(stufen, gegner)
    return (
        f"CR-Sch\u00e4tzung (Hausregel): {schwierigkeit}",
        f"Gesamt-CR {gesamt} | Gruppenrichtwert {richtwert} | H\u00f6chster einzelner CR {hoechster}",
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


@begegnungen.post("")
def bearbeiten():
    formular = request.form
    token = session.get("begegnungs_token")
    if not token or not secrets.compare_digest(
        token.encode("utf-8"), formular.get("token", "").encode("utf-8")
    ):
        return fehlerseite("Lade die Seite neu und versuche es erneut.")

    try:
        datenbank = datenbank_oeffnen()
        if formular.get("aktion") == "testangriff":
            return seite_anzeigen(datenbank, testangriff_auswerten(formular))
        if formular.get("aktion") == "bewerten":
            begegnungs_id = int(formular["id"])
            ergebnis = begegnung_auswerten(datenbank, begegnungs_id, formular["stufen"])
            return seite_anzeigen(datenbank, ergebnis, bewertete_begegnung=begegnungs_id)

        speicheraktion_ausfuehren(datenbank, formular)
    except OverflowError:
        return fehlerseite("Die eingegebene Zahl ist zu groß für die Datenbank.")
    except ValueError as fehler:
        return fehlerseite(str(fehler))
    except (KeyError, sqlite3.IntegrityError):
        return fehlerseite("Prüfe die Eingaben und gewählten Einträge.")
    except sqlite3.Error:
        current_app.logger.exception("Begegnungsdatenbank konnte nicht bearbeitet werden")
        return fehlerseite("Die Begegnungsdatenbank ist gerade nicht verfügbar.", 503)

    return redirect(url_for("begegnungen.planer", _anchor=formular.get("abschnitt", "monster")), code=303)
