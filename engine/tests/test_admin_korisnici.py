import uuid
from datetime import datetime

import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import DnevnikUlova, Komentar, Korisnik, Lokacija, Ocena, ZahtevZaUlogu
from app.models.enums import Uloga, ZahtevStatus
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci, napravi_ribe
from tests.slike_alat import napravi_sliku

URL = '/api/korisnici'


@pytest.fixture
def admin(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.ADMIN, email='admin@primer.rs')


@pytest.fixture
def kao(token_za):
    return lambda korisnik: zaglavlje(token_za(korisnik))


def postoji(model, id_reda):
    db.session.expire_all()
    return db.session.get(model, id_reda) is not None


# ---------- lista ----------

@pytest.fixture
def korisnici(napravi_korisnika, admin):
    def napravi(ime, prezime, email, uloga, datum):
        k = napravi_korisnika(uloga=uloga, email=email)
        k.ime, k.prezime, k.datum_pridruzivanja = ime, prezime, datum
        db.session.commit()
        return k

    # Podrazumevano ime iz fixture-a je "Pera Perić", što bi se poklopilo sa pretragom.
    admin.ime, admin.prezime, admin.datum_pridruzivanja = 'Admin', 'Glavni', datetime(2026, 1, 1)
    db.session.commit()
    return {
        'ana': napravi('Ana', 'Perić', 'ana@primer.rs', Uloga.RIBOLOVAC, datetime(2026, 3, 1)),
        'marko': napravi('Marko', 'Marković', 'marko@ribe.rs', Uloga.AUTOR, datetime(2026, 4, 1)),
        'jovan': napravi('Jovan', 'Jovanović', 'jovan_pera@primer.rs', Uloga.RIBOLOVAC, datetime(2026, 5, 1)),
        'admin': admin,
    }


def ids(odg):
    return [k['id'] for k in odg.get_json()['korisnici']]


def test_lista_svih_od_najnovijeg(client, admin, kao, korisnici):
    odg = client.get(URL, headers=kao(admin))
    assert odg.status_code == 200
    telo = odg.get_json()
    assert ids(odg) == [korisnici[k].id for k in ('jovan', 'marko', 'ana', 'admin')]
    assert (telo['stranica'], telo['po_stranici'], telo['ukupno'], telo['broj_stranica']) == (1, 20, 4, 1)

    prvi = telo['korisnici'][0]
    assert prvi['email'] == 'jovan_pera@primer.rs'
    assert prvi['uloga'] == 'ribolovac'
    assert 'lozinka' not in prvi


@pytest.mark.parametrize('uloga,ocekivani', [
    ('ribolovac', ['jovan', 'ana']), ('autor', ['marko']), ('admin', ['admin']),
])
def test_filter_po_ulozi(client, admin, kao, korisnici, uloga, ocekivani):
    odg = client.get(f'{URL}?uloga={uloga}', headers=kao(admin))
    assert ids(odg) == [korisnici[k].id for k in ocekivani]


@pytest.mark.parametrize('pretraga,ocekivani', [
    ('ana', ['ana']),                 # ime
    ('MARKOVIĆ', ['marko']),          # prezime, velika slova
    ('peric', ['ana']),               # bez kvačica nalazi "Perić"
    ('ribe.rs', ['marko']),           # email
    ('ana perić', ['ana']),           # više reči: svaka mora da se nađe
    ('ana marko', []),
    ('pera', ['jovan']),              # deo emaila jovan_pera@...
    ('primer.rs', ['jovan', 'ana', 'admin']),
    ('nema-takvog', []),
])
def test_pretraga(client, admin, kao, korisnici, pretraga, ocekivani):
    odg = client.get(URL, headers=kao(admin), query_string={'pretraga': pretraga})
    assert ids(odg) == [korisnici[k].id for k in ocekivani]


