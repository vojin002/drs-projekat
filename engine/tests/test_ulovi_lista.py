from datetime import datetime
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import DnevnikUlova, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe


def napravi_lokaciju(autor):
    podaci = ispravni_podaci()
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def napravi_ulov(lokacija, korisnik, riba, tezina='5.00', datum=datetime(2026, 1, 1)):
    """Upisuje ulov direktno u bazu."""
    ulov = DnevnikUlova(
        tezina=Decimal(tezina), duzina=Decimal('50.00'), datum_ulova=datum,
        id_ribe=riba.id, id_korisnika=korisnik.id, id_lokacije=lokacija.id,
    )
    db.session.add(ulov)
    db.session.commit()
    return ulov


def tezine(odg):
    return [ulov['tezina'] for ulov in odg.get_json()['ulovi']]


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
def ribe():
    return napravi_ribe('Som', 'Šaran')


def url(lokacija):
    return f'/api/lokacije/{lokacija.id}/ulovi'


def rekord(client, lokacija, zaglavlja):
    return client.get(f'/api/lokacije/{lokacija.id}', headers=zaglavlja).get_json()['rekordni_ulov']


# ---------- lista ----------

def test_prazna_lista(client, zaglavlja, lokacija):
    odg = client.get(url(lokacija), headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'ulovi': [], 'stranica': 1, 'po_stranici': 20, 'ukupno': 0, 'broj_stranica': 0}


def test_sadrzaj_ulova(client, zaglavlja, lokacija, ribolovac, ribe):
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='18.50', datum=datetime(2026, 7, 12, 22, 10))

    ulov = client.get(url(lokacija), headers=zaglavlja).get_json()['ulovi'][0]

    assert ulov.pop('id') > 0
    # Tačno ova polja: mejl ne sme da se vrati.
    assert ulov == {
        'tezina': 18.5,
        'duzina': 50.0,
        'datum_ulova': '2026-07-12T22:10:00',
        'slika_ulova_url': None,
        'id_lokacije': lokacija.id,
        'riba': {'id': som.id, 'vrsta': 'Som'},
        'korisnik': {'id': ribolovac.id, 'ime': 'Pera', 'prezime': 'Perić'},
    }


def test_svaki_ulov_ima_svoju_ribu_i_korisnika(client, zaglavlja, lokacija, autor, ribolovac, ribe):
    som, saran = ribe
    napravi_ulov(lokacija, ribolovac, som, datum=datetime(2026, 3, 1))
    napravi_ulov(lokacija, autor, saran, datum=datetime(2026, 2, 1))

    ulovi = client.get(url(lokacija), headers=zaglavlja).get_json()['ulovi']

    assert [(u['riba']['vrsta'], u['korisnik']['id']) for u in ulovi] == [('Som', ribolovac.id), ('Šaran', autor.id)]


def test_najskoriji_ulov_je_prvi(client, zaglavlja, lokacija, ribolovac, ribe):
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='1.00', datum=datetime(2026, 1, 1))
    napravi_ulov(lokacija, ribolovac, som, tezina='2.00', datum=datetime(2026, 5, 1))

    assert tezine(client.get(url(lokacija), headers=zaglavlja)) == [2.0, 1.0]


def test_samo_ulovi_te_lokacije(client, zaglavlja, lokacija, autor, ribolovac, ribe):
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='1.00')
    napravi_ulov(napravi_lokaciju(autor), ribolovac, som, tezina='2.00')

    odg = client.get(url(lokacija), headers=zaglavlja)

    assert tezine(odg) == [1.0]
    assert odg.get_json()['ukupno'] == 1


def test_stranice(client, zaglavlja, lokacija, ribolovac, ribe):
    som, _ = ribe
    for tezina in ('1.00', '2.00', '3.00'):
        napravi_ulov(lokacija, ribolovac, som, tezina=tezina)

    prva = client.get(f'{url(lokacija)}?po_stranici=2', headers=zaglavlja)
    druga = client.get(f'{url(lokacija)}?po_stranici=2&stranica=2', headers=zaglavlja)

    assert tezine(prva) == [3.0, 2.0]  # isti datum: noviji po id-ju je prvi
    assert tezine(druga) == [1.0]
    assert prva.get_json()['ukupno'] == 3
    assert prva.get_json()['broj_stranica'] == 2


@pytest.mark.parametrize('upit, polje', [
    ('stranica=0', 'stranica'),
    ('po_stranici=101', 'po_stranici'),
    ('strana=2', 'strana'),
])
def test_neispravni_parametri(client, zaglavlja, lokacija, upit, polje):
    odg = client.get(f'{url(lokacija)}?{upit}', headers=zaglavlja)

    assert odg.status_code == 400
    assert polje in odg.get_json()['fields']


def test_nepostojeca_lokacija_404(client, zaglavlja):
    assert client.get('/api/lokacije/999999/ulovi', headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, lokacija):
    assert client.get(url(lokacija)).status_code == 401


# ---------- rekordni ulov ----------

def test_bez_ulova_nema_rekorda(client, zaglavlja, lokacija):
    assert rekord(client, lokacija, zaglavlja) is None


def test_rekord_je_najteza_riba(client, zaglavlja, lokacija, ribolovac, autor, ribe):
    som, saran = ribe
    napravi_ulov(lokacija, ribolovac, saran, tezina='7.20')
    najtezi = napravi_ulov(lokacija, autor, som, tezina='18.50')
    napravi_ulov(lokacija, ribolovac, saran, tezina='9.80')

    odgovor = rekord(client, lokacija, zaglavlja)

    assert odgovor['id'] == najtezi.id
    assert odgovor['tezina'] == 18.5
    assert odgovor['riba'] == {'id': som.id, 'vrsta': 'Som'}
    assert odgovor['korisnik']['id'] == autor.id


def test_tezina_se_poredi_kao_broj_a_ne_kao_tekst(client, zaglavlja, lokacija, ribolovac, ribe):
    """Kao tekst bi "9.00" bilo veće od "10.00"."""
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='9.00')
    napravi_ulov(lokacija, ribolovac, som, tezina='10.00')

    assert rekord(client, lokacija, zaglavlja)['tezina'] == 10.0


def test_kod_iste_tezine_rekord_je_raniji_ulov(client, zaglavlja, lokacija, ribolovac, ribe):
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='5.00', datum=datetime(2026, 6, 1))
    raniji = napravi_ulov(lokacija, ribolovac, som, tezina='5.00', datum=datetime(2026, 3, 1))

    assert rekord(client, lokacija, zaglavlja)['id'] == raniji.id


def test_rekord_druge_lokacije_se_ne_racuna(client, zaglavlja, lokacija, autor, ribolovac, ribe):
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='2.00')
    napravi_ulov(napravi_lokaciju(autor), ribolovac, som, tezina='50.00')

    assert rekord(client, lokacija, zaglavlja)['tezina'] == 2.0


def test_novi_ulov_preko_api_postaje_rekord(client, zaglavlja, lokacija, ribolovac, ribe):
    som, _ = ribe
    napravi_ulov(lokacija, ribolovac, som, tezina='5.00')

    odg = client.post(url(lokacija), headers=zaglavlja, json={
        'id_ribe': som.id, 'tezina': 6, 'duzina': 70, 'datum_ulova': '2026-08-03T06:45'})

    assert rekord(client, lokacija, zaglavlja)['id'] == odg.get_json()['id']
