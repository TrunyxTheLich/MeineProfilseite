from fractions import Fraction



def cr_lesen(eingabe):
    text = str(eingabe).strip().replace(",", ".")
    try:
        grad = Fraction(text)
    except (ValueError, ZeroDivisionError):
        raise ValueError("Erlaubte CR sind 0, 1/8, 1/4, 1/2 und 1 bis 30.") from None

    if grad in (Fraction(1, 8), Fraction(1, 4), Fraction(1, 2)):
        return grad
    if grad.denominator == 1 and 0 <= grad <= 30:
        return grad
    raise ValueError("Erlaubte CR sind 0, 1/8, 1/4, 1/2 und 1 bis 30.")


def schwierigkeit_berechnen(stufen, monsterwerte):
    if not stufen:
        raise ValueError("Gib pro Gruppenmitglied eine Stufe von 1 bis 20 ein.")
    for stufe in stufen:
        if type(stufe) is not int or not 1 <= stufe <= 20:
            raise ValueError("Gib pro Gruppenmitglied eine Stufe von 1 bis 20 ein.")
    if not monsterwerte:
        raise ValueError("Die Begegnung hat keine Monster.")

    richtwert = Fraction(sum(stufen), 4)
    gesamt_cr = Fraction(0)
    hoechster_cr = Fraction(0)
    for grad, anzahl in monsterwerte:
        monster_cr = cr_lesen(grad)
        gesamt_cr += monster_cr * anzahl
        hoechster_cr = max(hoechster_cr, monster_cr)

    untergrenze_mittel = richtwert / 2
    obergrenze_schwer = richtwert * Fraction(3, 2)
    if gesamt_cr < untergrenze_mittel:
        schwierigkeit = "Leicht"
    elif gesamt_cr <= richtwert:
        schwierigkeit = "Mittel"
    elif gesamt_cr <= obergrenze_schwer:
        schwierigkeit = "Schwer"
    else:
        schwierigkeit = "Sehr schwer"

    return schwierigkeit, gesamt_cr, richtwert, hoechster_cr
