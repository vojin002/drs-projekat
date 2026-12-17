from datetime import date, timedelta

import pytest

from app.auth.services.lozinka import proveri_lozinku
from app.extensions import db
from app.models.enums import Pol, Uloga
from tests.conftest import LOZINKA, zaglavlje
from tests.slike_alat import fajl, napravi_sliku

PROFIL = '/api/korisnici/profil'
SLIKA = '/api/korisnici/profil/slika'
POLJA = ['ime', 'prezime', 'datum_rodjenja', 'pol', 'drzava', 'ulica', 'broj']


def novi_podaci(**izmene):
    podaci = {
        'ime': 'Jovana',
        'prezime': 'Jovanović',
        'datum_rodjenja': '1988-11-02',
        'pol': 'zensko',
        'drzava': 'Crna Gora',
        'ulica': 'Njegoševa',
        'broj': '7',
    }
    podaci.update(izmene)
    return podaci


@pytest.fixture
def korisnik(napravi_korisnika):
    return napravi_korisnika(email='pera@primer.rs')


@pytest.fixture
def auth(korisnik, token_za):
    return zaglavlje(token_za(korisnik))


def posalji_sliku(client, auth, podaci, ime='slika.png', polje='slika'):
    return client.put(SLIKA, headers=auth, data={polje: fajl(podaci, ime)}, content_type='multipart/form-data')


def fajl_na_disku(upload_folder, putanja):
    return upload_folder / putanja.rsplit('/', 1)[1]


def fajlovi(upload_folder):
    return sorted(upload_folder.iterdir()) if upload_folder.exists() else []


# ---------- GET profil ----------

def test_prikaz_profila(client, korisnik, auth):
    odg = client.get(PROFIL, headers=auth)
    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['id'] == korisnik.id
    assert telo['email'] == 'pera@primer.rs'
    assert telo['profilna_slika_url'] is None
    assert 'lozinka' not in telo


@pytest.mark.parametrize('metoda,url', [
    ('get', PROFIL), ('put', PROFIL), ('put', SLIKA), ('delete', SLIKA),
])
def test_bez_tokena_401(client, metoda, url):
    odg = getattr(client, metoda)(url)
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Potrebna je prijava.'}


def test_neispravan_token_401(client):
    assert client.get(PROFIL, headers=zaglavlje('nije-token')).status_code == 401


# ---------- PUT profil ----------

def test_izmena_profila(client, korisnik, auth):
    odg = client.put(PROFIL, headers=auth, json=novi_podaci())
    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['ime'] == 'Jovana'
    assert telo['datum_rodjenja'] == '1988-11-02'
    assert telo['pol'] == 'zensko'

    db.session.refresh(korisnik)
    assert korisnik.ime == 'Jovana'
    assert korisnik.prezime == 'Jovanović'
    assert korisnik.datum_rodjenja == date(1988, 11, 2)
    assert korisnik.pol == Pol.ZENSKO
    assert (korisnik.drzava, korisnik.ulica, korisnik.broj) == ('Crna Gora', 'Njegoševa', '7')


def test_izmena_vidljiva_na_ja(client, auth):
    client.put(PROFIL, headers=auth, json=novi_podaci(ime='Novo'))
    assert client.get('/api/auth/ja', headers=auth).get_json()['ime'] == 'Novo'


def test_email_lozinka_i_uloga_se_ne_menjaju(client, korisnik, auth):
    odg = client.put(PROFIL, headers=auth, json=novi_podaci(
        email='novi@primer.rs', lozinka='nova-lozinka-123', uloga='admin',
        profilna_slika_url='/api/slike/' + 'a' * 32 + '.png', id=999,
    ))
    assert odg.status_code == 200

    db.session.refresh(korisnik)
    assert korisnik.email == 'pera@primer.rs'
    assert proveri_lozinku(LOZINKA, korisnik.lozinka)
    assert korisnik.uloga == Uloga.RIBOLOVAC
    assert korisnik.profilna_slika_url is None
    assert korisnik.id != 999


def test_menja_samo_svoj_profil(client, napravi_korisnika, token_za):
    pera = napravi_korisnika(email='pera@primer.rs')
    mika = napravi_korisnika(email='mika@primer.rs')
    client.put(PROFIL, headers=zaglavlje(token_za(pera)), json=novi_podaci(ime='Izmenjeno'))
    db.session.refresh(mika)
    assert mika.ime == 'Pera'


