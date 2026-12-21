import pytest

from app.auth.services.lozinka import proveri_lozinku
from app.extensions import db
from tests.conftest import LOZINKA, zaglavlje

URL = '/api/korisnici/profil/lozinka'
NOVA = 'nova-lozinka-456'


@pytest.fixture
def korisnik(napravi_korisnika):
    return napravi_korisnika(email='pera@primer.rs')


@pytest.fixture
def auth(korisnik, token_za):
    return zaglavlje(token_za(korisnik))


def promeni(client, auth, stara=LOZINKA, nova=NOVA):
    return client.put(URL, headers=auth, json={'stara_lozinka': stara, 'nova_lozinka': nova})


def prijava(client, lozinka):
    return client.post('/api/auth/prijava', json={'email': 'pera@primer.rs', 'lozinka': lozinka})


def test_uspesna_promena(client, korisnik, auth):
    odg = promeni(client, auth)
    assert odg.status_code == 200
    assert odg.get_json() == {'poruka': 'Lozinka je promenjena.'}
    db.session.refresh(korisnik)
    assert proveri_lozinku(NOVA, korisnik.lozinka)
    assert korisnik.lozinka != NOVA  # čuva se heš


def test_prijava_posle_promene(client, auth):
    promeni(client, auth)
    assert prijava(client, NOVA).status_code == 200
    assert prijava(client, LOZINKA).status_code == 401


def test_trenutni_token_ostaje_vazeci(client, auth):
    promeni(client, auth)
    assert client.get('/api/auth/ja', headers=auth).status_code == 200


def test_pogresna_stara_lozinka(client, korisnik, auth):
    odg = promeni(client, auth, stara='pogresna-lozinka')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Neispravni podaci.', 'fields': {'stara_lozinka': 'Pogrešna lozinka.'}}
    db.session.refresh(korisnik)
    assert proveri_lozinku(LOZINKA, korisnik.lozinka)


def test_pogresna_stara_lozinka_ne_blokira_prijavu(client, auth):
    for _ in range(3):
        assert promeni(client, auth, stara='pogresna-lozinka').status_code == 400
    assert prijava(client, LOZINKA).status_code == 200
    assert client.get('/api/auth/ja', headers=auth).status_code == 200


@pytest.mark.parametrize('nova,poruka', [
    ('1234567', 'Lozinka mora imati najmanje 8 znakova.'),
    ('', 'Lozinka mora imati najmanje 8 znakova.'),
    ('a' * 73, 'Lozinka sme imati najviše 72 bajta.'),
    ('š' * 37, 'Lozinka sme imati najviše 72 bajta.'),  # 74 bajta u UTF-8
])
def test_nova_lozinka_ista_pravila_kao_registracija(client, korisnik, auth, nova, poruka):
    odg = promeni(client, auth, nova=nova)
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'nova_lozinka': poruka}
    db.session.refresh(korisnik)
    assert proveri_lozinku(LOZINKA, korisnik.lozinka)


@pytest.mark.parametrize('nova', ['12345678', 'a' * 72, 'š' * 36])
def test_granicne_duzine_prolaze(client, auth, nova):
    assert promeni(client, auth, nova=nova).status_code == 200


def test_razmaci_u_lozinci_se_ne_skidaju(client, korisnik, auth):
    assert promeni(client, auth, nova='  sa razmacima  ').status_code == 200
    db.session.refresh(korisnik)
    assert proveri_lozinku('  sa razmacima  ', korisnik.lozinka)
    assert not proveri_lozinku('sa razmacima', korisnik.lozinka)


def test_nova_ista_kao_stara(client, auth):
    odg = promeni(client, auth, nova=LOZINKA)
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'nova_lozinka': 'Nova lozinka mora biti različita od stare.'}


def test_prazno_telo(client, auth):
    odg = client.put(URL, headers=auth, json={})
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'stara_lozinka': 'Polje je obavezno.', 'nova_lozinka': 'Polje je obavezno.'}


@pytest.mark.parametrize('polje', ['stara_lozinka', 'nova_lozinka'])
@pytest.mark.parametrize('vrednost', [None, 123, ['x']])
def test_lozinka_nije_tekst(client, auth, polje, vrednost):
    telo = {'stara_lozinka': LOZINKA, 'nova_lozinka': NOVA, polje: vrednost}
    odg = client.put(URL, headers=auth, json=telo)
    assert odg.status_code == 400
    assert polje in odg.get_json()['fields']


def test_prazna_stara_lozinka(client, auth):
    odg = promeni(client, auth, stara='')
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'stara_lozinka': 'Polje ne sme biti prazno.'}


def test_telo_nije_json(client, auth):
    odg = client.put(URL, headers=auth, data='stara_lozinka=x', content_type='application/x-www-form-urlencoded')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


@pytest.mark.parametrize('telo', [[], 'tekst', 5])
def test_json_nije_objekat(client, auth, telo):
    assert client.put(URL, headers=auth, json=telo).status_code == 400


def test_bez_tokena_401(client):
    assert client.put(URL, json={'stara_lozinka': LOZINKA, 'nova_lozinka': NOVA}).status_code == 401


def test_odjavljen_token_401(client, auth):
    client.post('/api/auth/odjava', headers=auth)
    assert promeni(client, auth).status_code == 401


def test_menja_samo_svoju_lozinku(client, napravi_korisnika, token_za):
    pera = napravi_korisnika(email='pera@primer.rs')
    mika = napravi_korisnika(email='mika@primer.rs')
    assert promeni(client, zaglavlje(token_za(pera))).status_code == 200
    db.session.refresh(mika)
    assert proveri_lozinku(LOZINKA, mika.lozinka)


def test_odgovor_ne_sadrzi_lozinku(client, auth):
    assert 'lozinka' not in promeni(client, auth).get_data(as_text=True).replace('Lozinka je promenjena', '')
