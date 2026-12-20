import pytest

from app.extensions import db
from app.models import Lokacija, Omiljena
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

URL = '/api/lokacije'
LISTA = f'{URL}/omiljene'


def napravi_lokaciju(autor, naziv='Dunav'):
    podaci = ispravni_podaci(naziv=naziv)
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def dodaj(client, lokacija, zaglavlja):
    return client.put(f'{URL}/{lokacija.id}/omiljena', headers=zaglavlja)


def ukloni(client, lokacija, zaglavlja):
    return client.delete(f'{URL}/{lokacija.id}/omiljena', headers=zaglavlja)


def nazivi(odg):
    return [lokacija['naziv'] for lokacija in odg.get_json()['lokacije']]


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


@pytest.fixture
def druga_zaglavlja(napravi_korisnika, token_za):
    """Zaglavlje drugog prijavljenog ribolovca."""
    return zaglavlje(token_za(napravi_korisnika()))


def test_dodavanje(client, zaglavlja, lokacija, ribolovac):
    odg = dodaj(client, lokacija, zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'omiljena': True, 'broj_omiljenih': 1}
    omiljena = db.session.scalars(db.select(Omiljena)).one()
    assert (omiljena.id_korisnika, omiljena.id_lokacije) == (ribolovac.id, lokacija.id)


def test_ponovno_dodavanje_nije_greska(client, zaglavlja, lokacija):
    dodaj(client, lokacija, zaglavlja)
    odg = dodaj(client, lokacija, zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json()['broj_omiljenih'] == 1


def test_uklanjanje_ne_dira_tudje_omiljene(client, zaglavlja, druga_zaglavlja, lokacija):
    dodaj(client, lokacija, zaglavlja)
    dodaj(client, lokacija, druga_zaglavlja)

    odg = ukloni(client, lokacija, zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'omiljena': False, 'broj_omiljenih': 1}
    assert nazivi(client.get(LISTA, headers=zaglavlja)) == []
    assert nazivi(client.get(LISTA, headers=druga_zaglavlja)) == ['Dunav']


def test_uklanjanje_ne_dira_druge_lokacije(client, zaglavlja, lokacija, autor):
    dodaj(client, lokacija, zaglavlja)
    dodaj(client, napravi_lokaciju(autor, 'Tisa'), zaglavlja)

    ukloni(client, lokacija, zaglavlja)

    assert nazivi(client.get(LISTA, headers=zaglavlja)) == ['Tisa']


def test_uklanjanje_koje_nije_u_omiljenim_nije_greska(client, zaglavlja, lokacija):
    odg = ukloni(client, lokacija, zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'omiljena': False, 'broj_omiljenih': 0}


def test_autor_dodaje_svoju_lokaciju(client, lokacija, autor, token_za):
    assert dodaj(client, lokacija, zaglavlje(token_za(autor))).status_code == 200


def test_broj_omiljenih_u_detaljima(client, zaglavlja, druga_zaglavlja, lokacija):
    adresa = f'{URL}/{lokacija.id}'
    assert client.get(adresa, headers=zaglavlja).get_json()['broj_omiljenih'] == 0

    dodaj(client, lokacija, zaglavlja)
    dodaj(client, lokacija, druga_zaglavlja)

    assert client.get(adresa, headers=zaglavlja).get_json()['broj_omiljenih'] == 2


def test_prazna_lista(client, zaglavlja, lokacija):
    odg = client.get(LISTA, headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'lokacije': [], 'stranica': 1, 'po_stranici': 20, 'ukupno': 0, 'broj_stranica': 0}


def test_lista_po_stranicama_poslednja_dodata_je_prva(client, zaglavlja, autor):
    a, b, c = (napravi_lokaciju(autor, naziv) for naziv in 'ABC')
    for lokacija in (b, c, a):  # redosled dodavanja u omiljene, a ne objavljivanja
        dodaj(client, lokacija, zaglavlja)

    prva = client.get(f'{LISTA}?po_stranici=2', headers=zaglavlja)
    druga = client.get(f'{LISTA}?po_stranici=2&stranica=2', headers=zaglavlja)

    assert nazivi(prva) == ['A', 'C']
    assert nazivi(druga) == ['B']
    assert prva.get_json()['ukupno'] == 3
    assert prva.get_json()['broj_stranica'] == 2


def test_neispravni_parametri_liste(client, zaglavlja):
    odg = client.get(f'{LISTA}?stranica=0', headers=zaglavlja)

    assert odg.status_code == 400
    assert 'stranica' in odg.get_json()['fields']


def test_nepostojeca_lokacija_404(client, zaglavlja):
    assert client.put(f'{URL}/999999/omiljena', headers=zaglavlja).status_code == 404
    assert client.delete(f'{URL}/999999/omiljena', headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, lokacija):
    assert dodaj(client, lokacija, {}).status_code == 401
    assert ukloni(client, lokacija, {}).status_code == 401
    assert client.get(LISTA).status_code == 401
