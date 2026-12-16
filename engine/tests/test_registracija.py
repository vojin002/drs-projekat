from datetime import date, timedelta

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Korisnik
from app.models.enums import Uloga

URL = '/api/auth/registracija'
OBAVEZNA_POLJA = ['ime', 'prezime', 'email', 'lozinka', 'datum_rodjenja', 'pol', 'drzava', 'ulica', 'broj']


def ispravni_podaci(**izmene):
    podaci = {
        'ime': 'Marko',
        'prezime': 'Marković',
        'email': 'marko@primer.rs',
        'lozinka': 'sigurna-lozinka',
        'datum_rodjenja': '1995-03-21',
        'pol': 'musko',
        'drzava': 'Srbija',
        'ulica': 'Bulevar oslobođenja',
        'broj': '45b',
    }
    podaci.update(izmene)
    return podaci


def u_bazi(email):
    return db.session.scalar(select(Korisnik).where(Korisnik.email == email))


def ocekuj_gresku_polja(odg, polje):
    assert odg.status_code == 400, odg.get_json()
    telo = odg.get_json()
    assert telo['error'] == 'Neispravni podaci.'
    assert polje in telo['fields']
    return telo['fields'][polje]


# ---------- uspeh ----------

def test_uspesna_registracija(client):
    odg = client.post(URL, json=ispravni_podaci())
    assert odg.status_code == 201
    telo = odg.get_json()

    assert telo['email'] == 'marko@primer.rs'
    assert telo['datum_rodjenja'] == '1995-03-21'
    assert telo['pol'] == 'musko'
    assert telo['uloga'] == 'ribolovac'
    assert isinstance(telo['id'], int)
    assert telo['datum_pridruzivanja']
    assert 'lozinka' not in telo

    korisnik = u_bazi('marko@primer.rs')
    assert korisnik.datum_rodjenja == date(1995, 3, 21)
    assert korisnik.lozinka != 'sigurna-lozinka'
    assert korisnik.lozinka.startswith('$2')


@pytest.mark.parametrize('uloga', ['admin', 'autor'])
def test_uloga_od_klijenta_se_ignorise(client, uloga):
    odg = client.post(URL, json=ispravni_podaci(uloga=uloga))
    assert odg.status_code == 201
    assert odg.get_json()['uloga'] == 'ribolovac'
    assert u_bazi('marko@primer.rs').uloga == Uloga.RIBOLOVAC


def test_razmaci_se_skidaju_a_email_u_mala_slova(client):
    odg = client.post(URL, json=ispravni_podaci(ime='  Marko  ', email='  Marko@Primer.RS '))
    assert odg.status_code == 201
    assert odg.get_json()['ime'] == 'Marko'
    assert odg.get_json()['email'] == 'marko@primer.rs'


def test_lozinka_tacno_8_znakova_prolazi(client):
    assert client.post(URL, json=ispravni_podaci(lozinka='12345678')).status_code == 201


def test_lozinka_72_bajta_prolazi(client):
    assert client.post(URL, json=ispravni_podaci(lozinka='a' * 72)).status_code == 201


def test_datum_juce_prolazi(client):
    juce = (date.today() - timedelta(days=1)).isoformat()
    assert client.post(URL, json=ispravni_podaci(datum_rodjenja=juce)).status_code == 201


@pytest.mark.parametrize('pol', ['musko', 'zensko', 'nesto_drugo'])
def test_svi_polovi(client, pol):
    assert client.post(URL, json=ispravni_podaci(pol=pol)).status_code == 201


# ---------- obavezna i prazna polja ----------

@pytest.mark.parametrize('polje', OBAVEZNA_POLJA)
def test_polje_nedostaje(client, polje):
    podaci = ispravni_podaci()
    del podaci[polje]
    assert ocekuj_gresku_polja(client.post(URL, json=podaci), polje) == 'Polje je obavezno.'


@pytest.mark.parametrize('polje', OBAVEZNA_POLJA)
def test_polje_null(client, polje):
    ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(**{polje: None})), polje)


