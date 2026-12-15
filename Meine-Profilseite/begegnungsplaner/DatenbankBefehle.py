import sqlite3
from pathlib import Path

from .AngriffsBerechnung import schadenswurf_lesen
from .SchwierigkeitsBerechnung import cr_lesen


DATENBANKPFAD = Path(__file__).resolve().parent.parent / "daten" / "Begegnungsdaten.db"

TABELLENSCHEMA = """
CREATE TABLE IF NOT EXISTS monsters (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    hit_points INTEGER NOT NULL CHECK (hit_points > 0),
    armor_class INTEGER NOT NULL CHECK (armor_class > 0)
);

CREATE TABLE IF NOT EXISTS encounters (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS encounter_monsters (
    encounter_id INTEGER NOT NULL REFERENCES encounters(id) ON DELETE CASCADE,
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (encounter_id, monster_id)
);

CREATE TABLE IF NOT EXISTS attacks (
    id INTEGER PRIMARY KEY,
    monster_id INTEGER NOT NULL REFERENCES monsters(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    attack_bonus INTEGER NOT NULL,
    damage_roll TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS attacks_monster_id ON attacks(monster_id);

CREATE TABLE IF NOT EXISTS monster_challenge (
    monster_id INTEGER PRIMARY KEY REFERENCES monsters(id) ON DELETE CASCADE,
    challenge_rating TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS monster_items (
    id INTEGER PRIMARY KEY,
    monster_id INTEGER NOT NULL REFERENCES monsters(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    art TEXT NOT NULL CHECK (art IN ('ausruestung', 'beute')),
    anzahl INTEGER NOT NULL CHECK (anzahl > 0)
);
CREATE INDEX IF NOT EXISTS monster_items_monster_id ON monster_items(monster_id);
"""


