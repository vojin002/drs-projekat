import pytest

from app.extensions import db
from app.models import Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

URL = '/api/lokacije'


def napravi_lokaciju(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def lokacija(autor):
    return napravi_lokaciju(autor)


@pytest.fixture
def zaglavlja(napravi_korisnika, token_za):
    """Zaglavlje prijavljenog ribolovca."""
    return zaglavlje(token_za(napravi_korisnika()))


def moje(client, lokacija, zaglavlja):
    return client.get(f'{URL}/{lokacija.id}/moje', headers=zaglavlja)


def test_bez_ocene_i_omiljene(client, zaglavlja, lokacija):
    odg = moje(client, lokacija, zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'ocena': None, 'omiljena': False}


def test_posle_ocene_i_omiljene(client, zaglavlja, lokacija):
    client.put(f'{URL}/{lokacija.id}/ocena', json={'ocena': 4}, headers=zaglavlja)
    client.put(f'{URL}/{lokacija.id}/omiljena', headers=zaglavlja)

    assert moje(client, lokacija, zaglavlja).get_json() == {'ocena': 4, 'omiljena': True}


def test_posle_uklanjanja_iz_omiljenih(client, zaglavlja, lokacija):
    client.put(f'{URL}/{lokacija.id}/omiljena', headers=zaglavlja)
    client.delete(f'{URL}/{lokacija.id}/omiljena', headers=zaglavlja)

    assert moje(client, lokacija, zaglavlja).get_json()['omiljena'] is False


def test_tudje_ocene_i_omiljene_se_ne_vide(client, zaglavlja, lokacija, napravi_korisnika, token_za):
    drugi = zaglavlje(token_za(napravi_korisnika()))
    client.put(f'{URL}/{lokacija.id}/ocena', json={'ocena': 2}, headers=drugi)
    client.put(f'{URL}/{lokacija.id}/omiljena', headers=drugi)

    assert moje(client, lokacija, zaglavlja).get_json() == {'ocena': None, 'omiljena': False}


def test_druga_lokacija_se_ne_mesa(client, zaglavlja, lokacija, autor):
    druga = napravi_lokaciju(autor)
    client.put(f'{URL}/{druga.id}/ocena', json={'ocena': 5}, headers=zaglavlja)
    client.put(f'{URL}/{druga.id}/omiljena', headers=zaglavlja)

    assert moje(client, lokacija, zaglavlja).get_json() == {'ocena': None, 'omiljena': False}


def test_nepostojeca_lokacija_404(client, zaglavlja):
    assert client.get(f'{URL}/999999/moje', headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, lokacija):
    assert moje(client, lokacija, {}).status_code == 401
