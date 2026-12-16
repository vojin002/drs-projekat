from datetime import datetime

import pytest

from app.extensions import db
from app.models import Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

URL = '/api/lokacije'


def napravi_lokacije(autor, *nazivi, **izmene):
    """Upisuje lokacije direktno u bazu, redom kojim su nazivi navedeni."""
    for naziv in nazivi:
        podaci = ispravni_podaci(naziv=naziv)
        del podaci['ribe']  # ribe su u veznoj tabeli, lista ih ne prikazuje
        db.session.add(Lokacija(**podaci, id_korisnika_objave=autor.id, **izmene))
        db.session.commit()


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def zaglavlja(napravi_korisnika, token_za):
    """Zaglavlje prijavljenog ribolovca."""
    return zaglavlje(token_za(napravi_korisnika()))


def nazivi(odg):
    return [lokacija['naziv'] for lokacija in odg.get_json()['lokacije']]


def test_prazna_lista(client, zaglavlja):
    odg = client.get(URL, headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'lokacije': [], 'stranica': 1, 'po_stranici': 20, 'ukupno': 0, 'broj_stranica': 0}


def test_najnovija_je_prva(client, zaglavlja, autor):
    napravi_lokacije(autor, 'Novija', datum_objavljivanja=datetime(2026, 5, 1))
    napravi_lokacije(autor, 'Starija', datum_objavljivanja=datetime(2026, 1, 1))

    assert nazivi(client.get(URL, headers=zaglavlja)) == ['Novija', 'Starija']


def test_stranice(client, zaglavlja, autor):
    napravi_lokacije(autor, 'A', 'B', 'C', 'D', 'E', datum_objavljivanja=datetime(2026, 1, 1))

    prva = client.get(f'{URL}?po_stranici=2', headers=zaglavlja)
    treca = client.get(f'{URL}?po_stranici=2&stranica=3', headers=zaglavlja)
    cetvrta = client.get(f'{URL}?po_stranici=2&stranica=4', headers=zaglavlja)

    assert nazivi(prva) == ['E', 'D']  # isti datum: novija po id-ju je prva
    assert nazivi(treca) == ['A']
    assert nazivi(cetvrta) == []
    assert prva.get_json()['ukupno'] == 5
    assert prva.get_json()['broj_stranica'] == 3


def test_podrazumevano_20_po_stranici(client, zaglavlja, autor):
    napravi_lokacije(autor, *[f'Lokacija {i}' for i in range(21)])

    odg = client.get(URL, headers=zaglavlja)

    assert len(odg.get_json()['lokacije']) == 20
    assert odg.get_json()['broj_stranica'] == 2


@pytest.mark.parametrize('upit, polje', [
    ('stranica=0', 'stranica'),
    ('stranica=-1', 'stranica'),
    ('stranica=abc', 'stranica'),
    ('stranica=', 'stranica'),
    ('stranica=99999999999999999999', 'stranica'),
    ('po_stranici=0', 'po_stranici'),
    ('po_stranici=101', 'po_stranici'),
    ('strana=2', 'strana'),
])
def test_neispravni_parametri(client, zaglavlja, upit, polje):
    odg = client.get(f'{URL}?{upit}', headers=zaglavlja)

    assert odg.status_code == 400
    assert polje in odg.get_json()['fields']


def test_bez_prijave_401(client):
    assert client.get(URL).status_code == 401
