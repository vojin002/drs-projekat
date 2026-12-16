import pytest

from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_oznake, napravi_ribe

URL = '/api/lokacije'


@pytest.fixture
def postavka(client, napravi_korisnika, token_za):
    """Autor sa jednom objavljenom lokacijom (riba Som, oznaka Besplatno)."""
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    som, amur = napravi_ribe('Som', 'Amur')
    besplatno, = napravi_oznake('Besplatno')
    zaglavlja = zaglavlje(token_za(autor))

    podaci = ispravni_podaci(ribe=[som.id], oznake=[besplatno.id], koraci_tehnika='Bacanje uz trsku')
    odg = client.post(URL, json=podaci, headers=zaglavlja)
    assert odg.status_code == 201

    lokacija = odg.get_json()
    return {
        'url': f'{URL}/{lokacija["id"]}',
        'lokacija': lokacija,
        'zaglavlja': zaglavlja,
        'som': som.id,
        'amur': amur.id,
    }


def trenutno_stanje(client, postavka):
    return client.get(postavka['url'], headers=postavka['zaglavlja']).get_json()


def test_autor_menja_svoju_lokaciju(client, postavka):
    podaci = ispravni_podaci(naziv='Tisa kod Titela', ribe=[postavka['amur']], oznake=[])

    odg = client.put(postavka['url'], json=podaci, headers=postavka['zaglavlja'])

    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['naziv'] == 'Tisa kod Titela'
    assert [r['vrsta'] for r in telo['ribe']] == ['Amur']  # Som je zamenjen
    assert telo['oznake'] == []
    assert telo == trenutno_stanje(client, postavka)


def test_autor_i_datum_objavljivanja_se_ne_menjaju(client, postavka):
    odg = client.put(postavka['url'], json=ispravni_podaci(ribe=[postavka['som']]), headers=postavka['zaglavlja'])

    for polje in ('id', 'id_korisnika_objave', 'datum_objavljivanja'):
        assert odg.get_json()[polje] == postavka['lokacija'][polje]


def test_izostavljena_neobavezna_polja_se_brisu(client, postavka):
    odg = client.put(postavka['url'], json=ispravni_podaci(ribe=[postavka['som']]), headers=postavka['zaglavlja'])

    assert odg.get_json()['koraci_tehnika'] is None
    assert odg.get_json()['oznake'] == []


def test_iste_ribe_mogu_ponovo(client, postavka):
    """Brisanje i ponovni upis iste veze ne sme da pukne na jedinstvenom ograničenju."""
    podaci = ispravni_podaci(ribe=[postavka['som'], postavka['amur']])

    odg = client.put(postavka['url'], json=podaci, headers=postavka['zaglavlja'])

    assert odg.status_code == 200
    assert len(odg.get_json()['ribe']) == 2


@pytest.mark.parametrize('uloga', [Uloga.AUTOR, Uloga.ADMIN, Uloga.RIBOLOVAC])
def test_neko_drugi_ne_moze_da_menja(client, postavka, napravi_korisnika, token_za, uloga):
    drugi = napravi_korisnika(uloga=uloga)
    podaci = ispravni_podaci(naziv='Preotimanje', ribe=[postavka['som']])

    odg = client.put(postavka['url'], json=podaci, headers=zaglavlje(token_za(drugi)))

    assert odg.status_code == 403
    assert trenutno_stanje(client, postavka) == postavka['lokacija']


@pytest.mark.parametrize('izmene', [{'naziv': ''}, {'geo_sirina': 100}, {'ribe': []}, {'ribe': [9999]}])
def test_neispravna_izmena_ne_menja_nista(client, postavka, izmene):
    podaci = ispravni_podaci(**{'naziv': 'Novi naziv', 'ribe': [postavka['amur']], **izmene})

    odg = client.put(postavka['url'], json=podaci, headers=postavka['zaglavlja'])

    assert odg.status_code == 400
    assert trenutno_stanje(client, postavka) == postavka['lokacija']


def test_nepostojeca_lokacija_404(client, postavka):
    odg = client.put(f'{URL}/999999', json=ispravni_podaci(), headers=postavka['zaglavlja'])

    assert odg.status_code == 404


def test_bez_prijave_401(client, postavka):
    odg = client.put(postavka['url'], json=ispravni_podaci())

    assert odg.status_code == 401