def test_pretraga_specijalni_znaci_nisu_dzokeri(client, admin, kao, korisnici):
    # % i _ su doslovni znaci, a ne LIKE džokeri.
    assert ids(client.get(URL, headers=kao(admin), query_string={'pretraga': '%'})) == []
    assert ids(client.get(URL, headers=kao(admin), query_string={'pretraga': 'n_p'})) == [korisnici['jovan'].id]
    assert ids(client.get(URL, headers=kao(admin), query_string={'pretraga': 'a_a'})) == []


def test_pretraga_i_uloga_zajedno(client, admin, kao, korisnici):
    odg = client.get(URL, headers=kao(admin), query_string={'pretraga': 'primer', 'uloga': 'ribolovac'})
    assert ids(odg) == [korisnici['jovan'].id, korisnici['ana'].id]


def test_prazna_pretraga_vraca_sve(client, admin, kao, korisnici):
    assert len(ids(client.get(URL, headers=kao(admin), query_string={'pretraga': '   '}))) == 4


def test_stranicenje(client, admin, kao, korisnici):
    telo = client.get(f'{URL}?stranica=2&po_stranici=3', headers=kao(admin)).get_json()
    assert [k['id'] for k in telo['korisnici']] == [korisnici['admin'].id]
    assert (telo['ukupno'], telo['broj_stranica']) == (4, 2)
    assert client.get(f'{URL}?stranica=5', headers=kao(admin)).get_json()['korisnici'] == []


@pytest.mark.parametrize('upit', [
    'uloga=kralj', 'uloga=', 'stranica=0', 'po_stranici=101', 'nesto=1', 'pretraga=' + 'x' * 101,
])
def test_neispravni_parametri(client, admin, kao, upit):
    odg = client.get(f'{URL}?{upit}', headers=kao(admin))
    assert odg.status_code == 400
    assert 'fields' in odg.get_json()


@pytest.mark.parametrize('uloga', [Uloga.RIBOLOVAC, Uloga.AUTOR])
def test_lista_ne_admin_403(client, napravi_korisnika, kao, uloga):
    odg = client.get(URL, headers=kao(napravi_korisnika(uloga=uloga)))
    assert odg.status_code == 403
    assert odg.get_json() == {'error': 'Nemate dozvolu za ovu akciju.'}


def test_lista_bez_tokena_401(client):
    assert client.get(URL).status_code == 401


# ---------- brisanje: osnovno ----------

def test_brisanje_ribolovca(client, admin, kao, napravi_korisnika):
    korisnik = napravi_korisnika()
    odg = client.delete(f'{URL}/{korisnik.id}', headers=kao(admin))
    assert odg.status_code == 204
    assert odg.data == b''
    assert not postoji(Korisnik, korisnik.id)


def test_brisanje_samog_sebe_409(client, admin, kao):
    odg = client.delete(f'{URL}/{admin.id}', headers=kao(admin))
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Ne možete da obrišete sopstveni nalog.'}
    assert postoji(Korisnik, admin.id)


def test_brisanje_drugog_admina_409(client, admin, kao, napravi_korisnika):
    drugi = napravi_korisnika(uloga=Uloga.ADMIN, email='admin2@primer.rs')
    odg = client.delete(f'{URL}/{drugi.id}', headers=kao(admin))
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Administratorski nalog ne može da se obriše.'}
    assert postoji(Korisnik, drugi.id)


def test_brisanje_nepostojeceg_404(client, admin, kao):
    odg = client.delete(f'{URL}/999999', headers=kao(admin))
    assert odg.status_code == 404
    assert odg.get_json() == {'error': 'Korisnik nije pronađen.'}


def test_dvostruko_brisanje(client, admin, kao, napravi_korisnika):
    korisnik = napravi_korisnika()
    assert client.delete(f'{URL}/{korisnik.id}', headers=kao(admin)).status_code == 204
    assert client.delete(f'{URL}/{korisnik.id}', headers=kao(admin)).status_code == 404


