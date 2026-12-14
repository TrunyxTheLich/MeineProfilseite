import random
import sqlite3
from contextlib import closing
from pathlib import Path

PROJEKTORDNER = Path(__file__).resolve().parent
DATENBANK = PROJEKTORDNER / "daten" / "NSC Daten.db"
DESKTOP_DATENBANK = PROJEKTORDNER.parent / "NSC-Generator" / "NSC Daten.db"


def werte_wuerfeln():
    while True:
        werte = {
            "Stärke": random.randint(5, 20),
            "Geschicklichkeit": random.randint(5, 20),
            "Konstitution": random.randint(5, 20),
            "Intelligenz": random.randint(5, 20),
            "Weisheit": random.randint(5, 20),
            "Charisma": random.randint(5, 20),
        }
        # Bei einer zu hohen Summe würfeln wir alle sechs Werte neu.
        if sum(werte.values()) <= 81:
            return werte


def bereinigte_eintraege(eintraege):
    return [eintrag.strip() for eintrag in eintraege if eintrag and eintrag.strip()]


def namen_und_rassen_laden():
    with closing(sqlite3.connect(f"{DATENBANK.as_uri()}?mode=ro", uri=True)) as db:
        namen = db.execute("SELECT Vorname, Nachname FROM Namen ORDER BY id").fetchall()
        rassen = db.execute("SELECT Rassen FROM Rassen ORDER BY id").fetchall()

    vornamen = bereinigte_eintraege(vorname for vorname, _ in namen)
    nachnamen = bereinigte_eintraege(nachname for _, nachname in namen)
    return vornamen, nachnamen, bereinigte_eintraege(rasse for (rasse,) in rassen)


def professionen_laden():
    # Beide Versionen lesen die Professionen aus derselben Datei, wenn sie nebeneinander liegen.
    professionsdatenbank = DESKTOP_DATENBANK if DESKTOP_DATENBANK.is_file() else DATENBANK
    with closing(sqlite3.connect(f"{professionsdatenbank.as_uri()}?mode=ro", uri=True)) as db:
        zeilen = db.execute("SELECT name FROM profession ORDER BY id").fetchall()
    return bereinigte_eintraege(name for (name,) in zeilen) or ["Keine Profession eingetragen"]


def einzelnen_nsc_wuerfeln(vornamen, nachnamen, rassen, professionen):
    return (
        f"{random.choice(vornamen)} {random.choice(nachnamen)}",
        random.choice(rassen),
        random.choice(professionen),
        werte_wuerfeln(),
    )


def nsc_wuerfeln(anzahl):
    vornamen, nachnamen, rassen = namen_und_rassen_laden()
    professionen = professionen_laden()
    if not (vornamen and nachnamen and rassen):
        return []

    return [
        einzelnen_nsc_wuerfeln(vornamen, nachnamen, rassen, professionen)
        for _ in range(anzahl)
    ]