class Begegnungsdatenbank:
    def __init__(self, pfad = DATENBANKPFAD):
        self.pfad = Path(pfad).resolve()

    def datenbank_oeffnen(self):
        verbindung = sqlite3.connect(self.pfad)
        verbindung.execute("PRAGMA foreign_keys = ON")
        return verbindung


    def datenbank_initialisieren(self):
        verbindung = self.datenbank_oeffnen()
        try:
            verbindung.executescript(TABELLENSCHEMA)
            self._cr_schema_aktualisieren(verbindung)
        finally:
            verbindung.close()


    @staticmethod
    def _cr_schema_aktualisieren(verbindung):
        with verbindung:
            verbindung.execute("BEGIN IMMEDIATE")
            spalten = verbindung.execute("PRAGMA table_info(monster_challenge)").fetchall()
            for spalte in spalten:
                spaltenname = spalte[1]
                if spaltenname == "experience":
                    verbindung.execute("ALTER TABLE monster_challenge DROP COLUMN experience")
                    break


    def monster_anlegen(self, name, trefferpunkte, ruestungsklasse, grad=None):
        name = self._monsterwerte_pruefen(name, trefferpunkte, ruestungsklasse)
        if grad is not None:
            grad = str(cr_lesen(grad))

        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "INSERT INTO monsters (name, hit_points, armor_class) VALUES (?, ?, ?)",
                    (name, trefferpunkte, ruestungsklasse),
                )
                monster_id = ergebnis.lastrowid
                if grad is not None:
                    verbindung.execute(
                        "INSERT INTO monster_challenge (monster_id, challenge_rating) VALUES (?, ?)",
                        (monster_id, grad),
                    )
                return monster_id
        finally:
            verbindung.close()


    def monster_bearbeiten(
        self, monster_id, name, trefferpunkte, ruestungsklasse, grad=None
    ):
        name = self._monsterwerte_pruefen(name, trefferpunkte, ruestungsklasse)
        if grad is not None:
            grad = str(cr_lesen(grad))
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "UPDATE monsters SET name = ?, hit_points = ?, armor_class = ? WHERE id = ?",
                    (name, trefferpunkte, ruestungsklasse, monster_id),
                )
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Monster mit ID {monster_id} wurde nicht gefunden.")
                if grad is not None:
                    self._cr_speichern(verbindung, monster_id, grad)
        finally:
            verbindung.close()

    @staticmethod
    def _monsterwerte_pruefen(name, trefferpunkte, ruestungsklasse):
        name = name.strip()
        if not name:
            raise ValueError("Der Monstername darf nicht leer sein.")
        if type(trefferpunkte) is not int or trefferpunkte < 1:
            raise ValueError("Trefferpunkte müssen eine positive ganze Zahl sein.")
        if type(ruestungsklasse) is not int or ruestungsklasse < 1:
            raise ValueError("Die Rüstungsklasse muss eine positive ganze Zahl sein.")
        return name

    @staticmethod
    def _angriffswerte_pruefen(name, angriffsbonus, schadenswurf):
        name = name.strip()
        if not name:
            raise ValueError("Der Angriff braucht einen Namen.")
        if type(angriffsbonus) is not int:
            raise ValueError("Der Angriffsbonus muss eine ganze Zahl sein.")
        anzahl, seiten, zuschlag = schadenswurf_lesen(schadenswurf)
        schadenswurf = f"{anzahl}W{seiten}"
        if zuschlag:
            schadenswurf += f"{zuschlag:+d}"
        return name, angriffsbonus, schadenswurf

    def angriff_anlegen(self, monster_id, name, angriffsbonus, schadenswurf):
        name, angriffsbonus, schadenswurf = self._angriffswerte_pruefen(
            name, angriffsbonus, schadenswurf
        )
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "INSERT INTO attacks (monster_id, name, attack_bonus, damage_roll) VALUES (?, ?, ?, ?)",
                    (monster_id, name, angriffsbonus, schadenswurf),
                )
                return ergebnis.lastrowid
        finally:
            verbindung.close()

    def angriffe_auflisten(self, monster_id):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                "SELECT id, name, attack_bonus, damage_roll FROM attacks WHERE monster_id = ? ORDER BY name, id",
                (monster_id,),
            ).fetchall()
        finally:
            verbindung.close()

    def angriff_bearbeiten(self, angriff_id, name, angriffsbonus, schadenswurf):
        name, angriffsbonus, schadenswurf = self._angriffswerte_pruefen(
            name, angriffsbonus, schadenswurf
        )
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "UPDATE attacks SET name = ?, attack_bonus = ?, damage_roll = ? WHERE id = ?",
                    (name, angriffsbonus, schadenswurf, angriff_id),
                )
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Angriff mit ID {angriff_id} wurde nicht gefunden.")
        finally:
            verbindung.close()

    def angriff_loeschen(self, angriff_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute("DELETE FROM attacks WHERE id = ?", (angriff_id,))
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Angriff mit ID {angriff_id} wurde nicht gefunden.")
        finally:
            verbindung.close()

    def herausforderungsgrad_setzen(self, monster_id, grad):
        grad = str(cr_lesen(grad))
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                self._cr_speichern(verbindung, monster_id, grad)
        finally:
            verbindung.close()

    @staticmethod
    def _cr_speichern(verbindung, monster_id, grad):
        verbindung.execute(
            """
            INSERT INTO monster_challenge (monster_id, challenge_rating)
            VALUES (?, ?)
            ON CONFLICT (monster_id) DO UPDATE SET
                challenge_rating = excluded.challenge_rating
            """,
            (monster_id, grad),
        )


    def herausforderungsgrad_laden(self, monster_id):
        verbindung = self.datenbank_oeffnen()
        try:
            zeile = verbindung.execute(
                "SELECT challenge_rating FROM monster_challenge WHERE monster_id = ?",
                (monster_id,),
            ).fetchone()
            if zeile is None:
                return None
            return zeile[0]
        finally:
            verbindung.close()


    def herausforderungsgrade_auflisten(self):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                """
                SELECT monsters.id, monsters.name, challenge_rating
                FROM monsters
                LEFT JOIN monster_challenge ON monster_challenge.monster_id = monsters.id
                ORDER BY monsters.name, monsters.id
                """
            ).fetchall()
        finally:
            verbindung.close()

    def begegnungswerte_laden(self, begegnungs_id):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                """
                SELECT monsters.name, monster_challenge.challenge_rating, encounter_monsters.quantity
                FROM encounter_monsters
                JOIN monsters ON monsters.id = encounter_monsters.monster_id
                LEFT JOIN monster_challenge ON monster_challenge.monster_id = monsters.id
                WHERE encounter_monsters.encounter_id = ?
                ORDER BY monsters.name, monsters.id
                """,
                (begegnungs_id,),
            ).fetchall()
        finally:
            verbindung.close()

    @staticmethod
    def _gegenstandswerte_pruefen(name, art, anzahl):
        name = name.strip()
        if not name:
            raise ValueError("Der Gegenstand braucht einen Namen.")
        if art not in ("ausruestung", "beute"):
            raise ValueError("Wähle Ausrüstung oder Beute.")
        if type(anzahl) is not int or not 1 <= anzahl <= 2**63 - 1:
            raise ValueError("Die Anzahl muss eine positive ganze Zahl sein, die SQLite speichern kann.")
        return name

    def gegenstand_hinzufuegen(self, monster_id, name, art, anzahl):
        name = self._gegenstandswerte_pruefen(name, art, anzahl)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "INSERT INTO monster_items (monster_id, name, art, anzahl) VALUES (?, ?, ?, ?)",
                    (monster_id, name, art, anzahl),
                )
                return ergebnis.lastrowid
        finally:
            verbindung.close()

    def gegenstaende_auflisten(self, monster_id):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                """
                SELECT id, name, art, anzahl FROM monster_items
                WHERE monster_id = ?
                ORDER BY art, name, id
                """,
                (monster_id,),
            ).fetchall()
        finally:
            verbindung.close()

    def gegenstand_bearbeiten(self, gegenstands_id, name, art, anzahl):
        name = self._gegenstandswerte_pruefen(name, art, anzahl)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "UPDATE monster_items SET name = ?, art = ?, anzahl = ? WHERE id = ?",
                    (name, art, anzahl, gegenstands_id),
                )
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Gegenstand mit ID {gegenstands_id} wurde nicht gefunden.")
        finally:
            verbindung.close()

    def gegenstand_loeschen(self, gegenstands_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "DELETE FROM monster_items WHERE id = ?", (gegenstands_id,)
                )
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Gegenstand mit ID {gegenstands_id} wurde nicht gefunden.")
        finally:
            verbindung.close()


    def monster_auflisten(self):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                "SELECT id, name, hit_points, armor_class FROM monsters ORDER BY name, id"
            ).fetchall()
        finally:
            verbindung.close()


    def begegnung_anlegen(self, name, notizen = ""):
        name = self._begegnungsname_pruefen(name)

        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "INSERT INTO encounters (name, notes) VALUES (?, ?)", (name, notizen)
                )
                return ergebnis.lastrowid
        finally:
            verbindung.close()


    def begegnung_bearbeiten(self, begegnungs_id, name, notizen):
        name = self._begegnungsname_pruefen(name)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "UPDATE encounters SET name = ?, notes = ? WHERE id = ?",
                    (name, notizen, begegnungs_id),
                )
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Begegnung mit ID {begegnungs_id} wurde nicht gefunden.")
        finally:
            verbindung.close()

    @staticmethod
    def _begegnungsname_pruefen(name):
        name = name.strip()
        if not name:
            raise ValueError("Der Name der Begegnung darf nicht leer sein.")
        return name

    def begegnungen_auflisten(self):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                "SELECT id, name, notes FROM encounters ORDER BY name, id"
            ).fetchall()
        finally:
            verbindung.close()


    def monsteranzahl_setzen(self, begegnungs_id, monster_id, anzahl):
        if type(anzahl) is not int or anzahl < 1:
            raise ValueError("Die Anzahl muss eine positive ganze Zahl sein.")

        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                verbindung.execute(
                    """
                    INSERT INTO encounter_monsters (encounter_id, monster_id, quantity)
                    VALUES (?, ?, ?)
                    ON CONFLICT (encounter_id, monster_id)
                    DO UPDATE SET quantity = excluded.quantity
                    """,
                    (begegnungs_id, monster_id, anzahl),
                )
        finally:
            verbindung.close()


    def begegnungsmonster_auflisten(self, begegnungs_id):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                """
                SELECT monsters.id, monsters.name, monsters.hit_points,
                       monsters.armor_class, encounter_monsters.quantity
                FROM encounter_monsters
                JOIN monsters ON monsters.id = encounter_monsters.monster_id
                WHERE encounter_monsters.encounter_id = ?
                ORDER BY monsters.name, monsters.id
                """,
                (begegnungs_id,),
            ).fetchall()
        finally:
            verbindung.close()


    def monster_loeschen(self, monster_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                verbindung.execute(
                    "DELETE FROM encounter_monsters WHERE monster_id = ?", (monster_id,)
                )
                ergebnis = verbindung.execute("DELETE FROM monsters WHERE id = ?", (monster_id,))
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Monster mit ID {monster_id} wurde nicht gefunden.")
        finally:
            verbindung.close()

    def begegnung_loeschen(self, begegnungs_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "DELETE FROM encounters WHERE id = ?", (begegnungs_id,)
                )
                if ergebnis.rowcount == 0:
                    raise ValueError(f"Begegnung mit ID {begegnungs_id} wurde nicht gefunden.")
        finally:
            verbindung.close()

    def begegnungsuebersicht_laden(self):
        verbindung = self.datenbank_oeffnen()
        try:
            zeilen = verbindung.execute(
                """
                SELECT encounters.id, encounters.name, encounters.notes,
                       monsters.id, monsters.name, monsters.hit_points,
                       monsters.armor_class, encounter_monsters.quantity
                FROM encounters
                LEFT JOIN encounter_monsters ON encounter_monsters.encounter_id = encounters.id
                LEFT JOIN monsters ON monsters.id = encounter_monsters.monster_id
                ORDER BY encounters.name, encounters.id, monsters.name, monsters.id
                """
            ).fetchall()
        finally:
            verbindung.close()

        begegnungen = {}
        for begegnungs_id, name, notizen, monster_id, monstername, trefferpunkte, ruestungsklasse, anzahl in zeilen:
            if begegnungs_id not in begegnungen:
                begegnungen[begegnungs_id] = {
                    "id": begegnungs_id,
                    "name": name,
                    "notizen": notizen,
                    "monster": [],
                }
            if monster_id is not None:
                begegnungen[begegnungs_id]["monster"].append({
                    "id": monster_id,
                    "name": monstername,
                    "trefferpunkte": trefferpunkte,
                    "ruestungsklasse": ruestungsklasse,
                    "anzahl": anzahl,
                })

        return list(begegnungen.values())


_standarddatenbank = Begegnungsdatenbank()
datenbank_oeffnen = _standarddatenbank.datenbank_oeffnen
datenbank_initialisieren = _standarddatenbank.datenbank_initialisieren
monster_anlegen = _standarddatenbank.monster_anlegen
monster_auflisten = _standarddatenbank.monster_auflisten
begegnung_anlegen = _standarddatenbank.begegnung_anlegen
begegnungen_auflisten = _standarddatenbank.begegnungen_auflisten
monsteranzahl_setzen = _standarddatenbank.monsteranzahl_setzen
begegnungsmonster_auflisten = _standarddatenbank.begegnungsmonster_auflisten


if __name__ == "__main__":
    _standarddatenbank.datenbank_initialisieren()
    print(f"Datenbank bereit: {_standarddatenbank.pfad}")
