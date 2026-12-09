import sqlite3

from flask import Blueprint, current_app, render_template, request

from nsc_model import nsc_wuerfeln

nsc = Blueprint("nsc", __name__)


@nsc.route("/nsc", methods=["GET", "POST"])
def generator():
    anzahl = 1
    ergebnisse = []
    fehler = None
    status = 200

    if request.method == "POST":
        anzahl = request.form.get("anzahl", type=int)
        if anzahl is None or not 1 <= anzahl <= 1000:
            fehler = "Gib eine Anzahl zwischen 1 und 1000 ein."
            status = 400
        else:
            try:
                ergebnisse = nsc_wuerfeln(anzahl)
                if not ergebnisse:
                    fehler = "In der Datenbank fehlen Vornamen, Nachnamen oder Rassen."
                    status = 503
            except sqlite3.Error:
                current_app.logger.exception("NSC-Datenbank konnte nicht gelesen werden")
                fehler = "Die NSC-Datenbank ist gerade nicht verfügbar."
                status = 503

    return render_template(
        "nsc.html", anzahl=anzahl, ergebnisse=ergebnisse, fehler=fehler
    ), status
