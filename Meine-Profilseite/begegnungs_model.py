import sys
from pathlib import Path

PLANERORDNER = Path(__file__).resolve().parent.parent / "Encounterplaner"
sys.path.insert(0, str(PLANERORDNER))

from AngriffsBerechnung import testangriff_berechnen
from DatenbankBefehle import Begegnungsdatenbank
from SchwierigkeitsBerechnung import schwierigkeit_berechnen
