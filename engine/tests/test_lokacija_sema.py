from decimal import Decimal

import pytest
from marshmallow import ValidationError

from app.lokacije.sema import LokacijaSema
from app.models.enums import TipVode


def ispravni_podaci(**izmene):
    """Ispravan unos; test menja samo ono što proverava."""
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


def greske_za(podaci):
    with pytest.raises(ValidationError) as greska:
        LokacijaSema().load(podaci)
    return greska.value.messages


def test_ispravan_unos():
    rezultat = LokacijaSema().load(ispravni_podaci())

    assert rezultat['tip_vode'] == TipVode.REKA
    assert rezultat['geo_sirina'] == Decimal('44.830000')


def test_prazan_unos_prijavljuje_sva_obavezna_polja():
    greske = greske_za({})

    assert set(greske) == set(ispravni_podaci())
    assert greske['naziv'] == ['Polje je obavezno.']


def test_naziv_od_samih_razmaka():
    assert 'naziv' in greske_za(ispravni_podaci(naziv='   '))


def test_predugacak_naziv():
    assert 'naziv' in greske_za(ispravni_podaci(naziv='a' * 101))


@pytest.mark.parametrize('polje, vrednost', [
    ('geo_sirina', 90.1),
    ('geo_sirina', -90.1),
    ('geo_duzina', 180.1),
    ('geo_duzina', -180.1),
    ('geo_sirina', 'abc'),
    ('geo_sirina', 'NaN'),
])
def test_neispravne_koordinate(polje, vrednost):
    assert polje in greske_za(ispravni_podaci(**{polje: vrednost}))


def test_granicne_koordinate_su_dozvoljene():
    LokacijaSema().load(ispravni_podaci(geo_sirina=-90, geo_duzina=180))


@pytest.mark.parametrize('vrednost', [0, -1, 2.5, 'dva', 101])
def test_neispravan_broj_ribolovaca(vrednost):
    assert 'broj_ribolovaca' in greske_za(ispravni_podaci(broj_ribolovaca=vrednost))


def test_nepostojeci_tip_vode():
    greske = greske_za(ispravni_podaci(tip_vode='bazen'))

    assert greske['tip_vode'][0].startswith('Dozvoljene vrednosti: reka')


def test_koraci_nisu_obavezni():
    LokacijaSema().load(ispravni_podaci(koraci_tehnika=None))


def test_klijent_ne_moze_da_zada_autora():
    greske = greske_za(ispravni_podaci(id_korisnika_objave=99))

    assert greske['id_korisnika_objave'] == ['Nepoznato polje.']
