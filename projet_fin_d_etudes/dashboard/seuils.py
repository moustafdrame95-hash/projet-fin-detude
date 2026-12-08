"""Seuils d'alerte (mêmes valeurs que le firmware de l'ESP32 et le Tableau 6 du mémoire)."""

NORMAL, ATTENTION, CRITIQUE = "normal", "attention", "critique"


def niveau_temp(t):
    if t is None:
        return NORMAL
    if t >= 38.5 or t < 35.0:
        return CRITIQUE
    if t >= 37.6 or t < 36.0:
        return ATTENTION
    return NORMAL


def niveau_bpm(b):
    if b is None:
        return NORMAL
    if b < 50 or b > 120:
        return CRITIQUE
    if b < 60 or b > 100:
        return ATTENTION
    return NORMAL


def niveau_spo2(s):
    if s is None:
        return NORMAL
    if s <= 90:
        return CRITIQUE
    if s <= 94:
        return ATTENTION
    return NORMAL


def niveaux(temp, bpm, spo2):
    return {
        "temperature": niveau_temp(temp),
        "bpm": niveau_bpm(bpm),
        "spo2": niveau_spo2(spo2),
    }


def evaluer(temp, bpm, spo2):
    """Liste (paramètre, niveau, valeur) des valeurs hors plage normale."""
    resultats = []
    for nom, val, fonction in (("temperature", temp, niveau_temp),
                               ("bpm", bpm, niveau_bpm),
                               ("spo2", spo2, niveau_spo2)):
        niveau = fonction(val)
        if niveau != NORMAL:
            resultats.append((nom, niveau, val))
    return resultats
