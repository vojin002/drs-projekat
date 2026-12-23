"""Moji ulovi: lista sa svih lokacija, izmena i brisanje (samo onaj ko je zabeležio ulov)."""
from datetime import datetime
from decimal import Decimal

import pytest

from app.extensions import db
from app.models import DnevnikUlova, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe
from tests.slike_alat import napravi_sliku

MOJI = '/api/lokacije/moji-ulovi'


def napravi_lokaciju(autor, naziv='Dunav'):
    podaci = ispravni_podaci(naziv=naziv)
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def napravi_ulov(lokacija, korisnik, riba, tezina='5.00', datum=datetime(2026, 1, 1), slika=None):
    """Upisuje ulov direktno u bazu."""
    ulov = DnevnikUlova(
        tezina=Decimal(tezina), duzina=Decimal('50.00'), datum_ulova=datum, slika_ulova_url=slika,
        id_ribe=riba.id, id_korisnika=korisnik.id, id_lokacije=lokacija.id,
    )
    db.session.add(ulov)
    db.session.commit()
    return ulov


def url(ulov):
    return f'/api/lokacije/{ulov.id_lokacije}/ulovi/{ulov.id}'


def broj_ulova():
    return db.session.scalar(db.select(db.func.count()).select_from(DnevnikUlova))


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def lokacija(autor):
    return napravi_lokaciju(autor)


@pytest.fixture
def ribolovac(napravi_korisnika):
    """Korisnik koji je zabeležio ulov."""
    return napravi_korisnika()


@pytest.fixture
def zaglavlja(ribolovac, token_za):
    return zaglavlje(token_za(ribolovac))


@pytest.fixture
def ribe():
    return napravi_ribe('Som', 'Šaran')


@pytest.fixture
def ulov(lokacija, ribolovac, ribe):
    return napravi_ulov(lokacija, ribolovac, ribe[0])


@pytest.fixture
def izmena(ribe):
    """Ispravni novi podaci za ulov."""
    return {'id_ribe': ribe[1].id, 'tezina': 9.8, 'duzina': 76, 'datum_ulova': '2026-05-09T14:30'}


# ---------- lista mojih ulova ----------

def test_prazna_lista(client, zaglavlja):
    odg = client.get(MOJI, headers=zaglavlja)

    assert odg.status_code == 200
    assert odg.get_json() == {'ulovi': [], 'stranica': 1, 'po_stranici': 20, 'ukupno': 0, 'broj_stranica': 0}


def test_moji_ulovi_sa_svih_lokacija_sa_nazivom_lokacije(client, zaglavlja, lokacija, autor, ribolovac, ribe):
    som, _ = ribe
    tisa = napravi_lokaciju(autor, 'Tisa')
    napravi_ulov(lokacija, ribolovac, som, datum=datetime(2026, 1, 1))
    napravi_ulov(tisa, ribolovac, som, datum=datetime(2026, 6, 1))

    ulovi = client.get(MOJI, headers=zaglavlja).get_json()['ulovi']

    assert [u['lokacija'] for u in ulovi] == [{'id': tisa.id, 'naziv': 'Tisa'}, {'id': lokacija.id, 'naziv': 'Dunav'}]
    assert all(u['korisnik']['id'] == ribolovac.id for u in ulovi)


def test_tudji_ulovi_se_ne_vide(client, zaglavlja, lokacija, autor, ribe):
    napravi_ulov(lokacija, autor, ribe[0])

    assert client.get(MOJI, headers=zaglavlja).get_json()['ukupno'] == 0


