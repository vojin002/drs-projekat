import pytest
from flask_jwt_extended import decode_token

from app.extensions import db
from app.models.enums import Uloga
from tests.conftest import LOZINKA, zaglavlje

PRIJAVA = '/api/auth/prijava'
ODJAVA = '/api/auth/odjava'
JA = '/api/auth/ja'
POGRESNI = {'error': 'Pogrešan email ili lozinka.'}


def prijavi(client, email, lozinka=LOZINKA):
    return client.post(PRIJAVA, json={'email': email, 'lozinka': lozinka})


@pytest.fixture
def korisnik(napravi_korisnika):
    return napravi_korisnika(email='pera@primer.rs')


# ---------- uspešna prijava ----------

def test_uspesna_prijava(client, korisnik):
    odg = prijavi(client, 'pera@primer.rs')
    assert odg.status_code == 200
    telo = odg.get_json()
    assert set(telo) == {'access_token', 'korisnik'}
    assert telo['korisnik']['email'] == 'pera@primer.rs'
    assert telo['korisnik']['datum_rodjenja'] == '1990-05-17'
    assert 'lozinka' not in telo['korisnik']

    podaci = decode_token(telo['access_token'])
    assert podaci['sub'] == str(korisnik.id)
    assert podaci['uloga'] == 'ribolovac'


def test_token_iz_prijave_radi_na_ja(client, korisnik):
    token = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    odg = client.get(JA, headers=zaglavlje(token))
    assert odg.status_code == 200
    assert odg.get_json()['id'] == korisnik.id
    assert 'lozinka' not in odg.get_json()


def test_uloga_u_claims_odgovara_bazi(client, napravi_korisnika):
    napravi_korisnika(uloga=Uloga.ADMIN, email='admin@primer.rs')
    token = prijavi(client, 'admin@primer.rs').get_json()['access_token']
    assert decode_token(token)['uloga'] == 'admin'


def test_email_bez_obzira_na_velika_slova_i_razmake(client, korisnik):
    assert prijavi(client, '  PERA@Primer.rs ').status_code == 200


# ---------- pogrešni podaci ----------

def test_pogresna_lozinka_401(client, korisnik):
    odg = prijavi(client, 'pera@primer.rs', 'pogresna-lozinka')
    assert odg.status_code == 401
    assert odg.get_json() == POGRESNI


def test_nepostojeci_email_401_ista_poruka(client, korisnik):
    odg = prijavi(client, 'nema@primer.rs')
    assert odg.status_code == 401
    assert odg.get_json() == POGRESNI


def test_kratka_pogresna_lozinka_je_promasaj_ne_validacija(client, korisnik):
    odg = prijavi(client, 'pera@primer.rs', 'x')
    assert odg.status_code == 401
    assert odg.get_json() == POGRESNI


def test_lozinka_razlikuje_velika_slova(client, korisnik):
    assert prijavi(client, 'pera@primer.rs', LOZINKA.upper()).status_code == 401


# ---------- blokada ----------

def test_tacno_tri_promasaja_pa_blokada(client, korisnik):
    for _ in range(3):
        odg = prijavi(client, 'pera@primer.rs', 'pogresna')
        assert odg.status_code == 401
        assert odg.get_json() == POGRESNI

    odg = prijavi(client, 'pera@primer.rs', 'pogresna')
    assert odg.status_code == 429
    assert odg.get_json() == {'error': 'Previše neuspešnih pokušaja. Pokušajte ponovo za 15 min.'}


def test_blokada_vazi_i_sa_tacnom_lozinkom(client, korisnik):
    for _ in range(3):
        prijavi(client, 'pera@primer.rs', 'pogresna')
    assert prijavi(client, 'pera@primer.rs').status_code == 429


def test_blokada_i_za_nepostojeci_email(client):
    for _ in range(3):
        assert prijavi(client, 'nema@primer.rs').status_code == 401
    assert prijavi(client, 'nema@primer.rs').status_code == 429


def test_prijava_dok_traje_blokada_ne_produzava_blokadu(client, korisnik, lazni_redis):
    for _ in range(3):
        prijavi(client, 'pera@primer.rs', 'pogresna')
    lazni_redis.expire('prijava:blokada:pera@primer.rs', 120)
    assert prijavi(client, 'pera@primer.rs', 'pogresna').status_code == 429
    assert lazni_redis.ttl('prijava:blokada:pera@primer.rs') <= 120


def test_preostali_minuti_u_poruci(client, korisnik, lazni_redis):
    lazni_redis.set('prijava:blokada:pera@primer.rs', 1, ex=4 * 60 + 10)
    odg = prijavi(client, 'pera@primer.rs')
    assert odg.status_code == 429
    assert 'za 5 min' in odg.get_json()['error']


def test_blokada_istekla_pa_uspeh(client, korisnik, lazni_redis):
    for _ in range(3):
        prijavi(client, 'pera@primer.rs', 'pogresna')
    assert prijavi(client, 'pera@primer.rs').status_code == 429
    lazni_redis.delete('prijava:blokada:pera@primer.rs')  # isto kao istek TTL-a
    assert prijavi(client, 'pera@primer.rs').status_code == 200


