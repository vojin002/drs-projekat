from datetime import datetime

import pytest

from app.extensions import db
from app.models import Komentar, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci


def url(lokacija):
    return f'/api/lokacije/{lokacija.id}/komentari'


def napravi_lokaciju(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def napravi_komentare(lokacija, korisnik, *naslovi, datum=datetime(2026, 1, 1)):
    """Upisuje komentare direktno u bazu, redom kojim su naslovi navedeni."""
    for naslov in naslovi:
        db.session.add(Komentar(
            naslov=naslov, tekst='Tekst', datum=datum, id_korisnika=korisnik.id, id_lokacije=lokacija.id,
        ))
        db.session.commit()


def naslovi(odg):
    return [komentar['naslov'] for komentar in odg.get_json()['komentari']]


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def lokacija(autor):
    return napravi_lokaciju(autor)


@pytest.fixture
def ribolovac(napravi_korisnika):
    return napravi_korisnika()


@pytest.fixture
def zaglavlja(ribolovac, token_za):
    return zaglavlje(token_za(ribolovac))


def test_prazna_lista(client, zaglavlja, lokacija):
    odg = client.get(url(lokacija), headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'komentari': [], 'stranica': 1, 'po_stranici': 20, 'ukupno': 0, 'broj_stranica': 0}


def test_sadrzaj_komentara(client, zaglavlja, lokacija, ribolovac):
    napravi_komentare(lokacija, ribolovac, 'Super')

    komentar = client.get(url(lokacija), headers=zaglavlja).get_json()['komentari'][0]

    assert komentar.pop('id') > 0
    # Tačno ova polja: mejl ne sme da se vrati.
    assert komentar == {
        'naslov': 'Super',
        'tekst': 'Tekst',
        'datum': '2026-01-01T00:00:00',
        'slika_ulova_url': None,
        'korisnik': {'id': ribolovac.id, 'ime': 'Pera', 'prezime': 'Perić'},
    }


def test_svaki_komentar_ima_svog_korisnika(client, zaglavlja, lokacija, autor, ribolovac):
    napravi_komentare(lokacija, ribolovac, 'Prvi')
    napravi_komentare(lokacija, autor, 'Drugi')
    napravi_komentare(lokacija, ribolovac, 'Treći')

    komentari = client.get(url(lokacija), headers=zaglavlja).get_json()['komentari']

    assert [k['korisnik']['id'] for k in komentari] == [ribolovac.id, autor.id, ribolovac.id]


def test_samo_komentari_te_lokacije(client, zaglavlja, lokacija, autor, ribolovac):
    druga = napravi_lokaciju(autor)
    napravi_komentare(lokacija, ribolovac, 'Ovde')
    napravi_komentare(druga, ribolovac, 'Tamo')

    odg = client.get(url(lokacija), headers=zaglavlja)

    assert naslovi(odg) == ['Ovde']
    assert odg.get_json()['ukupno'] == 1


def test_najnoviji_je_prvi(client, zaglavlja, lokacija, ribolovac):
    napravi_komentare(lokacija, ribolovac, 'Noviji', datum=datetime(2026, 5, 1))
    napravi_komentare(lokacija, ribolovac, 'Stariji', datum=datetime(2026, 1, 1))

    assert naslovi(client.get(url(lokacija), headers=zaglavlja)) == ['Noviji', 'Stariji']


def test_stranice(client, zaglavlja, lokacija, ribolovac):
    napravi_komentare(lokacija, ribolovac, 'A', 'B', 'C')

    prva = client.get(f'{url(lokacija)}?po_stranici=2', headers=zaglavlja)
    druga = client.get(f'{url(lokacija)}?po_stranici=2&stranica=2', headers=zaglavlja)
    treca = client.get(f'{url(lokacija)}?po_stranici=2&stranica=3', headers=zaglavlja)

    assert naslovi(prva) == ['C', 'B']  # isti datum: noviji po id-ju je prvi
    assert naslovi(druga) == ['A']
    assert naslovi(treca) == []
    assert prva.get_json()['ukupno'] == 3
    assert prva.get_json()['broj_stranica'] == 2


@pytest.mark.parametrize('upit, polje', [
    ('stranica=0', 'stranica'),
    ('stranica=abc', 'stranica'),
    ('po_stranici=101', 'po_stranici'),
    ('strana=2', 'strana'),
])
def test_neispravni_parametri(client, zaglavlja, lokacija, upit, polje):
    odg = client.get(f'{url(lokacija)}?{upit}', headers=zaglavlja)

    assert odg.status_code == 400
    assert polje in odg.get_json()['fields']


def test_nepostojeca_lokacija_404(client, zaglavlja):
    assert client.get('/api/lokacije/999999/komentari', headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, lokacija):
    assert client.get(url(lokacija)).status_code == 401