def test_stranice_mojih_ulova(client, zaglavlja, lokacija, ribolovac, ribe):
    for tezina in ('1.00', '2.00', '3.00'):
        napravi_ulov(lokacija, ribolovac, ribe[0], tezina=tezina)

    prva = client.get(f'{MOJI}?po_stranici=2', headers=zaglavlja).get_json()
    druga = client.get(f'{MOJI}?po_stranici=2&stranica=2', headers=zaglavlja).get_json()

    assert [u['tezina'] for u in prva['ulovi']] == [3.0, 2.0]  # isti datum: noviji po id-ju je prvi
    assert [u['tezina'] for u in druga['ulovi']] == [1.0]
    assert prva['broj_stranica'] == 2


def test_lista_na_lokaciji_nema_polje_lokacija(client, zaglavlja, ulov, lokacija):
    """Na stranici lokacije je lokacija već poznata."""
    ulovi = client.get(f'/api/lokacije/{lokacija.id}/ulovi', headers=zaglavlja).get_json()['ulovi']

    assert 'lokacija' not in ulovi[0]


def test_neispravni_parametri(client, zaglavlja):
    odg = client.get(f'{MOJI}?po_stranici=101', headers=zaglavlja)

    assert odg.status_code == 400
    assert 'po_stranici' in odg.get_json()['fields']


# ---------- izmena ----------

def test_izmena_svog_ulova(client, zaglavlja, ulov, izmena, ribe, ribolovac):
    odg = client.put(url(ulov), json=izmena, headers=zaglavlja)

    assert odg.status_code == 200
    telo = odg.get_json()
    assert (telo['tezina'], telo['duzina'], telo['datum_ulova']) == (9.8, 76.0, '2026-05-09T14:30:00')
    assert telo['riba'] == {'id': ribe[1].id, 'vrsta': 'Šaran'}
    db.session.refresh(ulov)
    assert (ulov.tezina, ulov.id_ribe) == (Decimal('9.80'), ribe[1].id)
    # Ne menjaju se: ko je zabeležio i gde.
    assert (telo['id'], telo['korisnik']['id'], telo['id_lokacije']) == (ulov.id, ribolovac.id, ulov.id_lokacije)


def test_izmena_ne_dira_sliku(client, zaglavlja, lokacija, ribolovac, ribe, izmena):
    ulov = napravi_ulov(lokacija, ribolovac, ribe[0], slika='/api/slike/' + 'a' * 32 + '.png')

    odg = client.put(url(ulov), json=izmena, headers=zaglavlja)

    assert odg.get_json()['slika_ulova_url'] == '/api/slike/' + 'a' * 32 + '.png'


def test_izmena_menja_rekord(client, zaglavlja, ulov, lokacija, izmena):
    client.put(url(ulov), json={**izmena, 'tezina': 42}, headers=zaglavlja)

    detalji = client.get(f'/api/lokacije/{lokacija.id}', headers=zaglavlja).get_json()
    assert detalji['rekordni_ulov']['tezina'] == 42.0


@pytest.mark.parametrize('polje, vrednost', [
    ('tezina', 0),
    ('datum_ulova', '2999-01-01'),
    ('id_ribe', 999999),
    ('id_korisnika', 1),
])
def test_neispravna_izmena(client, zaglavlja, ulov, izmena, polje, vrednost):
    odg = client.put(url(ulov), json={**izmena, polje: vrednost}, headers=zaglavlja)

    assert odg.status_code == 400
    assert list(odg.get_json()['fields']) == [polje]
    db.session.refresh(ulov)
    assert ulov.tezina == Decimal('5.00')  # ništa nije promenjeno


def test_izmena_mora_da_posalje_sva_polja(client, zaglavlja, ulov):
    odg = client.put(url(ulov), json={'tezina': 6}, headers=zaglavlja)

    assert odg.status_code == 400
    assert set(odg.get_json()['fields']) == {'id_ribe', 'duzina', 'datum_ulova'}


def test_izmena_telo_nije_json(client, zaglavlja, ulov):
    odg = client.put(url(ulov), data='x', content_type='text/plain', headers=zaglavlja)

    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


# ---------- brisanje ----------

