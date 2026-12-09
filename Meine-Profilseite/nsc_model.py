import random
import sqlite3
from contextlib import closing
from pathlib import Path

DATENBANK = Path(__file__).resolve().parent / "daten" / "NSC Daten.db"


def nsc_wuerfeln(anzahl):
    with closing(sqlite3.connect(f"{DATENBANK.as_uri()}?mode=ro", uri=True)) as db:
        namen = db.execute("SELECT Vorname, Nachname FROM Namen ORDER BY id").fetchall()
        rassen = db.execute("SELECT Rassen FROM Rassen ORDER BY id").fetchall()

    vornamen = [vorname.strip() for vorname, _ in namen if vorname and vorname.strip()]
    nachnamen = [nachname.strip() for _, nachname in namen if nachname and nachname.strip()]
    rassen = [rasse.strip() for (rasse,) in rassen if rasse and rasse.strip()]
    if not (vornamen and nachnamen and rassen):
        return []

    return [
        (f"{random.choice(vornamen)} {random.choice(nachnamen)}", random.choice(rassen))
        for _ in range(anzahl)
    ]
