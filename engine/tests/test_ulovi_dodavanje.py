from datetime import datetime, timedelta, timezone

import pytest

from app.extensions import db
from app.models import DnevnikUlova, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe


def broj_ulova():
    return db.session.scalar(db.select(db.func.count()).select_from(DnevnikUlova))


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def lokacija(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


@pytest.fixture
def url(lokacija):
    return f'/api/lokacije/{lokacija.id}/ulovi'


@pytest.fixture
def ribolovac(napravi_korisnika):
    return napravi_korisnika()


@pytest.fixture
def zaglavlja(ribolovac, token_za):
    return zaglavlje(token_za(ribolovac))


@pytest.fixture
def saran():
    riba, = napravi_ribe('Šaran')
    return riba


@pytest.fixture
def ulov(saran):
    """Ispravan unos ulova; test menja samo ono što proverava."""
    return {'id_ribe': saran.id, 'tezina': 7.2, 'duzina': 68, 'datum_ulova': '2026-08-03T06:45:00'}


def test_uspesno_dodavanje(client, url, zaglavlja, ulov, saran, ribolovac, lokacija):
    odg = client.post(url, json=ulov, headers=zaglavlja)

    assert odg.status_code == 201
    telo = odg.get_json()
    assert telo.pop('id') > 0
    # Tačno ova polja: mejl korisnika ne sme da se vrati.
    assert telo == {
        'tezina': 7.2,
        'duzina': 68.0,
        'datum_ulova': '2026-08-03T06:45:00',
        'slika_ulova_url': None,
        'id_lokacije': lokacija.id,
        'riba': {'id': saran.id, 'vrsta': 'Šaran'},
        'korisnik': {'id': ribolovac.id, 'ime': 'Pera', 'prezime': 'Perić'},
    }
    sacuvan = db.session.scalars(db.select(DnevnikUlova)).one()
    assert (sacuvan.id_korisnika, sacuvan.id_lokacije, sacuvan.id_ribe) == (ribolovac.id, lokacija.id, saran.id)
    assert str(sacuvan.tezina) == '7.20'


@pytest.mark.parametrize('uloga', list(Uloga))
def test_svaka_uloga_belezi_ulov(client, url, ulov, napravi_korisnika, token_za, uloga):
    zaglavlja = zaglavlje(token_za(napravi_korisnika(uloga=uloga)))

    assert client.post(url, json=ulov, headers=zaglavlja).status_code == 201


def test_autor_belezi_ulov_na_svojoj_lokaciji(client, url, ulov, autor, token_za):
    assert client.post(url, json=ulov, headers=zaglavlje(token_za(autor))).status_code == 201


def test_riba_ne_mora_biti_ciljna_riba_lokacije(client, url, ulov, zaglavlja):
    """Lokacija iz fixture-a nema nijednu ciljnu ribu, a ulov svejedno prolazi."""
    assert client.post(url, json=ulov, headers=zaglavlja).status_code == 201


@pytest.mark.parametrize('poslato, sacuvano', [
    (0.01, 0.01),
    (999.99, 999.99),
    ('12.5', 12.5),  # broj kao tekst
    (7.257, 7.26),  # zaokružuje se na 2 decimale
])
def test_granice_i_zaokruzivanje_tezine(client, url, zaglavlja, ulov, poslato, sacuvano):
    odg = client.post(url, json={**ulov, 'tezina': poslato}, headers=zaglavlja)

    assert odg.status_code == 201
    assert odg.get_json()['tezina'] == sacuvano


@pytest.mark.parametrize('datum, sacuvano', [
    ('2026-08-03T06:45', '2026-08-03T06:45:00'),  # bez sekundi, kao iz <input type="datetime-local">
    ('2026-08-03', '2026-08-03T00:00:00'),  # samo datum
    ('1900-01-01T00:00:00', '1900-01-01T00:00:00'),
])
def test_ispravni_oblici_datuma(client, url, zaglavlja, ulov, datum, sacuvano):
    odg = client.post(url, json={**ulov, 'datum_ulova': datum}, headers=zaglavlja)

    assert odg.status_code == 201
    assert odg.get_json()['datum_ulova'] == sacuvano


def test_datum_sa_zonom_se_pretvara_u_lokalno_vreme(client, url, zaglavlja, ulov):
    """Npr. u Srbiji leti "04:45Z" (UTC) je 06:45 po lokalnom vremenu."""
    lokalno = datetime(2026, 8, 3, 4, 45, tzinfo=timezone.utc).astimezone().replace(tzinfo=None).isoformat()

    odg = client.post(url, json={**ulov, 'datum_ulova': '2026-08-03T04:45:00Z'}, headers=zaglavlja)

    assert odg.get_json()['datum_ulova'] == lokalno


def test_upravo_sad_nije_u_buducnosti(client, url, zaglavlja, ulov):
    """Sat klijenta može malo da žuri."""
    malo_kasnije = (datetime.now() + timedelta(minutes=2)).isoformat(timespec='seconds')

    assert client.post(url, json={**ulov, 'datum_ulova': malo_kasnije}, headers=zaglavlja).status_code == 201


@pytest.mark.parametrize('polje, vrednost, poruka', [
    ('id_ribe', None, 'Polje je obavezno.'),
    ('id_ribe', 'som', 'Mora biti ceo broj.'),
    ('id_ribe', 1.5, 'Mora biti ceo broj.'),
    ('id_ribe', 0, 'Mora biti pozitivan ceo broj.'),
    ('id_ribe', 999999, 'Ne postoji.'),
    ('tezina', None, 'Polje je obavezno.'),
    ('tezina', 0, 'Mora biti veće od 0 i najviše 999.99 kg.'),
    ('tezina', -1, 'Mora biti veće od 0 i najviše 999.99 kg.'),
    ('tezina', 0.001, 'Mora biti veće od 0 i najviše 999.99 kg.'),  # posle zaokruživanja je 0
    ('tezina', 1000, 'Mora biti veće od 0 i najviše 999.99 kg.'),
    ('tezina', 'teško', 'Mora biti broj.'),
    ('tezina', 'NaN', 'Mora biti broj.'),
    ('tezina', True, 'Mora biti broj.'),
    ('duzina', 0, 'Mora biti veće od 0 i najviše 999.99 cm.'),
    ('duzina', None, 'Polje je obavezno.'),
    ('datum_ulova', None, 'Polje je obavezno.'),
    ('datum_ulova', '', 'Neispravan datum. Primer: 2026-08-03T06:45.'),
    ('datum_ulova', '03.08.2026', 'Neispravan datum. Primer: 2026-08-03T06:45.'),
    ('datum_ulova', '2026-02-30', 'Neispravan datum. Primer: 2026-08-03T06:45.'),
    ('datum_ulova', '1899-12-31T23:59:00', 'Datum ulova ne sme biti pre 1900. godine.'),
    ('id_korisnika', 1, 'Nepoznato polje.'),  # korisnik se uzima iz tokena
    ('id_lokacije', 1, 'Nepoznato polje.'),  # lokacija se uzima iz adrese
])
def test_neispravni_podaci(client, url, zaglavlja, ulov, polje, vrednost, poruka):
    odg = client.post(url, json={**ulov, polje: vrednost}, headers=zaglavlja)

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {polje: poruka}
    assert broj_ulova() == 0


def test_datum_u_buducnosti(client, url, zaglavlja, ulov):
    sutra = (datetime.now() + timedelta(days=1)).isoformat(timespec='seconds')

    odg = client.post(url, json={**ulov, 'datum_ulova': sutra}, headers=zaglavlja)

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'datum_ulova': 'Datum ulova ne sme biti u budućnosti.'}


def test_prazan_zahtev(client, url, zaglavlja):
    odg = client.post(url, json={}, headers=zaglavlja)

    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == {'id_ribe', 'tezina', 'duzina', 'datum_ulova'}


def test_telo_nije_json(client, url, zaglavlja):
    odg = client.post(url, data='ovo nije json', content_type='text/plain', headers=zaglavlja)

    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


def test_nepostojeca_lokacija_404(client, zaglavlja, ulov):
    assert client.post('/api/lokacije/999999/ulovi', json=ulov, headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, url, ulov):
    assert client.post(url, json=ulov).status_code == 401
    assert broj_ulova() == 0
