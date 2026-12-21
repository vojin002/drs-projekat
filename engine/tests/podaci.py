"""Zajednički test podaci."""
from app.extensions import db
from app.models import Oznaka, Riba


def ispravni_podaci(**izmene):
    """Ispravan unos za lokaciju; test menja samo ono što proverava.

    Id ribe (1) ne mora da postoji u bazi: proverava ga samo server pri snimanju,
    pa testovi ruta šalju ribe koje su napravili sami.
    """
    podaci = {
        'naziv': 'Dunav kod Banatske Palanke',
        'geo_sirina': 44.83,
        'geo_duzina': 21.34,
        'tip_vode': 'reka',
        'preporucena_sezona': 'leto',
        'doba_dana': 'jutro',
        'tezina_ribolova': 'srednji',
        'preporuceno_trajanje_izleta_u_satima': 6,
        'broj_ribolovaca': 2,
        'oprema_i_mamci': 'Feeder štap, crvi',
        'koraci_tehnika': 'Zabaciti uz ivicu struje i čekati.',
        'ribe': [1],
    }
    podaci.update(izmene)
    return podaci


def napravi_stavke(model, *vrste):
    """Upisuje ribe ili oznake u bazu i vraća ih."""
    stavke = [model(vrsta=vrsta) for vrsta in vrste]
    db.session.add_all(stavke)
    db.session.commit()
    return stavke


def napravi_ribe(*vrste):
    return napravi_stavke(Riba, *vrste)


def napravi_oznake(*vrste):
    return napravi_stavke(Oznaka, *vrste)
