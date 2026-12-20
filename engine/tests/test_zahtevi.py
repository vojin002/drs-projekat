from datetime import datetime

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models import Korisnik, ZahtevZaUlogu
from app.models.enums import Uloga, ZahtevStatus
from app.zahtevi.services import zahtevi as servis
from tests.conftest import zaglavlje

URL = '/api/zahtevi-za-ulogu'
MOJI = f'{URL}/moji'


def odobri_url(id_zahteva):
    return f'{URL}/{id_zahteva}/odobri'


def odbij_url(id_zahteva):
    return f'{URL}/{id_zahteva}/odbij'


@pytest.fixture
def mejlovi(monkeypatch):
    """Beleži pozive posalji_mejl umesto slanja."""
    pozivi = []

    def lazni(primalac, naslov, tekst):
        pozivi.append({'primalac': primalac, 'naslov': naslov, 'tekst': tekst})
        return True
    monkeypatch.setattr(servis, 'posalji_mejl', lazni)
    return pozivi


@pytest.fixture
def ribolovac(napravi_korisnika):
    return napravi_korisnika(email='riba@primer.rs')


@pytest.fixture
def admin(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.ADMIN, email='admin@primer.rs')


@pytest.fixture
def kao(token_za):
    return lambda korisnik: zaglavlje(token_za(korisnik))


def napravi_zahtev(korisnik, status=ZahtevStatus.NA_CEKANJU, poslat=None, admin=None, razlog=None):
    zahtev = ZahtevZaUlogu(
        id_korisnika=korisnik.id,
        zahtev_status=status,
        datum_slanja=poslat or datetime(2026, 12, 1, 12, 0),
        id_admina=admin.id if admin else None,
        razlog_odbijanja=razlog,
        datum_odluke=datetime(2026, 12, 2, 9, 0) if status != ZahtevStatus.NA_CEKANJU else None,
    )
    db.session.add(zahtev)
    db.session.commit()
    return zahtev


def broj_zahteva(korisnik):
    return db.session.scalar(select(func.count()).select_from(ZahtevZaUlogu)
                             .where(ZahtevZaUlogu.id_korisnika == korisnik.id))


# ---------- podnošenje ----------

def test_ribolovac_salje_zahtev(client, ribolovac, kao):
    odg = client.post(URL, headers=kao(ribolovac))
    assert odg.status_code == 201
    telo = odg.get_json()
    assert telo['status'] == 'na_cekanju'
    assert telo['razlog_odbijanja'] is None
    assert telo['datum_odluke'] is None
    assert telo['datum_slanja']
    assert telo['admin'] is None
    assert telo['korisnik'] == {'id': ribolovac.id, 'ime': 'Pera', 'prezime': 'Perić',
                                'email': 'riba@primer.rs', 'uloga': 'ribolovac'}

    zahtev = db.session.get(ZahtevZaUlogu, telo['id'])
    assert zahtev.id_korisnika == ribolovac.id
    assert zahtev.zahtev_status == ZahtevStatus.NA_CEKANJU
    db.session.refresh(ribolovac)
    assert ribolovac.uloga == Uloga.RIBOLOVAC  # uloga se menja tek odobravanjem


def test_telo_se_ignorise(client, ribolovac, kao):
    # Klijent ne može da podmetne status, korisnika ni admina.
    odg = client.post(URL, headers=kao(ribolovac), json={
        'status': 'odobren', 'id_korisnika': 999, 'id_admina': 1})
    assert odg.status_code == 201
    assert odg.get_json()['status'] == 'na_cekanju'
    assert odg.get_json()['korisnik']['id'] == ribolovac.id


def test_dupli_zahtev_409(client, ribolovac, kao):
    assert client.post(URL, headers=kao(ribolovac)).status_code == 201
    odg = client.post(URL, headers=kao(ribolovac))
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Već imate zahtev na čekanju.'}
    assert broj_zahteva(ribolovac) == 1


def test_novi_zahtev_posle_odbijanja(client, ribolovac, admin, kao):
    napravi_zahtev(ribolovac, ZahtevStatus.ODBIJEN, admin=admin, razlog='Nepotpun profil.')
    assert client.post(URL, headers=kao(ribolovac)).status_code == 201
    assert broj_zahteva(ribolovac) == 2


def test_autor_ne_moze(client, napravi_korisnika, kao):
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    odg = client.post(URL, headers=kao(autor))
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Već imate ulogu autora.'}
    assert broj_zahteva(autor) == 0


