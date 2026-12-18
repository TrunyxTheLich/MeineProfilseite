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

CREATE TABLE IF NOT EXISTS campaigns (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    notes TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS campaign_characters (
    id INTEGER PRIMARY KEY,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    level INTEGER NOT NULL CHECK (level BETWEEN 1 AND 20)
);
CREATE INDEX IF NOT EXISTS campaign_characters_campaign_id
    ON campaign_characters(campaign_id);

CREATE TABLE IF NOT EXISTS campaign_encounters (
    encounter_id INTEGER PRIMARY KEY REFERENCES encounters(id) ON DELETE CASCADE,
    campaign_id INTEGER NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE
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
            version = verbindung.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                with verbindung:
                    verbindung.executescript("BEGIN IMMEDIATE;\n" + TABELLENSCHEMA)
                    self._cr_schema_aktualisieren(verbindung)
                    verbindung.execute("PRAGMA user_version = 1")
        finally:
            verbindung.close()


    @staticmethod
    def _cr_schema_aktualisieren(verbindung):
        spalten = verbindung.execute("PRAGMA table_info(monster_challenge)").fetchall()
        for spalte in spalten:
            if spalte[1] == "experience":
                verbindung.execute("ALTER TABLE monster_challenge DROP COLUMN experience")
                break


    def monster_anlegen(
        self, name, trefferpunkte, ruestungsklasse, grad=None, *, angriffe=(), gegenstaende=()
    ):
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
                for angriffsname, bonus, wurf in angriffe:
                    angriffsname, bonus, wurf = self._angriffswerte_pruefen(angriffsname, bonus, wurf)
                    verbindung.execute(
                        "INSERT INTO attacks (monster_id, name, attack_bonus, damage_roll) VALUES (?, ?, ?, ?)",
                        (monster_id, angriffsname, bonus, wurf),
                    )
                for gegenstandsname, art, anzahl in gegenstaende:
                    gegenstandsname = self._gegenstandswerte_pruefen(gegenstandsname, art, anzahl)
                    verbindung.execute(
                        "INSERT INTO monster_items (monster_id, name, art, anzahl) VALUES (?, ?, ?, ?)",
                        (monster_id, gegenstandsname, art, anzahl),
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


    def charaktere_auflisten(self, kampagnen_id):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                "SELECT id, name, level FROM campaign_characters WHERE campaign_id = ? ORDER BY name, id",
                (kampagnen_id,),
            ).fetchall()
        finally:
            verbindung.close()

    def gruppenstufen_laden(self, begegnungs_id, charakter_ids=None):
        verbindung = self.datenbank_oeffnen()
        try:
            zeilen = verbindung.execute(
                """
                SELECT campaign_characters.id, campaign_characters.level
                FROM campaign_encounters
                JOIN campaign_characters USING (campaign_id)
                WHERE encounter_id = ?
                ORDER BY campaign_characters.name, campaign_characters.id
                """,
                (begegnungs_id,),
            ).fetchall()
        finally:
            verbindung.close()

        if charakter_ids is None:
            return [stufe for _, stufe in zeilen]

        stufen_nach_id = dict(zeilen)
        stufen = []
        for charakter_id in dict.fromkeys(charakter_ids):
            if charakter_id not in stufen_nach_id:
                raise ValueError("Ein ausgewählter Charakter gehört nicht zur Kampagne dieser Begegnung.")
            stufen.append(stufen_nach_id[charakter_id])
        return stufen

    def charakter_anlegen(self, kampagnen_id, name, stufe):
        name = self._charakterwerte_pruefen(name, stufe)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                verbindung.execute(
                    "INSERT INTO campaign_characters (campaign_id, name, level) VALUES (?, ?, ?)",
                    (kampagnen_id, name, stufe),
                )
        finally:
            verbindung.close()

    def charakter_bearbeiten(self, charakter_id, name, stufe):
        name = self._charakterwerte_pruefen(name, stufe)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "UPDATE campaign_characters SET name = ?, level = ? WHERE id = ?",
                    (name, stufe, charakter_id),
                )
                if ergebnis.rowcount == 0:
                    raise ValueError("Der Spielercharakter wurde nicht gefunden.")
        finally:
            verbindung.close()

    def charakter_loeschen(self, charakter_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "DELETE FROM campaign_characters WHERE id = ?", (charakter_id,)
                )
                if ergebnis.rowcount == 0:
                    raise ValueError("Der Spielercharakter wurde nicht gefunden.")
        finally:
            verbindung.close()

    @staticmethod
    def _charakterwerte_pruefen(name, stufe):
        name = name.strip()
        if not name:
            raise ValueError("Der Spielercharakter braucht einen Namen.")
        if type(stufe) is not int or not 1 <= stufe <= 20:
            raise ValueError("Die Charakterstufe muss zwischen 1 und 20 liegen.")
        return name

    def kampagnen_auflisten(self):
        verbindung = self.datenbank_oeffnen()
        try:
            return verbindung.execute(
                "SELECT id, name, notes FROM campaigns ORDER BY name, id"
            ).fetchall()
        finally:
            verbindung.close()

    def kampagne_anlegen(self, name, notizen):
        name = self._kampagnenname_pruefen(name)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "INSERT INTO campaigns (name, notes) VALUES (?, ?)", (name, notizen)
                )
                return ergebnis.lastrowid
        finally:
            verbindung.close()

    def kampagne_bearbeiten(self, kampagnen_id, name, notizen):
        name = self._kampagnenname_pruefen(name)
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute(
                    "UPDATE campaigns SET name = ?, notes = ? WHERE id = ?",
                    (name, notizen, kampagnen_id),
                )
                if ergebnis.rowcount == 0:
                    raise ValueError("Die Kampagne wurde nicht gefunden.")
        finally:
            verbindung.close()

    @staticmethod
    def _kampagnenname_pruefen(name):
        name = name.strip()
        if not name:
            raise ValueError("Die Kampagne braucht einen Namen.")
        return name

    def kampagne_loeschen(self, kampagnen_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                ergebnis = verbindung.execute("DELETE FROM campaigns WHERE id = ?", (kampagnen_id,))
                if ergebnis.rowcount == 0:
                    raise ValueError("Die Kampagne wurde nicht gefunden.")
        finally:
            verbindung.close()

    def kampagnenzuordnungen_laden(self):
        verbindung = self.datenbank_oeffnen()
        try:
            return dict(verbindung.execute(
                "SELECT encounter_id, campaign_id FROM campaign_encounters"
            ).fetchall())
        finally:
            verbindung.close()

    def begegnung_kampagne_zuordnen(self, begegnungs_id, kampagnen_id):
        verbindung = self.datenbank_oeffnen()
        try:
            with verbindung:
                if kampagnen_id is None:
                    verbindung.execute(
                        "DELETE FROM campaign_encounters WHERE encounter_id = ?", (begegnungs_id,)
                    )
                else:
                    verbindung.execute(
                        """
                        INSERT INTO campaign_encounters (encounter_id, campaign_id)
                        VALUES (?, ?)
                        ON CONFLICT (encounter_id) DO UPDATE SET campaign_id = excluded.campaign_id
                        """,
                        (begegnungs_id, kampagnen_id),
                    )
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
