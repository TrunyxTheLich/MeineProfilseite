import os
import secrets
from pathlib import Path

from flask import Flask, redirect, render_template, send_from_directory, url_for

from begegnungs_controller import begegnungen
from konten_controller import erster_admin_anlegen, formular_token, konten
from nsc_controller import nsc

PROJEKTORDNER = Path(__file__).resolve().parent
app = Flask(__name__, instance_path=str(PROJEKTORDNER / "instance"))
app.secret_key = os.environ.get("PROFIL_SECRET_KEY") or secrets.token_hex(32)
app.config["PLANER_DATENORDNER"] = Path(app.instance_path) / "planer"
app.jinja_env.globals["formular_token"] = formular_token
app.register_blueprint(konten)
app.cli.add_command(erster_admin_anlegen)
app.register_blueprint(nsc)
app.register_blueprint(begegnungen)


@app.get("/index.html")
@app.get("/")
def profil():
    return render_template("index.html")


@app.get("/style.css")
def profil_css():
    return send_from_directory(PROJEKTORDNER, "style.css")


@app.get("/JavaScript.js")
def profil_javascript():
    return send_from_directory(PROJEKTORDNER, "JavaScript.js")


@app.get("/nsc/")
def nsc_mit_schraegstrich():
    return redirect(url_for("nsc.generator"))


if __name__ == "__main__":
    app.run(port=5001)
