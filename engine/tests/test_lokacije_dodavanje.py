from app.extensions import db
from app.models import Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

URL = '/api/lokacije'


def broj_lokacija():
    return db.session.query(Lokacija).count()


def test_autor_dodaje_lokaciju(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, json=ispravni_podaci(), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 201
    telo = odg.get_json()
    assert telo['naziv'] == 'Dunav kod Banatske Palanke'
    assert telo['geo_sirina'] == 44.83  # broj, ne tekst
    assert telo['tip_vode'] == 'reka'
    assert telo['id_korisnika_objave'] == autor.id
    assert broj_lokacija() == 1


def test_autor_se_uzima_iz_tokena_a_ne_iz_zahteva(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, json=ispravni_podaci(id_korisnika_objave=999), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'id_korisnika_objave': 'Nepoznato polje.'}
    assert broj_lokacija() == 0


def test_ribolovac_ne_moze_da_doda_lokaciju(client, napravi_korisnika, token_za):
    ribolovac = napravi_korisnika(uloga=Uloga.RIBOLOVAC)

    odg = client.post(URL, json=ispravni_podaci(), headers=zaglavlje(token_za(ribolovac)))

    assert odg.status_code == 403
    assert broj_lokacija() == 0


def test_admin_ne_moze_da_doda_lokaciju(client, napravi_korisnika, token_za):
    admin = napravi_korisnika(uloga=Uloga.ADMIN)

    odg = client.post(URL, json=ispravni_podaci(), headers=zaglavlje(token_za(admin)))

    assert odg.status_code == 403
    assert broj_lokacija() == 0


def test_bez_prijave_401(client):
    odg = client.post(URL, json=ispravni_podaci())

    assert odg.status_code == 401
    assert broj_lokacija() == 0


def test_neispravni_podaci_400_i_nista_se_ne_cuva(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, json=ispravni_podaci(geo_sirina=95, naziv=''), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == {'geo_sirina', 'naziv'}
    assert broj_lokacija() == 0


def test_prazno_telo_zahteva(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, json={}, headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 400
    assert odg.get_json()['error'] == 'Neispravni podaci.'


def test_telo_nije_json_objekat(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, json=[1, 2, 3], headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 400
    assert broj_lokacija() == 0


def test_telo_nije_json_uopste(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, data='ovo nije json', headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 415
    assert broj_lokacija() == 0
