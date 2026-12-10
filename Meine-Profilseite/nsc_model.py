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


def nsc_wuerfeln(anzahl):
    with closing(sqlite3.connect(f"{DATENBANK.as_uri()}?mode=ro", uri=True)) as db:
        namen = db.execute("SELECT Vorname, Nachname FROM Namen ORDER BY id").fetchall()
        rassen = db.execute("SELECT Rassen FROM Rassen ORDER BY id").fetchall()

    # Beide Versionen lesen die Professionen aus derselben Datei, wenn sie nebeneinander liegen.
    professionsdatenbank = DESKTOP_DATENBANK if DESKTOP_DATENBANK.is_file() else DATENBANK
    with closing(sqlite3.connect(f"{professionsdatenbank.as_uri()}?mode=ro", uri=True)) as db:
        zeilen = db.execute("SELECT name FROM profession ORDER BY id").fetchall()
    professionen = [name.strip() for (name,) in zeilen if name and name.strip()]
    if not professionen:
        professionen = ["Keine Profession eingetragen"]

    vornamen = [vorname.strip() for vorname, _ in namen if vorname and vorname.strip()]
    nachnamen = [nachname.strip() for _, nachname in namen if nachname and nachname.strip()]
    rassen = [rasse.strip() for (rasse,) in rassen if rasse and rasse.strip()]
    if not (vornamen and nachnamen and rassen):
        return []

    return [
        (
            f"{random.choice(vornamen)} {random.choice(nachnamen)}",
            random.choice(rassen),
            random.choice(professionen),
            werte_wuerfeln(),
        )
        for _ in range(anzahl)
    ]