@pytest.mark.parametrize('uloga', [Uloga.RIBOLOVAC, Uloga.AUTOR])
def test_brisanje_ne_admin_403(client, napravi_korisnika, kao, uloga):
    zrtva = napravi_korisnika(email='zrtva@primer.rs')
    napadac = napravi_korisnika(uloga=uloga, email='napadac@primer.rs')
    odg = client.delete(f'{URL}/{zrtva.id}', headers=kao(napadac))
    assert odg.status_code == 403
    assert postoji(Korisnik, zrtva.id)


def test_korisnik_ne_brise_sebe_preko_admin_rute(client, napravi_korisnika, kao):
    korisnik = napravi_korisnika()
    assert client.delete(f'{URL}/{korisnik.id}', headers=kao(korisnik)).status_code == 403
    assert postoji(Korisnik, korisnik.id)


def test_brisanje_bez_tokena_401(client, napravi_korisnika):
    korisnik = napravi_korisnika()
    assert client.delete(f'{URL}/{korisnik.id}').status_code == 401
    assert postoji(Korisnik, korisnik.id)


# ---------- stari token posle brisanja ----------

@pytest.mark.parametrize('metoda,putanja', [
    ('get', '/api/auth/ja'), ('get', '/api/korisnici/profil'), ('post', '/api/zahtevi-za-ulogu'),
    ('post', '/api/auth/odjava'),
])
def test_stari_token_odmah_401(client, admin, kao, napravi_korisnika, metoda, putanja):
    korisnik = napravi_korisnika()
    token = kao(korisnik)
    assert client.get('/api/auth/ja', headers=token).status_code == 200

    client.delete(f'{URL}/{korisnik.id}', headers=kao(admin))

    odg = getattr(client, metoda)(putanja, headers=token)
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Korisnik ne postoji.'}


def test_obrisani_admin_rute_401_a_ne_403(client, admin, kao, napravi_korisnika):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    token = kao(autor)
    client.delete(f'{URL}/{autor.id}', headers=kao(admin))
    assert client.get(URL, headers=token).status_code == 401


def test_obrisani_ne_moze_da_se_prijavi(client, admin, kao, napravi_korisnika):
    korisnik = napravi_korisnika(email='bivsi@primer.rs')
    client.delete(f'{URL}/{korisnik.id}', headers=kao(admin))
    odg = client.post('/api/auth/prijava', json={'email': 'bivsi@primer.rs', 'lozinka': 'tajna-lozinka-123'})
    assert odg.status_code == 401


def test_zahtev_obrisanog_nestaje_iz_liste(client, admin, kao, napravi_korisnika):
    korisnik = napravi_korisnika()
    client.post('/api/zahtevi-za-ulogu', headers=kao(korisnik))
    client.delete(f'{URL}/{korisnik.id}', headers=kao(admin))
    assert client.get('/api/zahtevi-za-ulogu', headers=kao(admin)).get_json()['zahtevi'] == []


# ---------- brisanje slika sa diska ----------

def slika_na_disku(upload_folder):
    """Pravi fajl kao modul za slike i vraća putanju za bazu."""
    upload_folder.mkdir(parents=True, exist_ok=True)
    ime = f'{uuid.uuid4().hex}.png'
    (upload_folder / ime).write_bytes(napravi_sliku())
    return f'/api/slike/{ime}'


def fajl(upload_folder, putanja):
    return upload_folder / putanja.rsplit('/', 1)[1]


def lokacija_za(autor, slika=None):
    podaci = ispravni_podaci()
    podaci.pop('ribe')
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id, slika_lokacije_url=slika)
    db.session.add(lokacija)
    db.session.commit()
    return lokacija


def komentar(korisnik, lokacija, slika=None):
    k = Komentar(naslov='Naslov', tekst='Tekst', id_korisnika=korisnik.id, id_lokacije=lokacija.id,
                 slika_ulova_url=slika)
    db.session.add(k)
    db.session.commit()
    return k