def test_brisanje_svog_ulova(client, zaglavlja, ulov):
    odg = client.delete(url(ulov), headers=zaglavlja)

    assert odg.status_code == 204
    assert broj_ulova() == 0


def test_brisanje_brise_samo_taj_ulov(client, zaglavlja, ulov, lokacija, ribolovac, ribe):
    drugi = napravi_ulov(lokacija, ribolovac, ribe[1])

    client.delete(url(ulov), headers=zaglavlja)

    assert db.session.scalars(db.select(DnevnikUlova.id)).all() == [drugi.id]


def test_brisanje_brise_sliku_sa_diska(client, zaglavlja, lokacija, ribolovac, ribe, upload_folder):
    upload_folder.mkdir(parents=True, exist_ok=True)
    ime = 'b' * 32 + '.png'
    (upload_folder / ime).write_bytes(napravi_sliku())
    ulov = napravi_ulov(lokacija, ribolovac, ribe[0], slika=f'/api/slike/{ime}')

    client.delete(url(ulov), headers=zaglavlja)

    assert not (upload_folder / ime).exists()


def test_brisanje_rekorda_vraca_sledeci_najtezi(client, zaglavlja, lokacija, ribolovac, ribe):
    napravi_ulov(lokacija, ribolovac, ribe[0], tezina='3.00')
    rekord = napravi_ulov(lokacija, ribolovac, ribe[0], tezina='9.00')

    client.delete(url(rekord), headers=zaglavlja)

    detalji = client.get(f'/api/lokacije/{lokacija.id}', headers=zaglavlja).get_json()
    assert detalji['rekordni_ulov']['tezina'] == 3.0


# ---------- prava pristupa ----------

@pytest.mark.parametrize('uloga', list(Uloga))
def test_tudji_ulov_ne_moze_da_se_menja_ni_brise(client, ulov, izmena, napravi_korisnika, token_za, uloga):
    drugi = zaglavlje(token_za(napravi_korisnika(uloga=uloga)))

    assert client.put(url(ulov), json=izmena, headers=drugi).status_code == 403
    assert client.delete(url(ulov), headers=drugi).status_code == 403
    assert broj_ulova() == 1


def test_autor_lokacije_ne_dira_tudji_ulov(client, ulov, izmena, autor, token_za):
    zaglavlja = zaglavlje(token_za(autor))

    assert client.put(url(ulov), json=izmena, headers=zaglavlja).status_code == 403
    assert client.delete(url(ulov), headers=zaglavlja).status_code == 403


def test_tudji_ulov_sa_neispravnim_podacima_403_a_ne_400(client, ulov, napravi_korisnika, token_za):
    """Prvo se proverava vlasništvo, pa tek onda podaci."""
    drugi = zaglavlje(token_za(napravi_korisnika()))

    assert client.put(url(ulov), json={}, headers=drugi).status_code == 403


def test_ulov_sa_druge_lokacije_404(client, zaglavlja, ulov, autor, izmena):
    druga = napravi_lokaciju(autor, 'Tisa')
    adresa = f'/api/lokacije/{druga.id}/ulovi/{ulov.id}'

    assert client.put(adresa, json=izmena, headers=zaglavlja).status_code == 404
    assert client.delete(adresa, headers=zaglavlja).status_code == 404
    assert broj_ulova() == 1


def test_nepostojeci_ulov_ili_lokacija_404(client, zaglavlja, ulov, lokacija, izmena):
    for adresa in (f'/api/lokacije/{lokacija.id}/ulovi/999999', f'/api/lokacije/999999/ulovi/{ulov.id}'):
        assert client.put(adresa, json=izmena, headers=zaglavlja).status_code == 404
        assert client.delete(adresa, headers=zaglavlja).status_code == 404


def test_bez_prijave_401(client, ulov, izmena):
    assert client.get(MOJI).status_code == 401
    assert client.put(url(ulov), json=izmena).status_code == 401
    assert client.delete(url(ulov)).status_code == 401
