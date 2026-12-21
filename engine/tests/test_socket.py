from datetime import timedelta

import jwt as pyjwt
import pytest
from flask_jwt_extended import create_access_token

from app.extensions import db, socketio
from app.models import ZahtevZaUlogu
from app.models.enums import Uloga, ZahtevStatus
from app.zahtevi.services import zahtevi as servis_zahteva
from tests.conftest import zaglavlje

ZAHTEVI = '/api/zahtevi-za-ulogu'


@pytest.fixture(autouse=True)
def bez_mejla(monkeypatch):
    monkeypatch.setattr(servis_zahteva, 'posalji_mejl', lambda *a: True)


@pytest.fixture
def soket(app, client):
    """Pravi socketio test klijente; na kraju testa zatvara one koji su još povezani."""
    klijenti = []

    def _povezi(token=None, auth='podrazumevano'):
        if auth == 'podrazumevano':
            auth = {'token': token} if token is not None else None
        klijent = socketio.test_client(app, flask_test_client=client, auth=auth)
        klijenti.append(klijent)
        return klijent

    yield _povezi
    for klijent in klijenti:
        if klijent.is_connected():
            klijent.disconnect()


def dogadjaji(klijent, ime=None):
    primljeni = klijent.get_received()
    return [(d['name'], d['args'][0]) for d in primljeni if ime is None or d['name'] == ime]


def samo(klijent, ime):
    return [podaci for _, podaci in dogadjaji(klijent, ime)]


@pytest.fixture
def korisnici(napravi_korisnika, token_za):
    def napravi(uloga, email):
        k = napravi_korisnika(uloga=uloga, email=email)
        return k, token_za(k)
    return {
        'admin': napravi(Uloga.ADMIN, 'admin@primer.rs'),
        'admin2': napravi(Uloga.ADMIN, 'admin2@primer.rs'),
        'ribolovac': napravi(Uloga.RIBOLOVAC, 'riba@primer.rs'),
        'drugi': napravi(Uloga.RIBOLOVAC, 'drugi@primer.rs'),
        'autor': napravi(Uloga.AUTOR, 'autor@primer.rs'),
    }


# ---------- uspostavljanje veze ----------

@pytest.mark.parametrize('auth', [None, {}, {'token': ''}, {'token': '   '}, {'token': None}, {'token': 5},
                                  {'drugo': 'x'}, 'samo-tekst'])
def test_bez_tokena_odbijeno(soket, auth):
    assert not soket(auth=auth).is_connected()


@pytest.mark.parametrize('token', ['nije-token', 'a.b.c', 'Bearer nije-token'])
def test_los_token_odbijen(soket, token):
    assert not soket(token).is_connected()


def test_istekao_token_odbijen(soket, korisnici):
    korisnik, _ = korisnici['ribolovac']
    token = create_access_token(identity=str(korisnik.id), expires_delta=timedelta(seconds=-10))
    assert not soket(token).is_connected()


def test_token_drugog_kljuca_odbijen(soket, korisnici):
    korisnik, _ = korisnici['admin']
    lazni = pyjwt.encode({'sub': str(korisnik.id), 'uloga': 'admin', 'type': 'access', 'jti': 'x'},
                         'neki-drugi-kljuc-koji-ima-bar-32-znaka', algorithm='HS256')
    assert not soket(lazni).is_connected()


def test_opozvan_token_odbijen(soket, client, korisnici):
    _, token = korisnici['ribolovac']
    assert client.post('/api/auth/odjava', headers=zaglavlje(token)).status_code == 200
    assert not soket(token).is_connected()


def test_obrisan_korisnik_odbijen(soket, korisnici):
    korisnik, token = korisnici['ribolovac']
    db.session.delete(korisnik)
    db.session.commit()
    assert not soket(token).is_connected()


def test_ispravan_token_povezan(soket, korisnici):
    korisnik, token = korisnici['ribolovac']
    klijent = soket(token)
    assert klijent.is_connected()
    assert samo(klijent, 'veza:ok') == [{'id': korisnik.id, 'uloga': 'ribolovac', 'admin': False}]


def test_bearer_prefiks_prihvacen(soket, korisnici):
    _, token = korisnici['ribolovac']
    assert soket(f'Bearer {token}').is_connected()


def test_admin_povezan_kao_admin(soket, korisnici):
    korisnik, token = korisnici['admin']
    assert samo(soket(token), 'veza:ok') == [{'id': korisnik.id, 'uloga': 'admin', 'admin': True}]


