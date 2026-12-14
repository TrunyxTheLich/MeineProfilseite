import sqlite3

from flask import Blueprint, current_app, render_template, request

from nsc_model import nsc_wuerfeln

nsc = Blueprint("nsc", __name__)


def generatorseite(anzahl=1, ergebnisse=(), fehler=None, status=200):
    return render_template(
        "nsc.html", anzahl=anzahl, ergebnisse=ergebnisse, fehler=fehler
    ), status


@nsc.get("/nsc")
def generator():
    return generatorseite()


@nsc.post("/nsc")
def generator_wuerfeln():
    anzahl = request.form.get("anzahl", type=int)
    if anzahl is None or not 1 <= anzahl <= 1000:
        return generatorseite(
            fehler="Gib eine Anzahl zwischen 1 und 1000 ein.", status=400
        )

    try:
        ergebnisse = nsc_wuerfeln(anzahl)
    except sqlite3.Error:
        current_app.logger.exception("NSC-Datenbank konnte nicht gelesen werden")
        return generatorseite(
            anzahl, fehler="Die NSC-Datenbank ist gerade nicht verfügbar.", status=503
        )

    if not ergebnisse:
        return generatorseite(
            anzahl, fehler="In der Datenbank fehlen Vornamen, Nachnamen oder Rassen.",
            status=503,
        )

    return generatorseite(anzahl, ergebnisse)
