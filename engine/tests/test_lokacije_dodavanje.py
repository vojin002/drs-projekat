from app.extensions import db
from app.models import DodatnoOznacava, Lokacija, PripadaLokaciji
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_oznake, napravi_ribe

URL = '/api/lokacije'


def broj_lokacija():
    return db.session.query(Lokacija).count()


def broj_veza():
    """Ukupno redova u obe vezne tabele (ribe i oznake lokacija)."""
    return db.session.query(PripadaLokaciji).count() + db.session.query(DodatnoOznacava).count()


def test_autor_dodaje_lokaciju(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    riba, = napravi_ribe('Som')

    odg = client.post(URL, json=ispravni_podaci(ribe=[riba.id]), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 201
    telo = odg.get_json()
    assert telo['naziv'] == 'Dunav kod Banatske Palanke'
    assert telo['geo_sirina'] == 44.83  # broj, ne tekst
    assert telo['tip_vode'] == 'reka'
    assert telo['id_korisnika_objave'] == autor.id
    assert broj_lokacija() == 1


def test_lokacija_se_cuva_sa_ribama_i_oznakama(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    som, amur = napravi_ribe('Som', 'Amur')
    besplatno, = napravi_oznake('Besplatno')

    podaci = ispravni_podaci(ribe=[som.id, amur.id], oznake=[besplatno.id])
    odg = client.post(URL, json=podaci, headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 201
    telo = odg.get_json()
    assert [r['vrsta'] for r in telo['ribe']] == ['Amur', 'Som']  # po abecedi
    assert telo['oznake'] == [{'id': besplatno.id, 'vrsta': 'Besplatno'}]
    assert db.session.query(PripadaLokaciji).filter_by(id_lokacije=telo['id']).count() == 2
    assert db.session.query(DodatnoOznacava).filter_by(id_lokacije=telo['id']).count() == 1


def test_oznake_nisu_obavezne(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    riba, = napravi_ribe('Som')

    odg = client.post(URL, json=ispravni_podaci(ribe=[riba.id]), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 201
    assert odg.get_json()['oznake'] == []


def test_nepostojeca_riba_se_odbija_i_nista_se_ne_cuva(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    riba, = napravi_ribe('Som')

    odg = client.post(URL, json=ispravni_podaci(ribe=[riba.id, 9999]), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'ribe': 'Ne postoje: 9999.'}
    assert broj_lokacija() == 0
    assert broj_veza() == 0


def test_nepostojeca_oznaka_i_riba_prijavljuju_se_zajedno(client, napravi_korisnika, token_za):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)

    odg = client.post(URL, json=ispravni_podaci(ribe=[8888], oznake=[9999]), headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'ribe': 'Ne postoje: 8888.', 'oznake': 'Ne postoje: 9999.'}
    assert broj_lokacija() == 0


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

    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}
    assert broj_lokacija() == 0