def test_razmaci_se_skidaju(client, auth):
    odg = client.put(PROFIL, headers=auth, json=novi_podaci(ime='  Ana  ', broj=' 3b '))
    assert odg.get_json()['ime'] == 'Ana'
    assert odg.get_json()['broj'] == '3b'


@pytest.mark.parametrize('polje', POLJA)
def test_polje_nedostaje(client, korisnik, auth, polje):
    podaci = novi_podaci()
    del podaci[polje]
    odg = client.put(PROFIL, headers=auth, json=podaci)
    assert odg.status_code == 400
    assert odg.get_json()['fields'][polje] == 'Polje je obavezno.'
    db.session.refresh(korisnik)
    assert korisnik.ime == 'Pera'  # ništa nije upisano


@pytest.mark.parametrize('polje', ['ime', 'prezime', 'drzava', 'ulica', 'broj'])
@pytest.mark.parametrize('vrednost', ['', '   '])
def test_prazno_polje(client, auth, polje, vrednost):
    odg = client.put(PROFIL, headers=auth, json=novi_podaci(**{polje: vrednost}))
    assert odg.status_code == 400
    assert odg.get_json()['fields'][polje] == 'Polje ne sme biti prazno.'


@pytest.mark.parametrize('polje,maks', [('ime', 45), ('prezime', 45), ('drzava', 45), ('ulica', 100), ('broj', 20)])
def test_predugacko_polje(client, auth, polje, maks):
    assert client.put(PROFIL, headers=auth, json=novi_podaci(**{polje: 'x' * maks})).status_code == 200
    odg = client.put(PROFIL, headers=auth, json=novi_podaci(**{polje: 'x' * (maks + 1)}))
    assert odg.status_code == 400
    assert odg.get_json()['fields'][polje] == f'Najviše {maks} znakova.'


@pytest.mark.parametrize('pol', ['M', 'MUSKO', '', None, 3])
def test_neispravan_pol(client, auth, pol):
    odg = client.put(PROFIL, headers=auth, json=novi_podaci(pol=pol))
    assert odg.status_code == 400
    assert 'pol' in odg.get_json()['fields']


@pytest.mark.parametrize('datum', [
    date.today().isoformat(),
    (date.today() + timedelta(days=1)).isoformat(),
    '02.11.1988', '1988-02-30', 'nije-datum',
])
def test_neispravan_datum_rodjenja(client, auth, datum):
    odg = client.put(PROFIL, headers=auth, json=novi_podaci(datum_rodjenja=datum))
    assert odg.status_code == 400
    assert 'datum_rodjenja' in odg.get_json()['fields']


def test_prazno_telo(client, auth):
    odg = client.put(PROFIL, headers=auth, json={})
    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == set(POLJA)


def test_telo_nije_json(client, auth):
    odg = client.put(PROFIL, headers=auth, data='ime=Ana', content_type='application/x-www-form-urlencoded')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


@pytest.mark.parametrize('telo', [[], 'tekst', 5])
def test_json_nije_objekat(client, auth, telo):
    assert client.put(PROFIL, headers=auth, json=telo).status_code == 400


# ---------- PUT profil/slika ----------

def test_postavljanje_slike(client, korisnik, auth, upload_folder):
    odg = posalji_sliku(client, auth, napravi_sliku('JPEG'), 'profil.jpg')
    assert odg.status_code == 200
    putanja = odg.get_json()['profilna_slika_url']
    assert putanja.startswith('/api/slike/') and putanja.endswith('.jpg')

    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url == putanja
    assert fajl_na_disku(upload_folder, putanja).exists()
    assert client.get(putanja).status_code == 200


def test_promena_slike_brise_staru(client, korisnik, auth, upload_folder):
    stara = posalji_sliku(client, auth, napravi_sliku('PNG')).get_json()['profilna_slika_url']
    nova = posalji_sliku(client, auth, napravi_sliku('WEBP'), 'nova.webp').get_json()['profilna_slika_url']

    assert nova != stara
    assert not fajl_na_disku(upload_folder, stara).exists()
    assert fajl_na_disku(upload_folder, nova).exists()
    assert fajlovi(upload_folder) == [fajl_na_disku(upload_folder, nova)]
    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url == nova