@pytest.mark.parametrize('polje', ['ime', 'prezime', 'drzava', 'ulica', 'broj'])
@pytest.mark.parametrize('vrednost', ['', '   '])
def test_tekstualno_polje_prazno(client, polje, vrednost):
    poruka = ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(**{polje: vrednost})), polje)
    assert poruka == 'Polje ne sme biti prazno.'


def test_prazno_telo_vraca_sva_polja(client):
    odg = client.post(URL, json={})
    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == set(OBAVEZNA_POLJA)


def test_ne_upisuje_nista_kad_validacija_padne(client):
    client.post(URL, json=ispravni_podaci(lozinka='kratka'))
    assert u_bazi('marko@primer.rs') is None


# ---------- format ----------

@pytest.mark.parametrize('email', ['marko', 'marko@', '@primer.rs', 'marko@@primer.rs', 'marko primer@rs.rs', '   '])
def test_neispravan_email(client, email):
    poruka = ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(email=email)), 'email')
    assert poruka == 'Neispravan format emaila.'


def test_email_predugacak(client):
    email = 'a' * 95 + '@primer.rs'  # 105 znakova
    ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(email=email)), 'email')


def test_lozinka_7_znakova(client):
    poruka = ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(lozinka='1234567')), 'lozinka')
    assert poruka == 'Lozinka mora imati najmanje 8 znakova.'


def test_lozinka_preko_72_bajta(client):
    # 37 znakova 'ž' = 74 bajta u UTF-8
    poruka = ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(lozinka='ž' * 37)), 'lozinka')
    assert '72' in poruka


def test_lozinka_nije_tekst(client):
    ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(lozinka=12345678)), 'lozinka')


@pytest.mark.parametrize('pol', ['M', 'muski', 'MUSKO', '', 'nepoznato', 1])
def test_neispravan_pol(client, pol):
    ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(pol=pol)), 'pol')


def test_datum_rodjenja_danas(client):
    poruka = ocekuj_gresku_polja(
        client.post(URL, json=ispravni_podaci(datum_rodjenja=date.today().isoformat())), 'datum_rodjenja')
    assert poruka == 'Datum rođenja mora biti u prošlosti.'


def test_datum_rodjenja_u_buducnosti(client):
    sutra = (date.today() + timedelta(days=1)).isoformat()
    ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(datum_rodjenja=sutra)), 'datum_rodjenja')


@pytest.mark.parametrize('datum', ['21.03.1995', '1995-13-01', '1995-02-30', 'juce', '', 19950321])
def test_datum_rodjenja_los_format(client, datum):
    ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(datum_rodjenja=datum)), 'datum_rodjenja')


@pytest.mark.parametrize('polje,maks', [('ime', 45), ('prezime', 45), ('drzava', 45), ('ulica', 100), ('broj', 20)])
def test_predugacko_polje(client, polje, maks):
    assert client.post(URL, json=ispravni_podaci(**{polje: 'x' * maks})).status_code == 201
    db.session.query(Korisnik).delete()
    db.session.commit()
    poruka = ocekuj_gresku_polja(client.post(URL, json=ispravni_podaci(**{polje: 'x' * (maks + 1)})), polje)
    assert poruka == f'Najviše {maks} znakova.'


# ---------- duplikat ----------

def test_duplikat_emaila_409(client):
    assert client.post(URL, json=ispravni_podaci()).status_code == 201
    odg = client.post(URL, json=ispravni_podaci(ime='Drugi'))
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Korisnik sa ovim emailom već postoji.'}


def test_duplikat_emaila_druga_velika_slova_409(client):
    assert client.post(URL, json=ispravni_podaci(email='marko@primer.rs')).status_code == 201
    assert client.post(URL, json=ispravni_podaci(email='MARKO@Primer.rs')).status_code == 409


# ---------- telo zahteva ----------

def test_telo_nije_json(client):
    odg = client.post(URL, data='ime=Marko', content_type='application/x-www-form-urlencoded')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


def test_neispravan_json(client):
    odg = client.post(URL, data='{"ime": ', content_type='application/json')
    assert odg.status_code == 400
    assert set(odg.get_json()) == {'error'}


@pytest.mark.parametrize('telo', [[], ['a'], 'tekst', 42])
def test_json_nije_objekat(client, telo):
    odg = client.post(URL, json=telo)
    assert odg.status_code == 400
    assert 'error' in odg.get_json()
