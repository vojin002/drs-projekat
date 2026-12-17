from datetime import datetime

import pytest

from app.extensions import db
from app.models import (
    DnevnikUlova,
    DodatnoOznacava,
    Komentar,
    Lokacija,
    Ocena,
    Omiljena,
    Oznaka,
    Pracenje,
    PripadaLokaciji,
    Riba,
)
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_oznake, napravi_ribe

URL = '/api/lokacije'

# Tabele u kojima postoje redovi vezani za lokaciju
VEZANE = [PripadaLokaciji, DodatnoOznacava, Ocena, Omiljena, Pracenje, Komentar, DnevnikUlova]


def broj(model):
    return db.session.query(model).count()


@pytest.fixture
def postavka(client, napravi_korisnika, token_za):
    """Autor sa jednom objavljenom lokacijom."""
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    som, = napravi_ribe('Som')
    besplatno, = napravi_oznake('Besplatno')
    zaglavlja = zaglavlje(token_za(autor))

    podaci = ispravni_podaci(ribe=[som.id], oznake=[besplatno.id])
    odg = client.post(URL, json=podaci, headers=zaglavlja)
    assert odg.status_code == 201

    id_lokacije = odg.get_json()['id']
    return {'url': f'{URL}/{id_lokacije}', 'id': id_lokacije, 'zaglavlja': zaglavlja, 'id_ribe': som.id}


def test_autor_brise_svoju_lokaciju(client, postavka):
    odg = client.delete(postavka['url'], headers=postavka['zaglavlja'])

    assert odg.status_code == 204
    assert client.get(postavka['url'], headers=postavka['zaglavlja']).status_code == 404
    assert broj(Lokacija) == 0


def test_brisanje_brise_i_sve_vezano(client, postavka, napravi_korisnika):
    ribolovac = napravi_korisnika()
    veza = {'id_korisnika': ribolovac.id, 'id_lokacije': postavka['id']}
    db.session.add_all([
        Ocena(vrednost=5, **veza),
        Omiljena(**veza),
        Pracenje(**veza),
        Komentar(naslov='Super', tekst='Odlično mesto', **veza),
        DnevnikUlova(tezina=3, duzina=60, datum_ulova=datetime(2026, 6, 1), id_ribe=postavka['id_ribe'], **veza),
    ])
    db.session.commit()
    assert all(broj(model) == 1 for model in VEZANE)

    client.delete(postavka['url'], headers=postavka['zaglavlja'])

    assert all(broj(model) == 0 for model in VEZANE)
    # šifarnici ostaju: briše se veza, a ne sama riba ili oznaka
    assert broj(Riba) == 1
    assert broj(Oznaka) == 1


@pytest.mark.parametrize('uloga', [Uloga.AUTOR, Uloga.ADMIN, Uloga.RIBOLOVAC])
def test_neko_drugi_ne_moze_da_obrise(client, postavka, napravi_korisnika, token_za, uloga):
    drugi = napravi_korisnika(uloga=uloga)

    odg = client.delete(postavka['url'], headers=zaglavlje(token_za(drugi)))

    assert odg.status_code == 403
    assert broj(Lokacija) == 1


def test_ponovljeno_brisanje_404(client, postavka):
    client.delete(postavka['url'], headers=postavka['zaglavlja'])

    odg = client.delete(postavka['url'], headers=postavka['zaglavlja'])

    assert odg.status_code == 404


def test_bez_prijave_401(client, postavka):
    odg = client.delete(postavka['url'])

    assert odg.status_code == 401
    assert broj(Lokacija) == 1