def test_admin_ne_moze(client, admin, kao):
    odg = client.post(URL, headers=kao(admin))
    assert odg.status_code == 409
    assert odg.get_json() == {'error': 'Administrator ne može da traži ulogu autora.'}
    assert broj_zahteva(admin) == 0


def test_uloga_se_proverava_u_bazi_a_ne_u_tokenu(client, ribolovac, kao):
    zaglavlja = kao(ribolovac)  # token kaže: ribolovac
    ribolovac.uloga = Uloga.AUTOR
    db.session.commit()
    assert client.post(URL, headers=zaglavlja).status_code == 409


def test_podnosenje_bez_tokena_401(client):
    odg = client.post(URL)
    assert odg.status_code == 401
    assert odg.get_json() == {'error': 'Potrebna je prijava.'}


def test_podnosenje_ne_salje_mejl(client, ribolovac, kao, mejlovi):
    client.post(URL, headers=kao(ribolovac))
    assert mejlovi == []


# ---------- moji zahtevi ----------

def test_moji_zahtevi_svi_statusi(client, ribolovac, admin, kao):
    napravi_zahtev(ribolovac, ZahtevStatus.ODBIJEN, poslat=datetime(2026, 10, 1), admin=admin, razlog='Prvi razlog.')
    napravi_zahtev(ribolovac, ZahtevStatus.ODBIJEN, poslat=datetime(2026, 11, 1), admin=admin, razlog='Drugi razlog.')
    napravi_zahtev(ribolovac, ZahtevStatus.NA_CEKANJU, poslat=datetime(2026, 12, 1))

    odg = client.get(MOJI, headers=kao(ribolovac))
    assert odg.status_code == 200
    zahtevi = odg.get_json()['zahtevi']
    assert [z['status'] for z in zahtevi] == ['na_cekanju', 'odbijen', 'odbijen']  # od najnovijeg
    assert zahtevi[1]['razlog_odbijanja'] == 'Drugi razlog.'
    assert zahtevi[1]['admin'] == {'id': admin.id, 'ime': 'Pera', 'prezime': 'Perić'}  # bez emaila admina
    assert zahtevi[1]['datum_odluke']
    assert zahtevi[0]['admin'] is None


def test_moji_samo_svoji(client, ribolovac, napravi_korisnika, kao):
    drugi = napravi_korisnika(email='drugi@primer.rs')
    napravi_zahtev(drugi)
    odg = client.get(MOJI, headers=kao(ribolovac))
    assert odg.get_json() == {'zahtevi': []}


def test_moji_odobren(client, ribolovac, admin, kao):
    napravi_zahtev(ribolovac, ZahtevStatus.ODOBREN, admin=admin)
    zahtev = client.get(MOJI, headers=kao(ribolovac)).get_json()['zahtevi'][0]
    assert zahtev['status'] == 'odobren'
    assert zahtev['razlog_odbijanja'] is None


def test_moji_bez_tokena_401(client):
    assert client.get(MOJI).status_code == 401


def test_moji_posle_brisanja_admina(client, ribolovac, admin, kao):
    napravi_zahtev(ribolovac, ZahtevStatus.ODOBREN, admin=admin)
    db.session.delete(admin)
    db.session.commit()  # id_admina: ON DELETE SET NULL
    zahtev = client.get(MOJI, headers=kao(ribolovac)).get_json()['zahtevi'][0]
    assert zahtev['admin'] is None
    assert zahtev['status'] == 'odobren'


# ---------- lista za admina ----------

@pytest.fixture
def zahtevi_svih_statusa(napravi_korisnika, admin):
    k = [napravi_korisnika(email=f'k{i}@primer.rs') for i in range(4)]
    return {
        'star': napravi_zahtev(k[0], poslat=datetime(2026, 12, 1)),
        'nov': napravi_zahtev(k[1], poslat=datetime(2026, 12, 10)),
        'odobren': napravi_zahtev(k[2], ZahtevStatus.ODOBREN, poslat=datetime(2026, 11, 1), admin=admin),
        'odbijen': napravi_zahtev(k[3], ZahtevStatus.ODBIJEN, poslat=datetime(2026, 11, 5), admin=admin,
                                  razlog='Razlog.'),
    }


