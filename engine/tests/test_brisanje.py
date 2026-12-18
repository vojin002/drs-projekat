"""Pravila brisanja u bazi: CASCADE, RESTRICT i SET NULL."""
from datetime import datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import (
    DnevnikUlova, DodatnoOznacava, Komentar, Korisnik, Lokacija, Ocena,
    Omiljena, Oznaka, Pracenje, PripadaLokaciji, Riba, ZahtevZaUlogu,
)
from app.models.enums import (
    DobaDana, PreporucenaSezona, TezinaRibolova, TipVode, Uloga, ZahtevStatus,
)


def broj_redova(Model):
    return db.session.scalar(db.select(db.func.count()).select_from(Model))


def obrisi(Model, id_reda):
    """Salje DELETE bazi, pa ona sama primenjuje ondelete pravila."""
    db.session.execute(db.delete(Model).where(Model.id == id_reda))
    db.session.commit()


@pytest.fixture
def podaci(napravi_korisnika):
    """Autor ima lokaciju, a ribolovac na njoj ima po jedan red svake vrste."""
    autor = napravi_korisnika(uloga=Uloga.AUTOR)
    ribolovac = napravi_korisnika()
    riba = Riba(vrsta='Šaran')
    oznaka = Oznaka(vrsta='besplatno')
    db.session.add_all([riba, oznaka])
    db.session.flush()

    lokacija = Lokacija(
        naziv='Test lokacija',
        geo_sirina=Decimal('45.000000'),
        geo_duzina=Decimal('20.000000'),
        tip_vode=TipVode.REKA,
        preporucena_sezona=PreporucenaSezona.LETO,
        doba_dana=DobaDana.JUTRO,
        tezina_ribolova=TezinaRibolova.SREDNJI,
        broj_ribolovaca=2,
        preporuceno_trajanje_izleta_u_satima=5,
        oprema_i_mamci='Štap',
        id_korisnika_objave=autor.id,
    )
    db.session.add(lokacija)
    db.session.flush()

    veza = {'id_korisnika': ribolovac.id, 'id_lokacije': lokacija.id}
    db.session.add_all([
        PripadaLokaciji(id_ribe=riba.id, id_lokacije=lokacija.id),
        DodatnoOznacava(id_oznake=oznaka.id, id_lokacije=lokacija.id),
        Ocena(vrednost=5, **veza),
        Omiljena(**veza),
        Pracenje(**veza),
        Komentar(naslov='Naslov', tekst='Tekst', **veza),
        DnevnikUlova(
            tezina=Decimal('2.50'), duzina=Decimal('40.00'),
            datum_ulova=datetime(2026, 6, 1, 8, 0), id_ribe=riba.id, **veza,
        ),
    ])
    db.session.commit()

    return {
        'autor': autor.id, 'ribolovac': ribolovac.id, 'lokacija': lokacija.id,
        'riba': riba.id, 'oznaka': oznaka.id,
    }


AKTIVNOSTI = (Ocena, Omiljena, Pracenje, Komentar, DnevnikUlova)


def test_brisanje_autora_brise_lokaciju_i_sve_na_njoj(podaci):
    obrisi(Korisnik, podaci['autor'])

    for Model in (Lokacija, PripadaLokaciji, DodatnoOznacava, *AKTIVNOSTI):
        assert broj_redova(Model) == 0, Model.__name__
    # sifarnici i drugi korisnik ostaju
    assert broj_redova(Riba) == 1
    assert broj_redova(Oznaka) == 1
    assert broj_redova(Korisnik) == 1


def test_brisanje_ribolovca_ne_dira_tudju_lokaciju(podaci):
    obrisi(Korisnik, podaci['ribolovac'])

    for Model in AKTIVNOSTI:
        assert broj_redova(Model) == 0, Model.__name__
    assert broj_redova(Lokacija) == 1


@pytest.mark.parametrize('Model, kljuc', [(Riba, 'riba'), (Oznaka, 'oznaka')])
def test_stavka_u_upotrebi_ne_moze_da_se_obrise(podaci, Model, kljuc):
    with pytest.raises(IntegrityError):
        obrisi(Model, podaci[kljuc])

    db.session.rollback()
    assert broj_redova(Model) == 1


def test_brisanje_admina_ostavlja_zahtev_bez_admina(napravi_korisnika):
    admin = napravi_korisnika(uloga=Uloga.ADMIN)
    podnosilac = napravi_korisnika()
    zahtev = ZahtevZaUlogu(
        id_korisnika=podnosilac.id,
        id_admina=admin.id,
        zahtev_status=ZahtevStatus.ODOBREN,
    )
    db.session.add(zahtev)
    db.session.commit()

    obrisi(Korisnik, admin.id)

    assert broj_redova(ZahtevZaUlogu) == 1
    assert zahtev.id_admina is None
