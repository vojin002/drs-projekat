"""Poslovna logika za ocene lokacija."""
from sqlalchemy.dialects.mysql import insert

from app.extensions import db
from app.greske import ApiGreska
from app.models import Ocena
from .popularne import obrisi_kes_popularnih


def proveri_da_nije_autor(lokacija, korisnik):
    """Autor ne sme da ocenjuje svoju lokaciju."""
    if lokacija.id_korisnika_objave == korisnik.id:
        raise ApiGreska('Ne možete da ocenite svoju lokaciju.', 403)


def oceni_lokaciju(lokacija, korisnik, vrednost):
    """Upisuje ocenu ili menja postojeću.

    Jedna naredba (INSERT ... ON DUPLICATE KEY UPDATE), pa ni dva istovremena
    zahteva istog korisnika ne mogu da naprave dve ocene ili grešku.
    """
    db.session.execute(
        insert(Ocena)
        .values(id_korisnika=korisnik.id, id_lokacije=lokacija.id, vrednost=vrednost)
        .on_duplicate_key_update(vrednost=vrednost)
    )
    db.session.commit()
    obrisi_kes_popularnih()


def prosek_ocena(id_lokacije):
    """Prosečna ocena (None ako nema ocena) i broj ocena jedne lokacije."""
    upit = db.select(db.func.avg(Ocena.vrednost), db.func.count()).where(Ocena.id_lokacije == id_lokacije)
    prosek, broj = db.session.execute(upit).one()
    return {
        'prosecna_ocena': None if prosek is None else round(float(prosek), 2),
        'broj_ocena': broj,
    }


def moja_ocena(lokacija, korisnik):
    """Ocena koju je korisnik dao lokaciji, ili None."""
    upit = db.select(Ocena.vrednost).where(Ocena.id_lokacije == lokacija.id, Ocena.id_korisnika == korisnik.id)
    return db.session.scalar(upit)