def test_uloga_iz_baze_a_ne_iz_tokena(soket, korisnici, client):
    korisnik, token = korisnici['ribolovac']  # token kaže: ribolovac
    korisnik.uloga = Uloga.ADMIN
    db.session.commit()
    admin = soket(token)
    assert samo(admin, 'veza:ok')[0]['admin'] is True

    _, token_drugog = korisnici['drugi']
    client.post(ZAHTEVI, headers=zaglavlje(token_drugog))
    assert len(samo(admin, 'zahtev:novi')) == 1


# ---------- zahtev:novi ----------

def test_admin_dobija_novi_zahtev_kao_u_listi(soket, client, korisnici):
    _, token_admina = korisnici['admin']
    _, token_ribolovca = korisnici['ribolovac']
    admin = soket(token_admina)
    admin.get_received()

    odg = client.post(ZAHTEVI, headers=zaglavlje(token_ribolovca))
    assert odg.status_code == 201

    primljeni = samo(admin, 'zahtev:novi')
    lista = client.get(ZAHTEVI, headers=zaglavlje(token_admina)).get_json()['zahtevi']
    assert primljeni == [lista[0]]
    assert primljeni[0]['id'] == odg.get_json()['id']
    assert primljeni[0]['status'] == 'na_cekanju'
    assert primljeni[0]['korisnik']['email'] == 'riba@primer.rs'


def test_svi_admini_dobijaju(soket, client, korisnici):
    prvi = soket(korisnici['admin'][1])
    drugi = soket(korisnici['admin2'][1])
    client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    assert len(samo(prvi, 'zahtev:novi')) == 1
    assert len(samo(drugi, 'zahtev:novi')) == 1


def test_vise_veza_istog_admina(soket, client, korisnici):
    tab1 = soket(korisnici['admin'][1])
    tab2 = soket(korisnici['admin'][1])
    client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    assert len(samo(tab1, 'zahtev:novi')) == 1
    assert len(samo(tab2, 'zahtev:novi')) == 1


@pytest.mark.parametrize('ko', ['ribolovac', 'autor', 'drugi'])
def test_ne_admini_ne_dobijaju_novi_zahtev(soket, client, korisnici, ko):
    slusalac = soket(korisnici[ko][1])
    client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    assert samo(slusalac, 'zahtev:novi') == []


def test_odbijen_zahtev_ne_salje_dogadjaj(soket, client, korisnici):
    admin = soket(korisnici['admin'][1])
    client.post(ZAHTEVI, headers=zaglavlje(korisnici['autor'][1]))  # 409: autor ne može
    assert samo(admin, 'zahtev:novi') == []


def test_bez_istorije(soket, client, korisnici):
    client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    kasni_admin = soket(korisnici['admin'][1])
    assert [ime for ime, _ in dogadjaji(kasni_admin)] == ['veza:ok']


# ---------- zahtev:resen i zahtev:moj_resen ----------

@pytest.fixture
def zahtev(client, korisnici):
    odg = client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    return odg.get_json()['id']


def test_odobravanje_obavestava_admine_i_korisnika(soket, client, korisnici, zahtev):
    admin = soket(korisnici['admin'][1])
    admin2 = soket(korisnici['admin2'][1])
    vlasnik = soket(korisnici['ribolovac'][1])
    drugi = soket(korisnici['drugi'][1])
    for k in (admin, admin2, vlasnik, drugi):
        k.get_received()

    assert client.post(f'{ZAHTEVI}/{zahtev}/odobri', headers=zaglavlje(korisnici['admin'][1])).status_code == 200

    assert samo(admin, 'zahtev:resen') == [{'id': zahtev, 'status': 'odobren'}]
    assert samo(admin2, 'zahtev:resen') == [{'id': zahtev, 'status': 'odobren'}]
    assert dogadjaji(vlasnik) == [('zahtev:moj_resen', {'id': zahtev, 'status': 'odobren', 'razlog_odbijanja': None})]
    assert dogadjaji(drugi) == []


def test_odbijanje_salje_razlog_korisniku(soket, client, korisnici, zahtev):
    admin = soket(korisnici['admin'][1])
    vlasnik = soket(korisnici['ribolovac'][1])
    client.post(f'{ZAHTEVI}/{zahtev}/odbij', headers=zaglavlje(korisnici['admin'][1]),
                json={'razlog': 'Dodaj sliku profila.'})

    assert samo(admin, 'zahtev:resen') == [{'id': zahtev, 'status': 'odbijen'}]
    assert samo(vlasnik, 'zahtev:moj_resen') == [
        {'id': zahtev, 'status': 'odbijen', 'razlog_odbijanja': 'Dodaj sliku profila.'}]


