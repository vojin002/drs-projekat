from datetime import timedelta

import jwt as pyjwt
import pytest
from flask_jwt_extended import create_access_token, decode_token

from app.auth.services import neuspesne_prijave as np
from app.auth.services.lozinka import hesiraj_lozinku, proveri_lozinku
from app.auth.services.tokeni import je_opozvan, opozovi_token
from app.extensions import db
from app.models.enums import Uloga
from tests.conftest import zaglavlje


# ---------- health ----------

def test_health_sve_ok(client):
    odg = client.get('/api/health')
    assert odg.status_code == 200
    assert odg.get_json() == {'status': 'ok', 'baza': 'ok', 'redis': 'ok'}


def test_health_redis_pao(client, lazni_redis, monkeypatch):
    def pukni():
        raise ConnectionError('nema redisa')
    monkeypatch.setattr(lazni_redis, 'ping', pukni)

    odg = client.get('/api/health')
    assert odg.status_code == 503
    assert odg.get_json() == {'status': 'greska', 'baza': 'ok', 'redis': 'greska'}


def test_health_baza_pala(client, monkeypatch):
    def pukni(*args, **kwargs):
        raise RuntimeError('nema baze')
    monkeypatch.setattr(db.session, 'execute', pukni)

    odg = client.get('/api/health')
    assert odg.status_code == 503
    assert odg.get_json()['baza'] == 'greska'
    assert odg.get_json()['redis'] == 'ok'


# ---------- lozinka ----------

def test_lozinka_hes_i_provera():
    hes = hesiraj_lozinku('ispravna-lozinka')
    assert hes != 'ispravna-lozinka'
    assert hes.startswith('$2')
    assert proveri_lozinku('ispravna-lozinka', hes)
    assert not proveri_lozinku('pogresna-lozinka', hes)


def test_lozinka_isti_unos_razlicit_hes():
    assert hesiraj_lozinku('ista-lozinka') != hesiraj_lozinku('ista-lozinka')


def test_lozinka_neispravan_hes_ne_puca():
    assert not proveri_lozinku('bilo-sta', 'ovo-nije-bcrypt-hes')


def test_lozinka_preduga_ne_puca():
    hes = hesiraj_lozinku('kratka-lozinka')
    assert not proveri_lozinku('x' * 100, hes)


# ---------- neuspešne prijave ----------

def test_dva_promasaja_ne_blokiraju():
    assert not np.zabelezi_promasaj('a@primer.rs')
    assert not np.zabelezi_promasaj('a@primer.rs')
    assert np.je_blokiran('a@primer.rs') == (False, 0)


def test_treci_promasaj_blokira_15_minuta(lazni_redis):
    np.zabelezi_promasaj('a@primer.rs')
    np.zabelezi_promasaj('a@primer.rs')
    assert np.zabelezi_promasaj('a@primer.rs') is True

    assert np.je_blokiran('a@primer.rs') == (True, 15)
    assert 0 < lazni_redis.ttl('prijava:blokada:a@primer.rs') <= 900
    # brojač je obrisan, blokada je sada jedini ključ
    assert lazni_redis.get('prijava:promasaji:a@primer.rs') is None


def test_preostali_minuti_zaokruzeni_navise(lazni_redis):
    lazni_redis.set('prijava:blokada:a@primer.rs', 1, ex=61)
    assert np.je_blokiran('a@primer.rs') == (True, 2)
    lazni_redis.set('prijava:blokada:a@primer.rs', 1, ex=5)
    assert np.je_blokiran('a@primer.rs') == (True, 1)


def test_blokada_istekla(lazni_redis):
    for _ in range(3):
        np.zabelezi_promasaj('a@primer.rs')
    lazni_redis.delete('prijava:blokada:a@primer.rs')  # isto kao istek TTL-a
    assert np.je_blokiran('a@primer.rs') == (False, 0)


def test_brojac_promasaja_ima_ttl(lazni_redis):
    np.zabelezi_promasaj('a@primer.rs')
    assert 0 < lazni_redis.ttl('prijava:promasaji:a@primer.rs') <= 900


def test_reset_brise_brojac():
    np.zabelezi_promasaj('a@primer.rs')
    np.zabelezi_promasaj('a@primer.rs')
    np.resetuj('a@primer.rs')
    assert not np.zabelezi_promasaj('a@primer.rs')
    assert not np.zabelezi_promasaj('a@primer.rs')
    assert np.je_blokiran('a@primer.rs') == (False, 0)


def test_email_se_normalizuje():
    np.zabelezi_promasaj('A@Primer.rs')
    np.zabelezi_promasaj('  a@primer.RS ')
    np.zabelezi_promasaj('a@primer.rs')
    assert np.je_blokiran('A@PRIMER.RS')[0]


def test_razliciti_emailovi_imaju_posebne_brojace():
    for _ in range(3):
        np.zabelezi_promasaj('a@primer.rs')
    assert np.je_blokiran('b@primer.rs') == (False, 0)


# ---------- JWT ----------

