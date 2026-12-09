from pathlib import Path

from flask import Flask, redirect, send_from_directory, url_for

from nsc_controller import nsc

PROJEKTORDNER = Path(__file__).resolve().parent
app = Flask(__name__)
app.register_blueprint(nsc)


@app.get("/")
@app.get("/index.html")
def profil():
    return send_from_directory(PROJEKTORDNER, "index.html")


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
