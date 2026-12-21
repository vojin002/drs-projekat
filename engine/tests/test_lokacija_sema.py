from decimal import Decimal

import pytest
from marshmallow import ValidationError

from app.lokacije.sema import LokacijaSema
from app.models.enums import TipVode
from tests.podaci import ispravni_podaci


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


@pytest.mark.parametrize('vrednost', [None, '', '   '])
def test_koraci_su_obavezni(vrednost):
    assert greske_za(ispravni_podaci(koraci_tehnika=vrednost))['koraci_tehnika'] == ['Polje je obavezno.']


def test_koraci_ne_smeju_da_nedostaju():
    podaci = ispravni_podaci()
    del podaci['koraci_tehnika']
    assert greske_za(podaci)['koraci_tehnika'] == ['Polje je obavezno.']


def test_predugacki_koraci():
    assert 'koraci_tehnika' in greske_za(ispravni_podaci(koraci_tehnika='a' * 5001))


def test_oznake_podrazumevano_prazna_lista():
    assert LokacijaSema().load(ispravni_podaci())['oznake'] == []


def test_ribe_su_obavezne():
    podaci = ispravni_podaci()
    del podaci['ribe']

    assert greske_za(podaci)['ribe'] == ['Polje je obavezno.']


@pytest.mark.parametrize('polje', ['ribe', 'oznake'])
@pytest.mark.parametrize('vrednost', ['Som', [1, 1], ['a'], [1.5], [0], [-3], [None], list(range(1, 52))])
def test_neispravna_lista_id(polje, vrednost):
    assert polje in greske_za(ispravni_podaci(**{polje: vrednost}))


def test_ribe_ne_mogu_biti_prazna_lista():
    assert 'ribe' in greske_za(ispravni_podaci(ribe=[]))


def test_klijent_ne_moze_da_zada_autora():
    greske = greske_za(ispravni_podaci(id_korisnika_objave=99))

    assert greske['id_korisnika_objave'] == ['Nepoznato polje.']