def ulov(korisnik, lokacija, riba, slika=None):
    u = DnevnikUlova(tezina=2.5, duzina=40, datum_ulova=datetime(2026, 12, 1), id_ribe=riba.id,
                     id_korisnika=korisnik.id, id_lokacije=lokacija.id, slika_ulova_url=slika)
    db.session.add(u)
    db.session.commit()
    return u


@pytest.fixture
def svet(napravi_korisnika, upload_folder):
    """Autor sa slikama svuda, i tuđe slike koje moraju da ostanu."""
    autor = napravi_korisnika(uloga=Uloga.AUTOR, email='autor@primer.rs')
    drugi = napravi_korisnika(email='drugi@primer.rs')
    drugi_autor = napravi_korisnika(uloga=Uloga.AUTOR, email='drugi.autor@primer.rs')
    som, = napravi_ribe('Som')
    s = lambda: slika_na_disku(upload_folder)  # noqa: E731

    autor.profilna_slika_url = s()
    drugi.profilna_slika_url = s()
    db.session.commit()

    njegova = lokacija_za(autor, s())
    njegova_bez_slike = lokacija_za(autor)
    tudja = lokacija_za(drugi_autor, s())

    brise_se = {
        'profilna': autor.profilna_slika_url,
        'lokacija': njegova.slika_lokacije_url,
        'njegov_komentar_na_tudjoj': komentar(autor, tudja, s()).slika_ulova_url,
        'tudji_komentar_na_njegovoj': komentar(drugi, njegova, s()).slika_ulova_url,
        'njegov_ulov_na_tudjoj': ulov(autor, tudja, som, s()).slika_ulova_url,
        'tudji_ulov_na_njegovoj': ulov(drugi, njegova_bez_slike, som, s()).slika_ulova_url,
    }
    ostaje = {
        'profilna_drugog': drugi.profilna_slika_url,
        'tudja_lokacija': tudja.slika_lokacije_url,
        'tudji_komentar_na_tudjoj': komentar(drugi, tudja, s()).slika_ulova_url,
        'tudji_ulov_na_tudjoj': ulov(drugi, tudja, som, s()).slika_ulova_url,
    }
    return {'autor': autor, 'drugi': drugi, 'njegova': njegova, 'tudja': tudja,
            'brise_se': brise_se, 'ostaje': ostaje}


def test_brisanje_autora_brise_sve_slike(client, admin, kao, svet, upload_folder):
    for putanja in [*svet['brise_se'].values(), *svet['ostaje'].values()]:
        assert fajl(upload_folder, putanja).exists()

    assert client.delete(f'{URL}/{svet["autor"].id}', headers=kao(admin)).status_code == 204

    for naziv, putanja in svet['brise_se'].items():
        assert not fajl(upload_folder, putanja).exists(), naziv
    for naziv, putanja in svet['ostaje'].items():
        assert fajl(upload_folder, putanja).exists(), naziv
    assert len(list(upload_folder.iterdir())) == len(svet['ostaje'])


def test_brisanje_autora_brise_lokacije_i_redove(client, admin, kao, svet):
    id_njegove, id_tudje = svet['njegova'].id, svet['tudja'].id
    client.delete(f'{URL}/{svet["autor"].id}', headers=kao(admin))

    db.session.expire_all()
    assert not postoji(Lokacija, id_njegove)
    assert postoji(Lokacija, id_tudje)
    assert db.session.scalars(select(Komentar).where(Komentar.id_lokacije == id_njegove)).all() == []
    assert db.session.scalars(select(DnevnikUlova).where(DnevnikUlova.id_lokacije == id_njegove)).all() == []
    # Tuđa lokacija zadržava tuđe komentare i ulove, a gubi samo autorove.
    preostali = db.session.scalars(select(Komentar).where(Komentar.id_lokacije == id_tudje)).all()
    assert [k.id_korisnika for k in preostali] == [svet['drugi'].id]
    assert postoji(Korisnik, svet['drugi'].id)