@pytest.mark.parametrize('podaci,ime,status', [
    (b'ovo je tekst, ne slika', 'lazna.png', 400),
    (napravi_sliku('GIF'), 'slika.gif', 400),
    (b'', 'prazna.png', 400),
])
def test_neispravna_slika_ne_dira_staru(client, korisnik, auth, upload_folder, podaci, ime, status):
    stara = posalji_sliku(client, auth, napravi_sliku('PNG')).get_json()['profilna_slika_url']

    odg = posalji_sliku(client, auth, podaci, ime)
    assert odg.status_code == status
    assert 'slika' in odg.get_json()['fields']

    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url == stara
    assert fajlovi(upload_folder) == [fajl_na_disku(upload_folder, stara)]


def test_prevelika_slika(client, korisnik, auth, upload_folder):
    podaci = napravi_sliku('PNG')
    podaci += b'\0' * (5 * 1024 * 1024 + 1 - len(podaci))
    odg = posalji_sliku(client, auth, podaci)
    assert odg.status_code == 413
    assert odg.get_json() == {'error': 'Slika sme imati najviše 5 MB.'}
    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url is None
    assert fajlovi(upload_folder) == []


def test_bez_fajla_u_zahtevu(client, auth):
    odg = client.put(SLIKA, headers=auth, data={}, content_type='multipart/form-data')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Neispravni podaci.', 'fields': {'slika': 'Slika je obavezna.'}}


def test_fajl_u_pogresnom_polju(client, auth):
    odg = posalji_sliku(client, auth, napravi_sliku(), polje='avatar')
    assert odg.status_code == 400


def test_slika_kao_json_umesto_multipart(client, auth):
    odg = client.put(SLIKA, headers=auth, json={'slika': 'base64...'})
    assert odg.status_code == 400


def test_neuspesan_commit_brise_novu_sliku(client, korisnik, auth, upload_folder, monkeypatch):
    stara = posalji_sliku(client, auth, napravi_sliku('PNG')).get_json()['profilna_slika_url']

    def pukni():
        raise RuntimeError('baza pala')
    monkeypatch.setattr(db.session, 'commit', pukni)

    odg = posalji_sliku(client, auth, napravi_sliku('JPEG'), 'nova.jpg')
    assert odg.status_code == 500
    assert odg.get_json() == {'error': 'Greška na serveru.'}
    monkeypatch.undo()

    # Ostala je samo stara slika, i u bazi i na disku.
    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url == stara
    assert fajlovi(upload_folder) == [fajl_na_disku(upload_folder, stara)]


def test_slika_ne_utice_na_druge_korisnike(client, napravi_korisnika, token_za, upload_folder):
    pera = napravi_korisnika(email='pera@primer.rs')
    mika = napravi_korisnika(email='mika@primer.rs')
    mikina = posalji_sliku(client, zaglavlje(token_za(mika)), napravi_sliku()).get_json()['profilna_slika_url']
    posalji_sliku(client, zaglavlje(token_za(pera)), napravi_sliku())
    posalji_sliku(client, zaglavlje(token_za(pera)), napravi_sliku())
    assert fajl_na_disku(upload_folder, mikina).exists()


# ---------- DELETE profil/slika ----------

def test_uklanjanje_slike(client, korisnik, auth, upload_folder):
    putanja = posalji_sliku(client, auth, napravi_sliku()).get_json()['profilna_slika_url']

    odg = client.delete(SLIKA, headers=auth)
    assert odg.status_code == 200
    assert odg.get_json()['profilna_slika_url'] is None

    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url is None
    assert not fajl_na_disku(upload_folder, putanja).exists()
    assert client.get(putanja).status_code == 404


def test_uklanjanje_je_idempotentno(client, auth):
    assert client.delete(SLIKA, headers=auth).status_code == 200
    posalji_sliku(client, auth, napravi_sliku())
    assert client.delete(SLIKA, headers=auth).status_code == 200
    odg = client.delete(SLIKA, headers=auth)
    assert odg.status_code == 200
    assert odg.get_json()['profilna_slika_url'] is None


def test_uklanjanje_kad_fajl_vec_ne_postoji(client, korisnik, auth, upload_folder):
    putanja = posalji_sliku(client, auth, napravi_sliku()).get_json()['profilna_slika_url']
    fajl_na_disku(upload_folder, putanja).unlink()
    assert client.delete(SLIKA, headers=auth).status_code == 200
    db.session.refresh(korisnik)
    assert korisnik.profilna_slika_url is None


def test_izmena_profila_ne_brise_sliku(client, auth):
    putanja = posalji_sliku(client, auth, napravi_sliku()).get_json()['profilna_slika_url']
    odg = client.put(PROFIL, headers=auth, json=novi_podaci())
    assert odg.get_json()['profilna_slika_url'] == putanja
