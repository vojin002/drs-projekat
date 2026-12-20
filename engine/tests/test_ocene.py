import pytest

from app.extensions import db
from app.models import Lokacija, Ocena
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci


def napravi_lokaciju(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def url(lokacija):
    return f'/api/lokacije/{lokacija.id}'


def oceni(client, lokacija, zaglavlja, ocena):
    return client.put(f'{url(lokacija)}/ocena', json={'ocena': ocena}, headers=zaglavlja)


def broj_ocena():
    return db.session.scalar(db.select(db.func.count()).select_from(Ocena))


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


@pytest.mark.parametrize('vrednost', [1, 5])
def test_uspesna_ocena(client, zaglavlja, lokacija, ribolovac, vrednost):
    odg = oceni(client, lokacija, zaglavlja, vrednost)

    assert odg.status_code == 200
    assert odg.get_json() == {'ocena': vrednost, 'prosecna_ocena': vrednost, 'broj_ocena': 1}
    ocena = db.session.scalars(db.select(Ocena)).one()
    assert (ocena.vrednost, ocena.id_korisnika, ocena.id_lokacije) == (vrednost, ribolovac.id, lokacija.id)


def test_ponovna_ocena_menja_staru(client, zaglavlja, lokacija):
    oceni(client, lokacija, zaglavlja, 2)
    odg = oceni(client, lokacija, zaglavlja, 5)

    assert odg.get_json() == {'ocena': 5, 'prosecna_ocena': 5, 'broj_ocena': 1}
    assert broj_ocena() == 1


def test_ista_ocena_dva_puta_nije_greska(client, zaglavlja, lokacija):
    oceni(client, lokacija, zaglavlja, 4)

    assert oceni(client, lokacija, zaglavlja, 4).status_code == 200
    assert broj_ocena() == 1


def test_prosek_u_detaljima(client, zaglavlja, lokacija, autor, napravi_korisnika, token_za):
    """(5 + 4 + 4) / 3 = 4.33. Ocene druge lokacije ne utiču na prosek."""
    for vrednost in (5, 4, 4):
        oceni(client, lokacija, zaglavlje(token_za(napravi_korisnika())), vrednost)
    oceni(client, napravi_lokaciju(autor), zaglavlja, 1)

    detalji = client.get(url(lokacija), headers=zaglavlja).get_json()

    assert detalji['prosecna_ocena'] == 4.33
    assert detalji['broj_ocena'] == 3


def test_detalji_bez_ocena(client, zaglavlja, lokacija):
    detalji = client.get(url(lokacija), headers=zaglavlja).get_json()

    assert detalji['prosecna_ocena'] is None
    assert detalji['broj_ocena'] == 0


def test_autor_ne_ocenjuje_svoju_lokaciju(client, lokacija, autor, token_za):
    assert oceni(client, lokacija, zaglavlje(token_za(autor)), 5).status_code == 403
    assert broj_ocena() == 0


@pytest.mark.parametrize('uloga', list(Uloga))
def test_svaka_uloga_ocenjuje_tudju_lokaciju(client, lokacija, napravi_korisnika, token_za, uloga):
    drugi = zaglavlje(token_za(napravi_korisnika(uloga=uloga)))

    assert oceni(client, lokacija, drugi, 3).status_code == 200


@pytest.mark.parametrize('vrednost', [0, 6, -1, 4.5, 'pet', '', None])
def test_neispravna_ocena(client, zaglavlja, lokacija, vrednost):
    odg = oceni(client, lokacija, zaglavlja, vrednost)

    assert odg.status_code == 400
    assert list(odg.get_json()['fields']) == ['ocena']
    assert broj_ocena() == 0


def test_prazan_zahtev(client, zaglavlja, lokacija):
    odg = client.put(f'{url(lokacija)}/ocena', json={}, headers=zaglavlja)

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'ocena': 'Polje je obavezno.'}


def test_nepostojeca_lokacija_404(client, zaglavlja):
    odg = client.put('/api/lokacije/999999/ocena', json={'ocena': 5}, headers=zaglavlja)

    assert odg.status_code == 404


def test_bez_prijave_401(client, lokacija):
    assert oceni(client, lokacija, {}, 5).status_code == 401
