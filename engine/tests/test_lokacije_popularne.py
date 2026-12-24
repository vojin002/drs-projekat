"""Najpopularnije lokacije: redosled, Redis keš (TTL) i brisanje keša pri promenama."""
import json
from datetime import datetime

import pytest
from redis.exceptions import ConnectionError as RedisConnectionError

from app.extensions import db
from app.models import Lokacija, Ocena, Omiljena
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe
from tests.slike_alat import fajl, napravi_sliku

URL = '/api/lokacije'
POPULARNE = f'{URL}/popularne'
KLJUC = 'lokacije:popularne'


def napravi_lokaciju(autor, naziv, datum=datetime(2026, 1, 1)):
    """Upisuje lokaciju direktno u bazu, bez keša."""
    podaci = ispravni_podaci(naziv=naziv)
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id, datum_objavljivanja=datum)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def oceni_u_bazi(lokacija, korisnici, *vrednosti):
    for korisnik, vrednost in zip(korisnici, vrednosti):
        db.session.add(Ocena(vrednost=vrednost, id_korisnika=korisnik.id, id_lokacije=lokacija.id))
    db.session.commit()


def omiljena_u_bazi(lokacija, korisnici, broj):
    for korisnik in korisnici[:broj]:
        db.session.add(Omiljena(id_korisnika=korisnik.id, id_lokacije=lokacija.id))
    db.session.commit()


def nazivi(client, zaglavlja):
    odg = client.get(POPULARNE, headers=zaglavlja)
    assert odg.status_code == 200
    return [lokacija['naziv'] for lokacija in odg.get_json()['lokacije']]


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR)


@pytest.fixture
def ribolovci(napravi_korisnika):
    return [napravi_korisnika() for _ in range(3)]


@pytest.fixture
def zaglavlja(ribolovci, token_za):
    return zaglavlje(token_za(ribolovci[0]))


# ---------- redosled ----------

def test_prazna_lista(client, zaglavlja):
    assert client.get(POPULARNE, headers=zaglavlja).get_json() == {'lokacije': []}


def test_redosled_po_oceni_pa_omiljenim_pa_novijoj(client, zaglavlja, autor, ribolovci):
    """Ocena 4.5 iz 2 ocene ide pre 4.0 iz 3 ocene; kod iste ocene odlučuju omiljene, pa datum."""
    a = napravi_lokaciju(autor, 'Četiri i po')
    b = napravi_lokaciju(autor, 'Četiri, malo omiljenih')
    c = napravi_lokaciju(autor, 'Četiri, više omiljenih')
    d = napravi_lokaciju(autor, 'Bez ocena, starija', datum=datetime(2026, 1, 1))
    e = napravi_lokaciju(autor, 'Bez ocena, novija', datum=datetime(2026, 6, 1))
    oceni_u_bazi(a, ribolovci, 5, 4)
    oceni_u_bazi(b, ribolovci, 4, 4, 4)
    oceni_u_bazi(c, ribolovci, 4)
    omiljena_u_bazi(b, ribolovci, 1)
    omiljena_u_bazi(c, ribolovci, 3)
    omiljena_u_bazi(d, ribolovci, 3)  # omiljene bez ocena ne prestižu ocenjene
    _ = e

    assert nazivi(client, zaglavlja) == [
        'Četiri i po', 'Četiri, više omiljenih', 'Četiri, malo omiljenih', 'Bez ocena, starija', 'Bez ocena, novija',
    ]


def test_najvise_10_lokacija(client, zaglavlja, autor):
    for i in range(12):
        napravi_lokaciju(autor, f'Lokacija {i}')

    assert len(nazivi(client, zaglavlja)) == 10


def test_sadrzaj_stavke(client, zaglavlja, autor, ribolovci):
    lokacija = napravi_lokaciju(autor, 'Dunav')
    oceni_u_bazi(lokacija, ribolovci, 5, 4, 4)
    omiljena_u_bazi(lokacija, ribolovci, 2)

    stavka = client.get(POPULARNE, headers=zaglavlja).get_json()['lokacije'][0]

    assert stavka['id'] == lokacija.id
    assert (stavka['prosecna_ocena'], stavka['broj_ocena'], stavka['broj_omiljenih']) == (4.33, 3, 2)
    assert stavka['geo_sirina'] == 44.83  # isti oblik kao u listi lokacija
    assert 'ribe' not in stavka


def test_bez_prijave_401(client):
    assert client.get(POPULARNE).status_code == 401


# ---------- keš ----------

def test_lista_se_upisuje_u_kes_sa_ttl(client, zaglavlja, autor, lazni_redis):
    napravi_lokaciju(autor, 'Dunav')

    nazivi(client, zaglavlja)

    assert [l['naziv'] for l in json.loads(lazni_redis.get(KLJUC))] == ['Dunav']
    assert 0 < lazni_redis.ttl(KLJUC) <= 600


