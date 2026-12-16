import pytest

from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_oznake, napravi_ribe

URL = '/api/lokacije'


def objavi_lokaciju(client, napravi_korisnika, token_za, **izmene):
    """Autor objavljuje lokaciju preko API-ja; vraća njen odgovor (sa id-jem)."""
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    odg = client.post(URL, json=ispravni_podaci(**izmene), headers=zaglavlje(token_za(autor)))
    assert odg.status_code == 201
    return odg.get_json()


@pytest.mark.parametrize('uloga', [Uloga.RIBOLOVAC, Uloga.AUTOR, Uloga.ADMIN])
def test_svaka_uloga_vidi_detalje(client, napravi_korisnika, token_za, uloga):
    riba, = napravi_ribe('Som')
    oznaka, = napravi_oznake('Besplatno')
    objavljena = objavi_lokaciju(client, napravi_korisnika, token_za, ribe=[riba.id], oznake=[oznaka.id])

    gledalac = napravi_korisnika(uloga=uloga)
    odg = client.get(f'{URL}/{objavljena["id"]}', headers=zaglavlje(token_za(gledalac)))

    assert odg.status_code == 200
    assert odg.get_json() == objavljena  # isto što je vraćeno pri dodavanju
    assert odg.get_json()['ribe'] == [{'id': riba.id, 'vrsta': 'Som'}]


def test_nepostojeca_lokacija_404(client, napravi_korisnika, token_za):
    odg = client.get(f'{URL}/9999', headers=zaglavlje(token_za(napravi_korisnika())))

    assert odg.status_code == 404
    assert odg.get_json() == {'error': 'Lokacija nije pronađena.'}


def test_id_koji_nije_broj_404(client, napravi_korisnika, token_za):
    odg = client.get(f'{URL}/abc', headers=zaglavlje(token_za(napravi_korisnika())))

    assert odg.status_code == 404


def test_bez_prijave_401(client, napravi_korisnika, token_za):
    riba, = napravi_ribe('Som')
    objavljena = objavi_lokaciju(client, napravi_korisnika, token_za, ribe=[riba.id])

    odg = client.get(f'{URL}/{objavljena["id"]}')

    assert odg.status_code == 401