def test_token_sadrzi_id_i_ulogu(napravi_korisnika, token_za):
    korisnik = napravi_korisnika(uloga=Uloga.AUTOR)
    podaci = decode_token(token_za(korisnik))
    assert podaci['sub'] == str(korisnik.id)
    assert podaci['uloga'] == 'autor'
    assert podaci['exp'] - podaci['iat'] == 3600


def test_opozvan_token_na_crnoj_listi_sa_ttl(napravi_korisnika, token_za, lazni_redis):
    podaci = decode_token(token_za(napravi_korisnika()))
    opozovi_token(podaci)
    assert je_opozvan(podaci['jti'])
    assert 3500 < lazni_redis.ttl(f'jwt:crna_lista:{podaci["jti"]}') <= 3600


def test_opozvan_token_daje_401(client, napravi_korisnika, token_za):
    korisnik = napravi_korisnika(uloga=Uloga.ADMIN)
    token = token_za(korisnik)
    assert client.get('/api/test/admin', headers=zaglavlje(token)).status_code == 200

    opozovi_token(decode_token(token))
    odg = client.get('/api/test/admin', headers=zaglavlje(token))
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Token je opozvan. Prijavite se ponovo.'}


def test_istekao_token_daje_401(client, napravi_korisnika):
    korisnik = napravi_korisnika(uloga=Uloga.ADMIN)
    token = create_access_token(identity=str(korisnik.id), expires_delta=timedelta(seconds=-10))
    odg = client.get('/api/test/admin', headers=zaglavlje(token))
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Token je istekao. Prijavite se ponovo.'}


@pytest.mark.parametrize('token', ['nije-token', 'a.b.c', ''])
def test_neispravan_token_daje_401(client, token):
    odg = client.get('/api/test/admin', headers={'Authorization': f'Bearer {token}'})
    assert odg.status_code == 401
    assert set(odg.get_json()) == {'error'}


def test_token_potpisan_drugim_kljucem_daje_401(client, napravi_korisnika):
    korisnik = napravi_korisnika(uloga=Uloga.ADMIN)
    lazni = pyjwt.encode(
        {'sub': str(korisnik.id), 'uloga': 'admin', 'type': 'access', 'jti': 'x', 'fresh': False},
        'neki-drugi-kljuc-koji-ima-bar-32-znaka',
        algorithm='HS256',
    )
    odg = client.get('/api/test/admin', headers=zaglavlje(lazni))
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Neispravan token.'}


def test_bez_tokena_401(client):
    odg = client.get('/api/test/admin')
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Potrebna je prijava.'}


def test_token_za_obrisanog_korisnika_401(client, napravi_korisnika, token_za):
    korisnik = napravi_korisnika(uloga=Uloga.ADMIN)
    token = token_za(korisnik)
    db.session.delete(korisnik)
    db.session.commit()
    odg = client.get('/api/test/admin', headers=zaglavlje(token))
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Korisnik ne postoji.'}


# ---------- dekorator uloga ----------

def test_pogresna_uloga_403(client, napravi_korisnika, token_za):
    token = token_za(napravi_korisnika(uloga=Uloga.RIBOLOVAC))
    odg = client.get('/api/test/admin', headers=zaglavlje(token))
    assert odg.status_code == 403
    assert odg.get_json() == {'error': 'Nemate dozvolu za ovu akciju.'}


def test_vise_dozvoljenih_uloga(client, napravi_korisnika, token_za):
    autor = token_za(napravi_korisnika(uloga=Uloga.AUTOR))
    ribolovac = token_za(napravi_korisnika(uloga=Uloga.RIBOLOVAC))
    assert client.get('/api/test/autor-ili-admin', headers=zaglavlje(autor)).status_code == 200
    assert client.get('/api/test/autor-ili-admin', headers=zaglavlje(ribolovac)).status_code == 403


def test_uloga_se_cita_iz_baze_ne_iz_tokena(client, napravi_korisnika, token_za):
    korisnik = napravi_korisnika(uloga=Uloga.RIBOLOVAC)
    token = token_za(korisnik)  # claims: ribolovac
    korisnik.uloga = Uloga.ADMIN
    db.session.commit()
    assert client.get('/api/test/admin', headers=zaglavlje(token)).status_code == 200

    korisnik.uloga = Uloga.RIBOLOVAC
    db.session.commit()
    assert client.get('/api/test/admin', headers=zaglavlje(token)).status_code == 403


# ---------- CORS i format grešaka ----------

def test_cors_dozvoljen_samo_klijent(app, client):
    klijent_url = app.config['CLIENT_URL']
    odg = client.get('/api/health', headers={'Origin': klijent_url})
    assert odg.headers.get('Access-Control-Allow-Origin') == klijent_url

    odg = client.get('/api/health', headers={'Origin': 'http://zli-sajt.com'})
    assert 'Access-Control-Allow-Origin' not in odg.headers


def test_404_u_json_formatu(client):
    odg = client.get('/api/nepostojeca-ruta')
    assert odg.status_code == 404
    assert odg.get_json() == {'error': 'Resurs nije pronađen.'}


def test_405_u_json_formatu(client):
    odg = client.delete('/api/health')
    assert odg.status_code == 405
    assert odg.get_json() == {'error': 'Metoda nije dozvoljena.'}