def test_fajlovi_ostaju_ako_commit_padne(client, admin, kao, svet, upload_folder, monkeypatch):
    def pukni():
        raise RuntimeError('baza pala')
    monkeypatch.setattr(db.session, 'commit', pukni)
    odg = client.delete(f'{URL}/{svet["autor"].id}', headers=kao(admin))
    monkeypatch.undo()

    assert odg.status_code == 500
    db.session.rollback()
    assert postoji(Korisnik, svet['autor'].id)
    for putanja in svet['brise_se'].values():
        assert fajl(upload_folder, putanja).exists()


def test_fajl_koji_vec_ne_postoji_ne_smeta(client, admin, kao, svet, upload_folder):
    fajl(upload_folder, svet['brise_se']['profilna']).unlink()
    assert client.delete(f'{URL}/{svet["autor"].id}', headers=kao(admin)).status_code == 204
    assert not fajl(upload_folder, svet['brise_se']['lokacija']).exists()


def test_brisanje_korisnika_bez_slika(client, admin, kao, napravi_korisnika, upload_folder):
    korisnik = napravi_korisnika()
    assert client.delete(f'{URL}/{korisnik.id}', headers=kao(admin)).status_code == 204
    assert not upload_folder.exists() or list(upload_folder.iterdir()) == []


def test_tudja_putanja_u_bazi_se_ne_dira(client, admin, kao, napravi_korisnika, upload_folder, tmp_path):
    # Putanja koja nije iz modula za slike (npr. ../) ne sme da obriše fajl van foldera.
    van = tmp_path / 'van.png'
    van.write_bytes(b'x')
    korisnik = napravi_korisnika()
    korisnik.profilna_slika_url = '/api/slike/../van.png'
    db.session.commit()
    assert client.delete(f'{URL}/{korisnik.id}', headers=kao(admin)).status_code == 204
    assert van.exists()


def test_brisanje_autora_preko_api_slika(client, admin, kao, napravi_korisnika, upload_folder):
    """Ceo tok kroz prave rute: profilna slika i slika lokacije postavljene preko API-ja."""
    from tests.slike_alat import fajl as multipart
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    som, = napravi_ribe('Som')

    profilna = client.put('/api/korisnici/profil/slika', headers=kao(autor),
                          data={'slika': multipart(napravi_sliku())},
                          content_type='multipart/form-data').get_json()['profilna_slika_url']
    id_lok = client.post('/api/lokacije', headers=kao(autor),
                         json=ispravni_podaci(ribe=[som.id])).get_json()['id']
    odg = client.put(f'/api/lokacije/{id_lok}/slika', headers=kao(autor),
                     data={'slika': multipart(napravi_sliku('JPEG'), 'l.jpg')}, content_type='multipart/form-data')
    assert odg.status_code == 200
    slika_lokacije = db.session.get(Lokacija, id_lok).slika_lokacije_url

    assert client.delete(f'{URL}/{autor.id}', headers=kao(admin)).status_code == 204
    assert not fajl(upload_folder, profilna).exists()
    assert not fajl(upload_folder, slika_lokacije).exists()
    assert client.get(profilna).status_code == 404


def test_odluke_obrisanog_su_obrisane_a_ocene_tudjih_ostaju(client, admin, kao, napravi_korisnika):
    ribolovac = napravi_korisnika()
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    lokacija = lokacija_za(autor)
    db.session.add_all([
        ZahtevZaUlogu(id_korisnika=ribolovac.id, zahtev_status=ZahtevStatus.NA_CEKANJU),
        Ocena(vrednost=5, id_korisnika=ribolovac.id, id_lokacije=lokacija.id),
    ])
    db.session.commit()

    client.delete(f'{URL}/{ribolovac.id}', headers=kao(admin))
    db.session.expire_all()
    assert db.session.scalars(select(ZahtevZaUlogu)).all() == []
    assert db.session.scalars(select(Ocena)).all() == []
    assert postoji(Lokacija, lokacija.id)  # tuđa lokacija ostaje
