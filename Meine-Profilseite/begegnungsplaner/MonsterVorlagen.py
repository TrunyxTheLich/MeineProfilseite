import random

MONSTERVORLAGEN = {
    "untoter": {
        "titel": "Untoter",
        "namen": ("Knochenspeer", "Grabwache", "Klappernder Wächter"),
        "trefferpunkte": (9, 14),
        "ruestungsklasse": (11, 13),
        "cr": "1/4",
        "angriffe": (("Rostiger Speer", 3, "1W6+1"),),
        "gegenstaende": (("Rostiger Speer", "ausruestung", 1), ("Grabsiegel", "beute", 1)),
    },
    "bestie": {
        "titel": "Bestie",
        "namen": ("Waldhetzer", "Dornwolf", "Nebeljäger"),
        "trefferpunkte": (8, 13),
        "ruestungsklasse": (11, 13),
        "cr": "1/4",
        "angriffe": (("Biss", 4, "1W6+2"), ("Klaue", 3, "1W4+1")),
        "gegenstaende": (("Fell", "beute", 1),),
    },
    "bandit": {
        "titel": "Bandit",
        "namen": ("Wegelagerer", "Pfadräuberin", "Schmuggler"),
        "trefferpunkte": (7, 12),
        "ruestungsklasse": (11, 13),
        "cr": "1/8",
        "angriffe": (("Kurzschwert", 3, "1W6+1"),),
        "gegenstaende": (("Kurzschwert", "ausruestung", 1), ("Silbermünze", "beute", 2)),
    },
}


def monster_wuerfeln(vorlagenname):
    vorlage = MONSTERVORLAGEN.get(vorlagenname)
    if vorlage is None:
        raise ValueError("Wähle eine gültige Monstervorlage.")

    minimale_tp, maximale_tp = vorlage["trefferpunkte"]
    minimale_rk, maximale_rk = vorlage["ruestungsklasse"]
    return {
        "vorlage": vorlagenname,
        "name": random.choice(vorlage["namen"]),
        "tp": random.randint(minimale_tp, maximale_tp),
        "rk": random.randint(minimale_rk, maximale_rk),
        "cr": vorlage["cr"],
        "angriffe": vorlage["angriffe"],
        "gegenstaende": vorlage["gegenstaende"],
    }

def zufallsbegegnung_wuerfeln():
    vorlagen = random.sample(list(MONSTERVORLAGEN), random.randint(1, 3))
    gegner = []
    for vorlage in vorlagen:
        monster = monster_wuerfeln(vorlage)
        gegner.append((random.randint(1, 3), monster))
    return gegner
