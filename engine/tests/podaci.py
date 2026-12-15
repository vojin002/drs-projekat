"""Zajednički test podaci."""


def ispravni_podaci(**izmene):
    """Ispravan unos za lokaciju; test menja samo ono što proverava."""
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
    }
    podaci.update(izmene)
    return podaci