def test_lista_podrazumevano_na_cekanju_od_najstarijeg(client, admin, kao, zahtevi_svih_statusa):
    odg = client.get(URL, headers=kao(admin))
    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['status'] == 'na_cekanju'
    assert telo['ukupno'] == 2
    assert [z['id'] for z in telo['zahtevi']] == [zahtevi_svih_statusa['star'].id, zahtevi_svih_statusa['nov'].id]
    assert telo['zahtevi'][0]['korisnik']['email'] == 'k0@primer.rs'
    assert telo['zahtevi'][0]['korisnik']['uloga'] == 'ribolovac'


@pytest.mark.parametrize('status,kljuc', [('odobren', 'odobren'), ('odbijen', 'odbijen')])
def test_lista_po_statusu(client, admin, kao, zahtevi_svih_statusa, status, kljuc):
    telo = client.get(f'{URL}?status={status}', headers=kao(admin)).get_json()
    assert [z['id'] for z in telo['zahtevi']] == [zahtevi_svih_statusa[kljuc].id]
    assert telo['zahtevi'][0]['admin']['id'] == admin.id


def test_lista_svi(client, admin, kao, zahtevi_svih_statusa):
    telo = client.get(f'{URL}?status=svi', headers=kao(admin)).get_json()
    assert telo['ukupno'] == 4
    datumi = [z['datum_slanja'] for z in telo['zahtevi']]
    assert datumi == sorted(datumi, reverse=True)


def test_lista_stranicenje(client, admin, kao, zahtevi_svih_statusa):
    telo = client.get(f'{URL}?status=svi&stranica=2&po_stranici=3', headers=kao(admin)).get_json()
    assert len(telo['zahtevi']) == 1
    assert (telo['stranica'], telo['po_stranici'], telo['ukupno'], telo['broj_stranica']) == (2, 3, 4, 2)


def test_lista_prazna(client, admin, kao):
    telo = client.get(URL, headers=kao(admin)).get_json()
    assert telo['zahtevi'] == [] and telo['ukupno'] == 0


@pytest.mark.parametrize('upit', ['status=nepoznat', 'status=', 'stranica=0', 'po_stranici=101', 'nesto=1'])
def test_lista_neispravni_parametri(client, admin, kao, upit):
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


# ---------- odobravanje ----------