def test_drugi_zahtev_cita_iz_kesa(client, zaglavlja, autor):
    """Promena direktno u bazi (mimo API-ja) ne vidi se dok keš važi."""
    napravi_lokaciju(autor, 'Dunav')
    nazivi(client, zaglavlja)
    napravi_lokaciju(autor, 'Tisa')

    assert nazivi(client, zaglavlja) == ['Dunav']


def test_posle_isteka_kesa_lista_se_racuna_ponovo(client, zaglavlja, autor, lazni_redis):
    napravi_lokaciju(autor, 'Dunav')
    nazivi(client, zaglavlja)
    napravi_lokaciju(autor, 'Tisa', datum=datetime(2026, 6, 1))

    lazni_redis.delete(KLJUC)  # isto što i istek TTL-a

    assert nazivi(client, zaglavlja) == ['Tisa', 'Dunav']


def test_redis_ne_radi_lista_iz_baze(client, zaglavlja, autor, lazni_redis, monkeypatch):
    napravi_lokaciju(autor, 'Dunav')

    def pao(*args, **kwargs):
        raise RedisConnectionError('Redis ne radi')

    for metoda in ('get', 'set', 'delete'):
        monkeypatch.setattr(lazni_redis, metoda, pao)

    assert nazivi(client, zaglavlja) == ['Dunav']


def test_redis_ne_radi_promene_i_dalje_rade(client, zaglavlja, autor, lazni_redis, monkeypatch):
    """Ocena se snima i kad keš ne može da se obriše."""
    lokacija = napravi_lokaciju(autor, 'Dunav')

    def pao(*args, **kwargs):
        raise RedisConnectionError('Redis ne radi')

    monkeypatch.setattr(lazni_redis, 'delete', pao)

    assert client.put(f'{URL}/{lokacija.id}/ocena', json={'ocena': 5}, headers=zaglavlja).status_code == 200


# ---------- brisanje keša pri promenama ----------

@pytest.fixture
def kesirano(client, zaglavlja, autor, token_za, lazni_redis):
    """Lokacija čija je lista popularnih već u kešu, i token njenog autora."""
    som, = napravi_ribe('Som')
    autor_zaglavlja = zaglavlje(token_za(autor))
    odg = client.post(URL, json=ispravni_podaci(ribe=[som.id]), headers=autor_zaglavlja)
    nazivi(client, zaglavlja)
    assert lazni_redis.exists(KLJUC)
    return {'id': odg.get_json()['id'], 'autor': autor_zaglavlja, 'som': som.id}


def obrisan(lazni_redis):
    return not lazni_redis.exists(KLJUC)


def test_dodavanje_lokacije_brise_kes(client, kesirano, lazni_redis):
    podaci = ispravni_podaci(ribe=[kesirano['som']], naziv='Nova')

    client.post(URL, json=podaci, headers=kesirano['autor'])

    assert obrisan(lazni_redis)


def test_izmena_lokacije_brise_kes(client, zaglavlja, kesirano, lazni_redis):
    podaci = ispravni_podaci(ribe=[kesirano['som']], naziv='Novi naziv')

    client.put(f'{URL}/{kesirano["id"]}', json=podaci, headers=kesirano['autor'])

    assert obrisan(lazni_redis)
    assert nazivi(client, zaglavlja) == ['Novi naziv']


def test_brisanje_lokacije_brise_kes(client, zaglavlja, kesirano, lazni_redis):
    client.delete(f'{URL}/{kesirano["id"]}', headers=kesirano['autor'])

    assert obrisan(lazni_redis)
    assert nazivi(client, zaglavlja) == []


def test_slika_lokacije_brise_kes(client, kesirano, lazni_redis):
    adresa = f'{URL}/{kesirano["id"]}/slika'
    client.put(adresa, data={'slika': fajl(napravi_sliku())}, headers=kesirano['autor'],
               content_type='multipart/form-data')
    assert obrisan(lazni_redis)

    lazni_redis.set(KLJUC, '[]')
    client.delete(adresa, headers=kesirano['autor'])
    assert obrisan(lazni_redis)


def test_ocena_brise_kes(client, zaglavlja, kesirano, lazni_redis):
    client.put(f'{URL}/{kesirano["id"]}/ocena', json={'ocena': 5}, headers=zaglavlja)

    assert obrisan(lazni_redis)
    assert client.get(POPULARNE, headers=zaglavlja).get_json()['lokacije'][0]['prosecna_ocena'] == 5


def test_omiljene_brisu_kes(client, zaglavlja, kesirano, lazni_redis):
    adresa = f'{URL}/{kesirano["id"]}/omiljena'
    client.put(adresa, headers=zaglavlja)
    assert obrisan(lazni_redis)
    assert client.get(POPULARNE, headers=zaglavlja).get_json()['lokacije'][0]['broj_omiljenih'] == 1

    assert lazni_redis.exists(KLJUC)  # GET iznad je ponovo napunio keš
    client.delete(adresa, headers=zaglavlja)
    assert obrisan(lazni_redis)
