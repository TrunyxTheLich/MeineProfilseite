import secrets
from pathlib import Path

from flask import Flask, redirect, render_template, send_from_directory, url_for

from begegnungs_controller import begegnungen
from nsc_controller import nsc

PROJEKTORDNER = Path(__file__).resolve().parent
app = Flask(__name__)
app.secret_key = secrets.token_hex(32)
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
