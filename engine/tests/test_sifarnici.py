import pytest

from app.extensions import db
from app.models import Oznaka, Riba
from tests.conftest import zaglavlje

# (adresa, model) za oba šifarnika; isti testovi važe za oba
SIFARNICI = [('/api/ribe', Riba), ('/api/oznake', Oznaka)]


@pytest.mark.parametrize('url, model', SIFARNICI)
def test_lista_je_po_abecedi(client, napravi_korisnika, token_za, url, model):
    # Bez slova sa kvačicama: MySQL sortira Š kao S, pa za njih redosled
    # ne prati srpsku azbuku (to za prikaz rešava klijent).
    for vrsta in ['Som', 'Amur', 'Karaš']:
        db.session.add(model(vrsta=vrsta))
    db.session.commit()

    odg = client.get(url, headers=zaglavlje(token_za(napravi_korisnika())))

    assert odg.status_code == 200
    telo = odg.get_json()
    assert [stavka['vrsta'] for stavka in telo] == ['Amur', 'Karaš', 'Som']
    assert set(telo[0]) == {'id', 'vrsta'}


@pytest.mark.parametrize('url, model', SIFARNICI)
def test_prazna_lista(client, napravi_korisnika, token_za, url, model):
    odg = client.get(url, headers=zaglavlje(token_za(napravi_korisnika())))

    assert odg.status_code == 200
    assert odg.get_json() == []


@pytest.mark.parametrize('url, model', SIFARNICI)
def test_bez_prijave_401(client, url, model):
    odg = client.get(url)

    assert odg.status_code == 401
