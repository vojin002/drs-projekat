import pytest

from app.extensions import db
from app.korisnici.services import profil
from tests.conftest import LOZINKA, zaglavlje

URL = '/api/korisnici/profil/email'


@pytest.fixture
def korisnik(napravi_korisnika):
    return napravi_korisnika(email='pera@primer.rs')


@pytest.fixture
def auth(korisnik, token_za):
    return zaglavlje(token_za(korisnik))


def promeni(client, auth, email='novi@primer.rs', lozinka=LOZINKA):
    return client.put(URL, headers=auth, json={'email': email, 'lozinka': lozinka})


def prijava(client, email):
    return client.post('/api/auth/prijava', json={'email': email, 'lozinka': LOZINKA})


def test_uspesna_promena(client, korisnik, auth):
    odg = promeni(client, auth)
    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['email'] == 'novi@primer.rs'
    assert telo['id'] == korisnik.id
    assert 'lozinka' not in telo
    db.session.refresh(korisnik)
    assert korisnik.email == 'novi@primer.rs'


def test_prijava_posle_promene(client, auth):
    promeni(client, auth)
    assert prijava(client, 'novi@primer.rs').status_code == 200
    assert prijava(client, 'pera@primer.rs').status_code == 401


def test_trenutni_token_ostaje_vazeci(client, auth):
    promeni(client, auth)
    odg = client.get('/api/auth/ja', headers=auth)
    assert odg.status_code == 200
    assert odg.get_json()['email'] == 'novi@primer.rs'


def test_email_se_normalizuje(client, korisnik, auth):
    odg = promeni(client, auth, email='  Novi.Email@Primer.RS ')
    assert odg.status_code == 200
    assert odg.get_json()['email'] == 'novi.email@primer.rs'


def test_zauzet_email_409(client, korisnik, auth, napravi_korisnika):
    napravi_korisnika(email='mika@primer.rs')
    odg = promeni(client, auth, email='mika@primer.rs')
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Korisnik sa ovim emailom već postoji.'}
    db.session.refresh(korisnik)
    assert korisnik.email == 'pera@primer.rs'


def test_zauzet_email_druga_velika_slova_409(client, auth, napravi_korisnika):
    napravi_korisnika(email='mika@primer.rs')
    assert promeni(client, auth, email='MIKA@Primer.rs').status_code == 409


def test_istovremeno_zauzet_email_409(client, korisnik, auth, napravi_korisnika, monkeypatch):
    """Provera upitom prođe, a drugi zahtev je u međuvremenu zauzeo email: pada na UNIQUE u bazi."""
    napravi_korisnika(email='mika@primer.rs')
    monkeypatch.setattr(profil, 'nadji_po_emailu', lambda email: None)
    odg = promeni(client, auth, email='mika@primer.rs')
    assert odg.status_code == 409
    db.session.refresh(korisnik)
    assert korisnik.email == 'pera@primer.rs'


def test_isti_email_kao_trenutni(client, auth):
    odg = promeni(client, auth, email='PERA@primer.rs')
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'email': 'Novi email je isti kao trenutni.'}


def test_pogresna_lozinka(client, korisnik, auth):
    odg = promeni(client, auth, lozinka='pogresna-lozinka')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Neispravni podaci.', 'fields': {'lozinka': 'Pogrešna lozinka.'}}
    db.session.refresh(korisnik)
    assert korisnik.email == 'pera@primer.rs'


def test_pogresna_lozinka_pre_provere_zauzetosti(client, auth, napravi_korisnika):
    """Bez tačne lozinke ne može se saznati da li je neki email zauzet."""
    napravi_korisnika(email='mika@primer.rs')
    odg = promeni(client, auth, email='mika@primer.rs', lozinka='pogresna-lozinka')
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'lozinka': 'Pogrešna lozinka.'}


@pytest.mark.parametrize('email', ['nije-email', 'a@', '@primer.rs', 'a b@primer.rs', ''])
def test_neispravan_email(client, auth, email):
    odg = promeni(client, auth, email=email)
    assert odg.status_code == 400
    assert 'email' in odg.get_json()['fields']


def test_predugacak_email(client, auth):
    domen = '@primer.rs'
    assert promeni(client, auth, email='a' * (100 - len(domen)) + domen).status_code == 200
    odg = promeni(client, auth, email='b' * (101 - len(domen)) + domen)
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'email': 'Najviše 100 znakova.'}


def test_prazno_telo(client, auth):
    odg = client.put(URL, headers=auth, json={})
    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'email': 'Polje je obavezno.', 'lozinka': 'Polje je obavezno.'}


@pytest.mark.parametrize('polje', ['email', 'lozinka'])
@pytest.mark.parametrize('vrednost', [None, 123, ['x']])
def test_polje_nije_tekst(client, auth, polje, vrednost):
    telo = {'email': 'novi@primer.rs', 'lozinka': LOZINKA, polje: vrednost}
    odg = client.put(URL, headers=auth, json=telo)
    assert odg.status_code == 400
    assert polje in odg.get_json()['fields']


def test_telo_nije_json(client, auth):
    odg = client.put(URL, headers=auth, data='email=x', content_type='application/x-www-form-urlencoded')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


@pytest.mark.parametrize('telo', [[], 'tekst', 5])
def test_json_nije_objekat(client, auth, telo):
    assert client.put(URL, headers=auth, json=telo).status_code == 400


def test_uloga_se_ne_menja(client, korisnik, auth):
    odg = client.put(URL, headers=auth, json={'email': 'novi@primer.rs', 'lozinka': LOZINKA, 'uloga': 'admin'})
    assert odg.status_code == 200
    assert odg.get_json()['uloga'] == 'ribolovac'


def test_bez_tokena_401(client):
    assert client.put(URL, json={'email': 'novi@primer.rs', 'lozinka': LOZINKA}).status_code == 401


def test_odjavljen_token_401(client, auth):
    client.post('/api/auth/odjava', headers=auth)
    assert promeni(client, auth).status_code == 401


def test_menja_samo_svoj_email(client, napravi_korisnika, token_za):
    pera = napravi_korisnika(email='pera@primer.rs')
    mika = napravi_korisnika(email='mika@primer.rs')
    assert promeni(client, zaglavlje(token_za(pera))).status_code == 200
    db.session.refresh(mika)
    assert mika.email == 'mika@primer.rs'