def test_korisnik_ne_dobija_admin_resen(soket, client, korisnici, zahtev):
    vlasnik = soket(korisnici['ribolovac'][1])
    autor = soket(korisnici['autor'][1])
    client.post(f'{ZAHTEVI}/{zahtev}/odobri', headers=zaglavlje(korisnici['admin'][1]))
    assert samo(vlasnik, 'zahtev:resen') == []
    assert samo(autor, 'zahtev:resen') == []


def test_neuspela_odluka_ne_salje_dogadjaj(soket, client, korisnici, zahtev):
    client.post(f'{ZAHTEVI}/{zahtev}/odobri', headers=zaglavlje(korisnici['admin'][1]))
    admin = soket(korisnici['admin'][1])
    admin.get_received()
    odg = client.post(f'{ZAHTEVI}/{zahtev}/odbij', headers=zaglavlje(korisnici['admin'][1]),
                      json={'razlog': 'x'})
    assert odg.status_code == 409
    assert dogadjaji(admin) == []


def test_nepovezan_korisnik_ne_smeta(client, korisnici, zahtev):
    # Niko nije povezan: odluka prolazi normalno.
    assert client.post(f'{ZAHTEVI}/{zahtev}/odobri', headers=zaglavlje(korisnici['admin'][1])).status_code == 200


# ---------- greška pri slanju ne kvari HTTP ----------

def test_greska_socketa_ne_kvari_http(client, korisnici, monkeypatch):
    def pukni(*args, **kwargs):
        raise RuntimeError('socket pao')
    monkeypatch.setattr(socketio, 'emit', pukni)

    odg = client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    assert odg.status_code == 201
    id_zahteva = odg.get_json()['id']
    assert client.post(f'{ZAHTEVI}/{id_zahteva}/odobri', headers=zaglavlje(korisnici['admin'][1])).status_code == 200
    assert db.session.get(ZahtevZaUlogu, id_zahteva).zahtev_status == ZahtevStatus.ODOBREN


def test_greska_pripreme_podataka_ne_kvari_http(client, korisnici, monkeypatch):
    # u_izlaz u servisu poziva samo obaveštenje (posle commita) i on pada;
    # ruta ima svoju referencu na u_izlaz, pa odgovor radi normalno.
    pozivi = []

    def prvi_pada(zahtevi):
        pozivi.append(1)
        raise RuntimeError('serijalizacija pala')
    monkeypatch.setattr(servis_zahteva, 'u_izlaz', prvi_pada)

    odg = client.post(ZAHTEVI, headers=zaglavlje(korisnici['ribolovac'][1]))
    assert odg.status_code == 201
    assert odg.get_json()['status'] == 'na_cekanju'
    assert len(pozivi) == 1  # obaveštenje je pokušano i palo


# ---------- odjava i brisanje zatvaraju vezu ----------

def test_odjava_zatvara_vezu(soket, client, korisnici):
    _, token = korisnici['ribolovac']
    klijent = soket(token)
    drugi_token_istog = soket(korisnici['ribolovac'][1])  # isti token, druga veza
    ostali = soket(korisnici['drugi'][1])
    assert klijent.is_connected()

    client.post('/api/auth/odjava', headers=zaglavlje(token))
    assert not klijent.is_connected()
    assert not drugi_token_istog.is_connected()
    assert ostali.is_connected()
    assert not soket(token).is_connected()  # ponovno povezivanje istim tokenom


def test_odjava_drugog_tokena_ne_zatvara_vezu(soket, client, korisnici, token_za):
    korisnik, token = korisnici['ribolovac']
    drugi_token = token_za(korisnik)
    klijent = soket(token)
    client.post('/api/auth/odjava', headers=zaglavlje(drugi_token))
    assert klijent.is_connected()


def test_brisanje_korisnika_zatvara_vezu(soket, client, korisnici):
    korisnik, token = korisnici['autor']
    klijent = soket(token)
    admin = soket(korisnici['admin'][1])
    assert client.delete(f'/api/korisnici/{korisnik.id}', headers=zaglavlje(korisnici['admin'][1])).status_code == 204
    assert not klijent.is_connected()
    assert admin.is_connected()


# ---------- CORS za socket ----------

def _rukovanje(client, origin):
    return client.get('/socket.io/?EIO=4&transport=polling', headers={'Origin': origin})


def test_cors_dozvoljen_klijent(app, client):
    odg = _rukovanje(client, app.config['CLIENT_URL'])
    assert odg.status_code == 200
    assert odg.headers.get('Access-Control-Allow-Origin') == app.config['CLIENT_URL']


def test_cors_tudji_origin_odbijen(client):
    odg = _rukovanje(client, 'http://zli-sajt.com')
    assert odg.status_code == 400
    assert 'Access-Control-Allow-Origin' not in odg.headers
