import secrets
import sqlite3
from contextlib import closing
from pathlib import Path

import click

from flask import Blueprint, abort, current_app, redirect, render_template, request, session, url_for
from flask.cli import with_appcontext
from werkzeug.security import check_password_hash, generate_password_hash

konten = Blueprint("konten", __name__)


def kontendatenbank_oeffnen():
    ordner = Path(current_app.config["PLANER_DATENORDNER"])
    ordner.mkdir(parents=True, exist_ok=True)
    verbindung = sqlite3.connect(ordner / "Konten.db")
    try:
        version = verbindung.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            kontenschema_aktualisieren(verbindung)
    except sqlite3.Error:
        verbindung.close()
        raise
    return verbindung


def kontenschema_aktualisieren(verbindung):
    with verbindung:
        verbindung.execute("BEGIN IMMEDIATE")
        verbindung.execute("""
            CREATE TABLE IF NOT EXISTS konten (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL UNIQUE COLLATE NOCASE,
                passwort_hash TEXT NOT NULL,
                rolle TEXT NOT NULL DEFAULT 'nutzer' CHECK (rolle IN ('admin', 'nutzer'))
            )
        """)
        spalten = verbindung.execute("PRAGMA table_info(konten)").fetchall()
        if "rolle" not in [spalte[1] for spalte in spalten]:
            verbindung.execute(
                "ALTER TABLE konten ADD COLUMN rolle TEXT NOT NULL DEFAULT 'nutzer' "
                "CHECK (rolle IN ('admin', 'nutzer'))"
            )
        verbindung.execute("PRAGMA user_version = 1")


def formular_token():
    if "formular_token" not in session:
        session["formular_token"] = secrets.token_urlsafe(24)
    return session["formular_token"]


def token_gueltig():
    token = session.get("formular_token", "")
    eingabe = request.form.get("token", "")
    return bool(token) and secrets.compare_digest(token.encode(), eingabe.encode())


@konten.route("/anmelden", methods=["GET", "POST"])
def anmelden():
    fehler = None
    if request.method == "POST":
        if not token_gueltig():
            fehler = "Lade das Formular neu und versuche es erneut."
        else:
            name = request.form.get("name", "").strip()
            passwort = request.form.get("passwort", "")
            with closing(kontendatenbank_oeffnen()) as verbindung:
                konto = verbindung.execute(
                    "SELECT id, name, passwort_hash, rolle FROM konten WHERE name = ?", (name,)
                ).fetchone()
            if konto and len(passwort) <= 128 and check_password_hash(konto[2], passwort):
                session.clear()
                session["konto_id"], session["kontoname"] = konto[:2]
                session["rolle"] = konto[3]
                return redirect(url_for("begegnungen.planer"), code=303)
            fehler = "Name oder Passwort stimmt nicht."
    return render_template("konto.html", registrierung=False, fehler=fehler)


def konto_speichern(verbindung, name, passwort, rolle):
    if not 2 <= len(name) <= 40 or not 8 <= len(passwort) <= 128:
        raise ValueError("Der Name braucht 2 bis 40 Zeichen und das Passwort 8 bis 128 Zeichen.")
    if rolle not in ("admin", "nutzer"):
        raise ValueError("Wähle eine gültige Rolle.")
    passwort_hash = generate_password_hash(passwort)
    try:
        verbindung.execute(
            "INSERT INTO konten (name, passwort_hash, rolle) VALUES (?, ?, ?)",
            (name, passwort_hash, rolle),
        )
    except sqlite3.IntegrityError:
        raise ValueError("Dieser Name ist bereits vergeben.") from None


def ist_admin():
    konto_id = session.get("konto_id")
    if konto_id is None:
        return False
    with closing(kontendatenbank_oeffnen()) as verbindung:
        konto = verbindung.execute("SELECT rolle FROM konten WHERE id = ?", (konto_id,)).fetchone()
    return konto is not None and konto[0] == "admin"


@konten.route("/konten/anlegen", methods=["GET", "POST"])
def konto_anlegen():
    if not ist_admin():
        abort(403)

    fehler = None
    if request.method == "POST":
        if not token_gueltig():
            fehler = "Lade das Formular neu und versuche es erneut."
        else:
            name = request.form.get("name", "").strip()
            passwort = request.form.get("passwort", "")
            rolle = request.form.get("rolle", "")
            try:
                with closing(kontendatenbank_oeffnen()) as verbindung, verbindung:
                    konto_speichern(verbindung, name, passwort, rolle)
            except ValueError as ausnahme:
                fehler = str(ausnahme)
            else:
                return redirect(url_for("konten.konto_anlegen", erstellt=1), code=303)
    return render_template("konto.html", registrierung=True, fehler=fehler)


@click.command("admin-anlegen")
@click.option("--name", prompt="Benutzername")
@click.password_option("--passwort", prompt="Passwort")
@with_appcontext
def erster_admin_anlegen(name, passwort):
    try:
        with closing(kontendatenbank_oeffnen()) as verbindung, verbindung:
            verbindung.execute("BEGIN IMMEDIATE")
            admin = verbindung.execute("SELECT 1 FROM konten WHERE rolle = 'admin'").fetchone()
            if admin is not None:
                raise ValueError("Weitere Konten können im Adminbereich angelegt werden.")
            konto_speichern(verbindung, name.strip(), passwort, "admin")
    except ValueError as ausnahme:
        raise click.ClickException(str(ausnahme)) from None
    click.echo("Admin-Konto erstellt.")


@konten.post("/abmelden")
def abmelden():
    if not token_gueltig():
        return "Lade die Seite neu und versuche es erneut.", 400
    session.clear()
    return redirect(url_for("begegnungen.planer"), code=303)
