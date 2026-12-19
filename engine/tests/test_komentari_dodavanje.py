import pytest

from app.extensions import db
from app.models import Komentar, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

KOMENTAR = {'naslov': 'Odlično mesto', 'tekst': 'Som je radio celo veče.'}


def url(id_lokacije):
    return f'/api/lokacije/{id_lokacije}/komentari'


def broj_komentara():
    return db.session.scalar(db.select(db.func.count()).select_from(Komentar))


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
def ribolovac(napravi_korisnika):
    return napravi_korisnika()


@pytest.fixture
def zaglavlja(ribolovac, token_za):
    return zaglavlje(token_za(ribolovac))


def test_uspesno_dodavanje(client, zaglavlja, ribolovac, lokacija):
    odg = client.post(url(lokacija.id), json=KOMENTAR, headers=zaglavlja)

    assert odg.status_code == 201
    telo = odg.get_json()
    komentar = db.session.get(Komentar, telo['id'])
    assert (komentar.naslov, komentar.tekst) == (KOMENTAR['naslov'], KOMENTAR['tekst'])
    assert (komentar.id_korisnika, komentar.id_lokacije) == (ribolovac.id, lokacija.id)
    assert telo['naslov'] == KOMENTAR['naslov']
    assert telo['tekst'] == KOMENTAR['tekst']
    assert telo['datum'] is not None
    assert telo['slika_ulova_url'] is None
    # Tačno ova polja: mejl ne sme da se vrati.
    assert telo['korisnik'] == {'id': ribolovac.id, 'ime': 'Pera', 'prezime': 'Perić'}


@pytest.mark.parametrize('uloga', list(Uloga))
def test_svaka_uloga_moze_da_komentarise(client, napravi_korisnika, token_za, lokacija, uloga):
    zaglavlja = zaglavlje(token_za(napravi_korisnika(uloga=uloga)))

    assert client.post(url(lokacija.id), json=KOMENTAR, headers=zaglavlja).status_code == 201


def test_autor_komentarise_svoju_lokaciju(client, token_za, autor, lokacija):
    odg = client.post(url(lokacija.id), json=KOMENTAR, headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 201


def test_razmaci_se_skracuju(client, zaglavlja, lokacija):
    odg = client.post(url(lokacija.id), json={'naslov': '  Super ', 'tekst': ' Ok\n'}, headers=zaglavlja)

    assert odg.get_json()['naslov'] == 'Super'
    assert odg.get_json()['tekst'] == 'Ok'


def test_najveca_dozvoljena_duzina(client, zaglavlja, lokacija):
    odg = client.post(url(lokacija.id), json={'naslov': 'š' * 100, 'tekst': 'š' * 5000}, headers=zaglavlja)

    assert odg.status_code == 201


@pytest.mark.parametrize('polje, vrednost', [
    ('naslov', ''),
    ('naslov', '   '),
    ('naslov', None),
    ('naslov', 5),
    ('naslov', 'a' * 101),
    ('tekst', ''),
    ('tekst', '   '),
    ('tekst', None),
    ('tekst', 'a' * 5001),
    ('id_korisnika', 1),  # korisnik se uzima iz tokena, ne iz zahteva
])
def test_neispravni_podaci(client, zaglavlja, lokacija, polje, vrednost):
    odg = client.post(url(lokacija.id), json={**KOMENTAR, polje: vrednost}, headers=zaglavlja)

    assert odg.status_code == 400
    assert list(odg.get_json()['fields']) == [polje]
    assert broj_komentara() == 0


def test_prazan_zahtev(client, zaglavlja, lokacija):
    odg = client.post(url(lokacija.id), json={}, headers=zaglavlja)

    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == {'naslov', 'tekst'}


def test_nepostojeca_lokacija_404(client, zaglavlja):
    assert client.post(url(999999), json=KOMENTAR, headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, lokacija):
    assert client.post(url(lokacija.id), json=KOMENTAR).status_code == 401
    assert broj_komentara() == 0
