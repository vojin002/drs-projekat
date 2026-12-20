"""Mejl autoru lokacije o novom komentaru. Slanje je zamenjeno lažnom funkcijom."""
import pytest

from app.extensions import db
from app.lokacije.services import komentar as servis
from app.models import Komentar, Lokacija
from app.models.enums import Uloga
from tests.conftest import zaglavlje
from tests.podaci import ispravni_podaci

KOMENTAR = {'naslov': 'Odlično mesto', 'tekst': 'Som je radio celo veče.'}


@pytest.fixture
def mejlovi(monkeypatch):
    """Pamti mejlove umesto da ih šalje."""
    poslati = []

    def lazno_slanje(primalac, naslov, tekst):
        # Nova konekcija vidi samo ono što je već commit-ovano.
        with db.engine.connect() as veza:
            snimljeno = veza.scalar(db.select(db.func.count()).select_from(Komentar))
        poslati.append({'primalac': primalac, 'naslov': naslov, 'tekst': tekst, 'snimljeno': snimljeno})
        return True

    monkeypatch.setattr(servis, 'posalji_mejl', lazno_slanje)
    return poslati


@pytest.fixture
def autor(napravi_korisnika):
    return napravi_korisnika(uloga=Uloga.AUTOR, email='autor@primer.rs')


@pytest.fixture
def url(autor):
    podaci = ispravni_podaci(naziv='Dunav kod Banatske Palanke')
    del podaci['ribe']  # ribe su u veznoj tabeli, ovde nisu bitne
    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.commit()
    return f'/api/lokacije/{lokacija.id}/komentari'


@pytest.fixture
def zaglavlja(napravi_korisnika, token_za):
    """Zaglavlje prijavljenog ribolovca."""
    return zaglavlje(token_za(napravi_korisnika()))


def test_autor_lokacije_dobija_mejl(client, url, zaglavlja, mejlovi):
    assert client.post(url, json=KOMENTAR, headers=zaglavlja).status_code == 201

    assert len(mejlovi) == 1
    mejl = mejlovi[0]
    assert mejl['primalac'] == 'autor@primer.rs'
    assert 'Dunav kod Banatske Palanke' in mejl['naslov']
    # Specifikacija: ko je komentarisao, na kojoj lokaciji i tekst komentara.
    for deo in ('Pera Perić', 'Dunav kod Banatske Palanke', KOMENTAR['naslov'], KOMENTAR['tekst']):
        assert deo in mejl['tekst']


def test_mejl_se_salje_posle_snimanja(client, url, zaglavlja, mejlovi):
    client.post(url, json=KOMENTAR, headers=zaglavlja)

    assert mejlovi[0]['snimljeno'] == 1


def test_bez_mejla_za_komentar_na_svoju_lokaciju(client, url, autor, token_za, mejlovi):
    odg = client.post(url, json=KOMENTAR, headers=zaglavlje(token_za(autor)))

    assert odg.status_code == 201
    assert mejlovi == []


def test_bez_mejla_za_neispravan_komentar(client, url, zaglavlja, mejlovi):
    odg = client.post(url, json={**KOMENTAR, 'tekst': ''}, headers=zaglavlja)

    assert odg.status_code == 400
    assert mejlovi == []


def test_komentar_ostaje_kad_mejl_nije_poslat(client, url, zaglavlja, monkeypatch):
    monkeypatch.setattr(servis, 'posalji_mejl', lambda *args: False)

    assert client.post(url, json=KOMENTAR, headers=zaglavlja).status_code == 201
    assert db.session.scalar(db.select(db.func.count()).select_from(Komentar)) == 1
