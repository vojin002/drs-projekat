import pytest

from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe
from tests.slike_alat import fajl, napravi_sliku

URL = '/api/lokacije'
PUTANJA = r'/api/slike/[0-9a-f]{32}\.png'


@pytest.fixture
def postavka(client, napravi_korisnika, token_za):
    """Autor sa jednom objavljenom lokacijom, još bez slike."""
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    riba, = napravi_ribe('Som')
    zaglavlja = zaglavlje(token_za(autor))

    odg = client.post(URL, json=ispravni_podaci(ribe=[riba.id]), headers=zaglavlja)
    assert odg.status_code == 201

    return {'url': f'{URL}/{odg.get_json()["id"]}', 'zaglavlja': zaglavlja, 'podaci': ispravni_podaci(ribe=[riba.id])}


def otpremi(client, url, zaglavlja, podaci=None, polje='slika'):
    podaci = podaci or napravi_sliku()
    return client.put(f'{url}/slika', data={polje: fajl(podaci)}, headers=zaglavlja, content_type='multipart/form-data')


def fajlovi(upload_folder):
    return sorted(upload_folder.glob('*')) if upload_folder.exists() else []


def test_nova_lokacija_nema_sliku(client, postavka):
    odg = client.get(postavka['url'], headers=postavka['zaglavlja'])

    assert odg.get_json()['slika_lokacije_url'] is None


def test_autor_postavlja_sliku(client, postavka, upload_folder):
    odg = otpremi(client, postavka['url'], postavka['zaglavlja'])

    assert odg.status_code == 200
    putanja = odg.get_json()['slika_lokacije_url']
    assert putanja.startswith('/api/slike/')
    assert len(fajlovi(upload_folder)) == 1
    # detalji i sama slika su dostupni
    assert client.get(postavka['url'], headers=postavka['zaglavlja']).get_json()['slika_lokacije_url'] == putanja
    assert client.get(putanja).status_code == 200  # javno, bez tokena


def test_nova_slika_zamenjuje_staru_na_disku(client, postavka, upload_folder):
    prva = otpremi(client, postavka['url'], postavka['zaglavlja']).get_json()['slika_lokacije_url']
    druga = otpremi(client, postavka['url'], postavka['zaglavlja']).get_json()['slika_lokacije_url']

    assert prva != druga
    assert [f.name for f in fajlovi(upload_folder)] == [druga.rsplit('/', 1)[1]]


def test_autor_uklanja_sliku(client, postavka, upload_folder):
    otpremi(client, postavka['url'], postavka['zaglavlja'])

    odg = client.delete(f'{postavka["url"]}/slika', headers=postavka['zaglavlja'])

    assert odg.status_code == 200
    assert odg.get_json()['slika_lokacije_url'] is None
    assert fajlovi(upload_folder) == []


def test_uklanjanje_slike_koje_nema_nije_greska(client, postavka):
    odg = client.delete(f'{postavka["url"]}/slika', headers=postavka['zaglavlja'])

    assert odg.status_code == 200


def test_izmena_lokacije_ne_dira_sliku(client, postavka):
    putanja = otpremi(client, postavka['url'], postavka['zaglavlja']).get_json()['slika_lokacije_url']

    odg = client.put(postavka['url'], json={**postavka['podaci'], 'naziv': 'Drugi naziv'}, headers=postavka['zaglavlja'])

    assert odg.get_json()['slika_lokacije_url'] == putanja


def test_brisanje_lokacije_brise_i_sliku_sa_diska(client, postavka, upload_folder):
    otpremi(client, postavka['url'], postavka['zaglavlja'])
    assert len(fajlovi(upload_folder)) == 1

    client.delete(postavka['url'], headers=postavka['zaglavlja'])

    assert fajlovi(upload_folder) == []


def test_fajl_koji_nije_slika(client, postavka, upload_folder):
    odg = otpremi(client, postavka['url'], postavka['zaglavlja'], podaci=b'ovo nije slika')

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'slika': 'Fajl nije ispravna slika.'}
    assert fajlovi(upload_folder) == []
    assert client.get(postavka['url'], headers=postavka['zaglavlja']).get_json()['slika_lokacije_url'] is None


def test_bez_fajla_u_zahtevu(client, postavka):
    odg = otpremi(client, postavka['url'], postavka['zaglavlja'], polje='drugo_ime')

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'slika': 'Slika je obavezna.'}


@pytest.mark.parametrize('uloga', [Uloga.AUTOR, Uloga.ADMIN, Uloga.RIBOLOVAC])
def test_tudju_lokaciju_ne_moze_da_menja_slika(client, postavka, napravi_korisnika, token_za, upload_folder, uloga):
    drugi = zaglavlje(token_za(napravi_korisnika(uloga=uloga)))

    postavljanje = otpremi(client, postavka['url'], drugi)
    uklanjanje = client.delete(f'{postavka["url"]}/slika', headers=drugi)

    assert postavljanje.status_code == 403
    assert uklanjanje.status_code == 403
    assert fajlovi(upload_folder) == []


def test_tuda_slika_se_ne_brise_kad_neko_drugi_pokusa(client, postavka, napravi_korisnika, token_za, upload_folder):
    otpremi(client, postavka['url'], postavka['zaglavlja'])
    drugi = zaglavlje(token_za(napravi_korisnika(uloga=Uloga.AUTOR)))

    client.delete(f'{postavka["url"]}/slika', headers=drugi)

    assert len(fajlovi(upload_folder)) == 1


def test_nepostojeca_lokacija_404(client, postavka):
    assert otpremi(client, f'{URL}/999999', postavka['zaglavlja']).status_code == 404
    assert client.delete(f'{URL}/999999/slika', headers=postavka['zaglavlja']).status_code == 404


def test_bez_prijave_401(client, postavka):
    assert otpremi(client, postavka['url'], {}).status_code == 401
    assert client.delete(f'{postavka["url"]}/slika').status_code == 401