def test_uspeh_resetuje_brojac(client, korisnik):
    prijavi(client, 'pera@primer.rs', 'pogresna')
    prijavi(client, 'pera@primer.rs', 'pogresna')
    assert prijavi(client, 'pera@primer.rs').status_code == 200

    prijavi(client, 'pera@primer.rs', 'pogresna')
    prijavi(client, 'pera@primer.rs', 'pogresna')
    assert prijavi(client, 'pera@primer.rs').status_code == 200


def test_razlicita_velika_slova_dele_brojac(client, korisnik):
    prijavi(client, 'PERA@primer.rs', 'pogresna')
    prijavi(client, 'pera@PRIMER.rs', 'pogresna')
    prijavi(client, 'pera@primer.rs', 'pogresna')
    assert prijavi(client, 'Pera@Primer.Rs').status_code == 429


def test_blokada_jednog_emaila_ne_utice_na_drugi(client, napravi_korisnika):
    napravi_korisnika(email='pera@primer.rs')
    napravi_korisnika(email='mika@primer.rs')
    for _ in range(3):
        prijavi(client, 'pera@primer.rs', 'pogresna')
    assert prijavi(client, 'mika@primer.rs').status_code == 200


def test_greska_validacije_se_ne_broji(client, korisnik):
    for _ in range(5):
        assert client.post(PRIJAVA, json={'email': 'pera@primer.rs'}).status_code == 400
    assert prijavi(client, 'pera@primer.rs').status_code == 200


# ---------- validacija ----------

@pytest.mark.parametrize('telo,polje', [
    ({'lozinka': LOZINKA}, 'email'),
    ({'email': 'pera@primer.rs'}, 'lozinka'),
    ({'email': 'pera@primer.rs', 'lozinka': ''}, 'lozinka'),
    ({'email': 'pera@primer.rs', 'lozinka': None}, 'lozinka'),
    ({'email': 'nije-email', 'lozinka': LOZINKA}, 'email'),
    ({'email': '', 'lozinka': LOZINKA}, 'email'),
])
def test_neispravna_polja_400(client, telo, polje):
    odg = client.post(PRIJAVA, json=telo)
    assert odg.status_code == 400
    assert odg.get_json()['error'] == 'Neispravni podaci.'
    assert polje in odg.get_json()['fields']


def test_prazno_telo_400(client):
    odg = client.post(PRIJAVA, json={})
    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == {'email', 'lozinka'}


def test_telo_nije_json_400(client):
    odg = client.post(PRIJAVA, data='email=pera', content_type='application/x-www-form-urlencoded')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


# ---------- odjava ----------

def test_odjava_pa_isti_token_401(client, korisnik):
    token = prijavi(client, 'pera@primer.rs').get_json()['access_token']

    odg = client.post(ODJAVA, headers=zaglavlje(token))
    assert odg.status_code == 200
    assert odg.get_json() == {'poruka': 'Uspešno ste se odjavili.'}

    odg = client.get(JA, headers=zaglavlje(token))
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Token je opozvan. Prijavite se ponovo.'}

    assert client.post(ODJAVA, headers=zaglavlje(token)).status_code == 401


def test_odjava_ne_dira_drugi_token(client, korisnik):
    prvi = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    drugi = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    client.post(ODJAVA, headers=zaglavlje(prvi))
    assert client.get(JA, headers=zaglavlje(drugi)).status_code == 200


def test_odjava_bez_tokena_401(client):
    odg = client.post(ODJAVA)
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Potrebna je prijava.'}


def test_ponovna_prijava_posle_odjave(client, korisnik):
    token = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    client.post(ODJAVA, headers=zaglavlje(token))
    novi = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    assert client.get(JA, headers=zaglavlje(novi)).status_code == 200


# ---------- /ja ----------

def test_ja_bez_tokena_401(client):
    odg = client.get(JA)
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Potrebna je prijava.'}


@pytest.mark.parametrize('zaglavlja', [
    {'Authorization': 'Bearer nije-token'},
    {'Authorization': 'Bearer '},
    {'Authorization': 'Basic abc'},
])
def test_ja_neispravan_token_401(client, zaglavlja):
    odg = client.get(JA, headers=zaglavlja)
    assert odg.status_code == 401
    assert set(odg.get_json()) == {'error'}


def test_ja_obrisan_korisnik_401(client, korisnik):
    token = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    db.session.delete(korisnik)
    db.session.commit()
    odg = client.get(JA, headers=zaglavlje(token))
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Korisnik ne postoji.'}


def test_ja_vraca_azurne_podatke_iz_baze(client, korisnik):
    token = prijavi(client, 'pera@primer.rs').get_json()['access_token']
    korisnik.ime = 'Promenjeno'
    db.session.commit()
    assert client.get(JA, headers=zaglavlje(token)).get_json()['ime'] == 'Promenjeno'
