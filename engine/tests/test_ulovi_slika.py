"""Slika ulova u dnevniku: postavljanje, zamena, uklanjanje i brisanje sa diska."""
from datetime import datetime
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import DnevnikUlova, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe
from tests.slike_alat import fajl, napravi_sliku


def napravi_lokaciju(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def napravi_ulov(lokacija, korisnik, riba):
    ulov = DnevnikUlova(
        tezina=Decimal('5.00'), duzina=Decimal('50.00'), datum_ulova=datetime(2026, 1, 1),
        id_ribe=riba.id, id_korisnika=korisnik.id, id_lokacije=lokacija.id,
    )
    db.session.add(ulov)
    db.session.commit()
    return ulov


def url(id_lokacije, id_ulova):
    return f'/api/lokacije/{id_lokacije}/ulovi/{id_ulova}/slika'


def otpremi(client, adresa, zaglavlja, podaci=None, polje='slika'):
    podaci = podaci or napravi_sliku()
    return client.put(adresa, data={polje: fajl(podaci)}, headers=zaglavlja, content_type='multipart/form-data')


def fajlovi(upload_folder):
    return sorted(f.name for f in upload_folder.glob('*')) if upload_folder.exists() else []


def ime(putanja):
    return putanja.rsplit('/', 1)[1]


@pytest.fixture
def autor(napravi_korisnika):
    """Autor lokacije."""
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def lokacija(autor):
    return napravi_lokaciju(autor)


@pytest.fixture
def ribolovac(napravi_korisnika):
    """Korisnik koji je zabeležio ulov."""
    return napravi_korisnika()


@pytest.fixture
def riba():
    som, = napravi_ribe('Som')
    return som


@pytest.fixture
def ulov(lokacija, ribolovac, riba):
    return napravi_ulov(lokacija, ribolovac, riba)


@pytest.fixture
def adresa(ulov):
    return url(ulov.id_lokacije, ulov.id)


@pytest.fixture
def zaglavlja(ribolovac, token_za):
    return zaglavlje(token_za(ribolovac))


def test_postavljanje_slike(client, adresa, zaglavlja, ulov, lokacija, upload_folder):
    odg = otpremi(client, adresa, zaglavlja)

    assert odg.status_code == 200
    putanja = odg.get_json()['slika_ulova_url']
    assert fajlovi(upload_folder) == [ime(putanja)]
    assert odg.get_json()['id'] == ulov.id
    assert odg.get_json()['riba']['vrsta'] == 'Som'  # isti oblik kao ostali odgovori za ulov
    # slika se vidi u listi ulova i u rekordu
    lista = client.get(f'/api/lokacije/{lokacija.id}/ulovi', headers=zaglavlja).get_json()
    assert lista['ulovi'][0]['slika_ulova_url'] == putanja
    detalji = client.get(f'/api/lokacije/{lokacija.id}', headers=zaglavlja).get_json()
    assert detalji['rekordni_ulov']['slika_ulova_url'] == putanja
    assert client.get(putanja).status_code == 200


def test_nova_slika_zamenjuje_staru_na_disku(client, adresa, zaglavlja, upload_folder):
    prva = otpremi(client, adresa, zaglavlja).get_json()['slika_ulova_url']
    druga = otpremi(client, adresa, zaglavlja).get_json()['slika_ulova_url']

    assert prva != druga
    assert fajlovi(upload_folder) == [ime(druga)]


def test_uklanjanje_slike(client, adresa, zaglavlja, upload_folder):
    otpremi(client, adresa, zaglavlja)

    odg = client.delete(adresa, headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json()['slika_ulova_url'] is None
    assert fajlovi(upload_folder) == []


def test_uklanjanje_slike_koje_nema_nije_greska(client, adresa, zaglavlja):
    odg = client.delete(adresa, headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json()['slika_ulova_url'] is None


def test_izmena_ulova_ne_dira_sliku(client, adresa, zaglavlja, ulov, riba):
    putanja = otpremi(client, adresa, zaglavlja).get_json()['slika_ulova_url']

    odg = client.put(f'/api/lokacije/{ulov.id_lokacije}/ulovi/{ulov.id}', headers=zaglavlja, json={
        'id_ribe': riba.id, 'tezina': 6, 'duzina': 60, 'datum_ulova': '2026-02-01'})

    assert odg.get_json()['slika_ulova_url'] == putanja


def test_brisanje_ulova_brise_i_sliku(client, adresa, zaglavlja, ulov, upload_folder):
    otpremi(client, adresa, zaglavlja)

    client.delete(f'/api/lokacije/{ulov.id_lokacije}/ulovi/{ulov.id}', headers=zaglavlja)

    assert fajlovi(upload_folder) == []


def test_fajl_koji_nije_slika(client, adresa, zaglavlja, ulov, upload_folder):
    odg = otpremi(client, adresa, zaglavlja, podaci=b'ovo nije slika')

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'slika': 'Fajl nije ispravna slika.'}
    assert fajlovi(upload_folder) == []
    db.session.refresh(ulov)
    assert ulov.slika_ulova_url is None


def test_bez_fajla_u_zahtevu(client, adresa, zaglavlja):
    odg = otpremi(client, adresa, zaglavlja, polje='drugo_ime')

    assert odg.status_code == 400
    assert odg.get_json()['fields'] == {'slika': 'Slika je obavezna.'}


@pytest.mark.parametrize('uloga', list(Uloga))
def test_tudji_ulov_403(client, adresa, zaglavlja, napravi_korisnika, token_za, upload_folder, uloga):
    otpremi(client, adresa, zaglavlja)
    pre = fajlovi(upload_folder)
    drugi = zaglavlje(token_za(napravi_korisnika(uloga=uloga)))

    assert otpremi(client, adresa, drugi).status_code == 403
    assert client.delete(adresa, headers=drugi).status_code == 403
    assert fajlovi(upload_folder) == pre  # ni nova slika ni brisanje stare


def test_autor_lokacije_ne_dira_sliku_tudjeg_ulova(client, adresa, autor, token_za):
    zaglavlja = zaglavlje(token_za(autor))

    assert otpremi(client, adresa, zaglavlja).status_code == 403
    assert client.delete(adresa, headers=zaglavlja).status_code == 403


def test_ulov_sa_druge_lokacije_404(client, zaglavlja, ulov, autor):
    adresa = url(napravi_lokaciju(autor).id, ulov.id)

    assert otpremi(client, adresa, zaglavlja).status_code == 404
    assert client.delete(adresa, headers=zaglavlja).status_code == 404


def test_nepostojeci_ulov_ili_lokacija_404(client, zaglavlja, ulov):
    for adresa in (url(ulov.id_lokacije, 999999), url(999999, ulov.id)):
        assert otpremi(client, adresa, zaglavlja).status_code == 404
        assert client.delete(adresa, headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, adresa):
    assert otpremi(client, adresa, {}).status_code == 401
    assert client.delete(adresa).status_code == 401


def test_brisanje_lokacije_brise_slike_ulova(client, adresa, zaglavlja, ulov, lokacija, autor, ribolovac,
                                             riba, token_za, upload_folder):
    """Slike ulova na drugoj lokaciji ostaju."""
    druga = napravi_lokaciju(autor)
    drugi_ulov = napravi_ulov(druga, ribolovac, riba)
    otpremi(client, adresa, zaglavlja)
    ostaje = otpremi(client, url(druga.id, drugi_ulov.id), zaglavlja).get_json()['slika_ulova_url']

    odg = client.delete(f'/api/lokacije/{lokacija.id}', headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 204
    assert fajlovi(upload_folder) == [ime(ostaje)]
