"""Rute lokacija koje primaju JSON: telo koje nije JSON daje 400, kao u ostalim modulima."""
import pytest

from app.extensions import db
from app.models import Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

PORUKA = {'error': 'Telo zahteva mora biti JSON.'}


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def lokacija(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


@pytest.mark.parametrize('metoda, putanja, ko', [
    ('PUT', '', 'autor'),
    ('POST', '/komentari', 'ribolovac'),
    ('PUT', '/ocena', 'ribolovac'),
])
@pytest.mark.parametrize('telo, tip', [
    ('ovo nije json', 'text/plain'),
    ('ovo nije json', 'application/json'),  # pokvaren JSON
    ('', 'application/json'),  # prazno telo
])
def test_telo_nije_json_400(client, napravi_korisnika, token_za, autor, lokacija, metoda, putanja, ko, telo, tip):
    korisnik = autor if ko == 'autor' else napravi_korisnika()

    odg = client.open(f'/api/lokacije/{lokacija.id}{putanja}', method=metoda, data=telo,
                      content_type=tip, headers=zaglavlje(token_za(korisnik)))

    assert odg.status_code == 400
    assert odg.get_json() == PORUKA