def test_odobravanje(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    odg = client.post(odobri_url(zahtev.id), headers=kao(admin))
    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['status'] == 'odobren'
    assert telo['admin'] == {'id': admin.id, 'ime': 'Pera', 'prezime': 'Perić'}
    assert telo['datum_odluke']
    assert telo['korisnik']['uloga'] == 'autor'

    db.session.refresh(zahtev)
    db.session.refresh(ribolovac)
    assert ribolovac.uloga == Uloga.AUTOR
    assert zahtev.zahtev_status == ZahtevStatus.ODOBREN
    assert zahtev.id_admina == admin.id
    assert zahtev.datum_odluke is not None
    assert zahtev.datum_odluke >= zahtev.datum_slanja
    assert zahtev.razlog_odbijanja is None


def test_odobravanje_salje_mejl(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    client.post(odobri_url(zahtev.id), headers=kao(admin))
    assert len(mejlovi) == 1
    mejl = mejlovi[0]
    assert mejl['primalac'] == 'riba@primer.rs'
    assert mejl['naslov'] == 'Zahtev za ulogu autora je odobren'
    assert 'Zdravo Pera' in mejl['tekst']
    assert 'odobren' in mejl['tekst']
    assert 'objavljujete ribolovne lokacije' in mejl['tekst']


def test_odobreni_korisnik_odmah_moze_kao_autor(client, ribolovac, admin, kao, mejlovi):
    token_pre_odluke = kao(ribolovac)  # u claims-u je i dalje "ribolovac"
    zahtev = napravi_zahtev(ribolovac)
    client.post(odobri_url(zahtev.id), headers=kao(admin))
    # Dekorator uloga čita bazu, pa stari token već važi kao autor.
    odg = client.post(URL, headers=token_pre_odluke)
    assert odg.get_json() == {'error': 'Već imate ulogu autora.'}


def test_odobravanje_korisnika_koji_vise_nije_ribolovac(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    ribolovac.uloga = Uloga.ADMIN
    db.session.commit()
    odg = client.post(odobri_url(zahtev.id), headers=kao(admin))
    assert odg.status_code == 409
    assert 'više nije ribolovac' in odg.get_json()['error']
    db.session.refresh(ribolovac)
    db.session.refresh(zahtev)
    assert ribolovac.uloga == Uloga.ADMIN  # admin se ne spušta u autora
    assert zahtev.zahtev_status == ZahtevStatus.NA_CEKANJU
    assert mejlovi == []


# ---------- odbijanje ----------

def test_odbijanje(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    odg = client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': '  Profil nije popunjen.  '})
    assert odg.status_code == 200
    telo = odg.get_json()
    assert telo['status'] == 'odbijen'
    assert telo['razlog_odbijanja'] == 'Profil nije popunjen.'
    assert telo['admin']['id'] == admin.id
    assert telo['datum_odluke']

    db.session.refresh(zahtev)
    db.session.refresh(ribolovac)
    assert zahtev.zahtev_status == ZahtevStatus.ODBIJEN
    assert zahtev.razlog_odbijanja == 'Profil nije popunjen.'
    assert zahtev.id_admina == admin.id
    assert zahtev.datum_odluke is not None
    assert ribolovac.uloga == Uloga.RIBOLOVAC


def test_odbijanje_salje_mejl_sa_razlogom(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': 'Nedostaje slika profila.'})
    assert len(mejlovi) == 1
    mejl = mejlovi[0]
    assert mejl['primalac'] == 'riba@primer.rs'
    assert mejl['naslov'] == 'Zahtev za ulogu autora je odbijen'
    assert 'Zdravo Pera' in mejl['tekst']
    assert 'Razlog: Nedostaje slika profila.' in mejl['tekst']


@pytest.mark.parametrize('telo', [{}, {'razlog': ''}, {'razlog': '   '}, {'razlog': None}, {'razlog': 5}])
def test_odbijanje_bez_razloga_400(client, ribolovac, admin, kao, mejlovi, telo):
    zahtev = napravi_zahtev(ribolovac)
    odg = client.post(odbij_url(zahtev.id), headers=kao(admin), json=telo)
    assert odg.status_code == 400
    assert odg.get_json()['error'] == 'Neispravni podaci.'
    assert 'razlog' in odg.get_json()['fields']
    db.session.refresh(zahtev)
    assert zahtev.zahtev_status == ZahtevStatus.NA_CEKANJU
    assert mejlovi == []


def test_odbijanje_razlog_predugacak(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    assert client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': 'x' * 1001}).status_code == 400
    assert client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': 'x' * 1000}).status_code == 200


def test_odbijanje_telo_nije_json(client, ribolovac, admin, kao):
    zahtev = napravi_zahtev(ribolovac)
    odg = client.post(odbij_url(zahtev.id), headers=kao(admin), data='razlog=x',
                      content_type='application/x-www-form-urlencoded')
    assert odg.status_code == 400
    assert odg.get_json() == {'error': 'Telo zahteva mora biti JSON.'}


def test_razlog_sa_srpskim_slovima(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    razlog = 'Nedostaju podaci o ulovu šarana i štuke (čćžšđ).'
    telo = client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': razlog}).get_json()
    assert telo['razlog_odbijanja'] == razlog
    assert razlog in mejlovi[0]['tekst']


# ---------- odluka samo jednom ----------

@pytest.mark.parametrize('status', [ZahtevStatus.ODOBREN, ZahtevStatus.ODBIJEN])
@pytest.mark.parametrize('akcija', ['odobri', 'odbij'])
def test_ponovna_odluka_409(client, ribolovac, admin, kao, mejlovi, status, akcija):
    zahtev = napravi_zahtev(ribolovac, status, admin=admin,
                            razlog='Stari razlog.' if status == ZahtevStatus.ODBIJEN else None)
    url = odobri_url(zahtev.id) if akcija == 'odobri' else odbij_url(zahtev.id)
    odg = client.post(url, headers=kao(admin), json={'razlog': 'Novi razlog.'})
    assert odg.status_code == 409
    assert odg.get_json() == {'error': f'Odluka o ovom zahtevu je već doneta ({status.value}).'}

    db.session.refresh(zahtev)
    db.session.refresh(ribolovac)
    assert zahtev.zahtev_status == status
    assert ribolovac.uloga == Uloga.RIBOLOVAC
    assert mejlovi == []


def test_odobri_pa_odbij(client, ribolovac, admin, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    assert client.post(odobri_url(zahtev.id), headers=kao(admin)).status_code == 200
    assert client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': 'Ipak ne.'}).status_code == 409
    db.session.refresh(ribolovac)
    assert ribolovac.uloga == Uloga.AUTOR
    assert len(mejlovi) == 1


def test_drugi_admin_ne_menja_odluku(client, ribolovac, admin, napravi_korisnika, kao, mejlovi):
    drugi_admin = napravi_korisnika(uloga=Uloga.ADMIN, email='admin2@primer.rs')
    zahtev = napravi_zahtev(ribolovac)
    client.post(odbij_url(zahtev.id), headers=kao(admin), json={'razlog': 'Ne.'})
    assert client.post(odobri_url(zahtev.id), headers=kao(drugi_admin)).status_code == 409
    db.session.refresh(zahtev)
    assert zahtev.id_admina == admin.id


# ---------- prava i nepostojeći zahtevi ----------

@pytest.mark.parametrize('uloga', [Uloga.RIBOLOVAC, Uloga.AUTOR])
@pytest.mark.parametrize('akcija', ['odobri', 'odbij'])
def test_odluka_ne_admin_403(client, ribolovac, napravi_korisnika, kao, mejlovi, uloga, akcija):
    zahtev = napravi_zahtev(ribolovac)
    korisnik = napravi_korisnika(uloga=uloga, email='neko@primer.rs')
    url = odobri_url(zahtev.id) if akcija == 'odobri' else odbij_url(zahtev.id)
    odg = client.post(url, headers=kao(korisnik), json={'razlog': 'x'})
    assert odg.status_code == 403
    db.session.refresh(zahtev)
    assert zahtev.zahtev_status == ZahtevStatus.NA_CEKANJU
    assert mejlovi == []


def test_korisnik_ne_odobrava_sebi(client, ribolovac, kao, mejlovi):
    zahtev = napravi_zahtev(ribolovac)
    assert client.post(odobri_url(zahtev.id), headers=kao(ribolovac)).status_code == 403
    db.session.refresh(ribolovac)
    assert ribolovac.uloga == Uloga.RIBOLOVAC


@pytest.mark.parametrize('akcija', ['odobri', 'odbij'])
def test_odluka_bez_tokena_401(client, ribolovac, akcija):
    zahtev = napravi_zahtev(ribolovac)
    url = odobri_url(zahtev.id) if akcija == 'odobri' else odbij_url(zahtev.id)
    assert client.post(url, json={'razlog': 'x'}).status_code == 401


@pytest.mark.parametrize('akcija', ['odobri', 'odbij'])
def test_nepostojeci_zahtev_404(client, admin, kao, mejlovi, akcija):
    url = odobri_url(999999) if akcija == 'odobri' else odbij_url(999999)
    odg = client.post(url, headers=kao(admin), json={'razlog': 'x'})
    assert odg.status_code == 404
    assert odg.get_json() == {'error': 'Zahtev nije pronađen.'}
    assert mejlovi == []


def test_mejl_se_ne_salje_ako_upis_padne(client, ribolovac, admin, kao, mejlovi, monkeypatch):
    zahtev = napravi_zahtev(ribolovac)

    def pukni():
        raise RuntimeError('baza pala')
    monkeypatch.setattr(db.session, 'commit', pukni)
    odg = client.post(odobri_url(zahtev.id), headers=kao(admin))
    monkeypatch.undo()
    assert odg.status_code == 500
    assert mejlovi == []


def test_greska_mejla_ne_rusi_odluku(client, ribolovac, admin, kao):
    # Pravi posalji_mejl: u testovima je slanje isključeno i samo vraća False.
    zahtev = napravi_zahtev(ribolovac)
    assert client.post(odobri_url(zahtev.id), headers=kao(admin)).status_code == 200


# ---------- ceo tok ----------

def test_ceo_tok_odbijanje_pa_odobravanje(client, ribolovac, admin, kao, mejlovi):
    id1 = client.post(URL, headers=kao(ribolovac)).get_json()['id']
    lista = client.get(URL, headers=kao(admin)).get_json()['zahtevi']
    assert [z['id'] for z in lista] == [id1]

    client.post(odbij_url(id1), headers=kao(admin), json={'razlog': 'Dodaj sliku profila.'})
    assert client.get(URL, headers=kao(admin)).get_json()['zahtevi'] == []

    id2 = client.post(URL, headers=kao(ribolovac)).get_json()['id']
    client.post(odobri_url(id2), headers=kao(admin))

    moji = client.get(MOJI, headers=kao(ribolovac)).get_json()['zahtevi']
    assert [(z['id'], z['status']) for z in moji] == [(id2, 'odobren'), (id1, 'odbijen')]
    assert [m['naslov'] for m in mejlovi] == ['Zahtev za ulogu autora je odbijen',
                                             'Zahtev za ulogu autora je odobren']
    assert db.session.get(Korisnik, ribolovac.id).uloga == Uloga.AUTOR
