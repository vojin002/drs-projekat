"""Poslovna logika za omiljene lokacije."""
from sqlalchemy.dialects.mysql import insert

from app.extensions import db
from app.models import Omiljena
from .popularne import obrisi_kes_popularnih


def dodaj_u_omiljene(lokacija, korisnik):
    """Bez greške i kad je lokacija već u omiljenim, čak i za dva istovremena zahteva."""
    db.session.execute(
        insert(Omiljena)
        .values(id_korisnika=korisnik.id, id_lokacije=lokacija.id)
        .on_duplicate_key_update(id_lokacije=lokacija.id)  # već postoji: red ostaje isti
    )
    db.session.commit()
    obrisi_kes_popularnih()


def ukloni_iz_omiljenih(lokacija, korisnik):
    """Bez greške i kad lokacija nije u omiljenim."""
    db.session.execute(
        db.delete(Omiljena).where(Omiljena.id_korisnika == korisnik.id, Omiljena.id_lokacije == lokacija.id)
    )
    db.session.commit()
    obrisi_kes_popularnih()


def broj_omiljenih(id_lokacije):
    """Koliko korisnika ima ovu lokaciju u omiljenim."""
    return db.session.scalar(db.select(db.func.count()).where(Omiljena.id_lokacije == id_lokacije))


def je_omiljena(lokacija, korisnik):
    """Da li je lokacija u omiljenim ovog korisnika."""
    upit = db.select(Omiljena.id).where(Omiljena.id_lokacije == lokacija.id, Omiljena.id_korisnika == korisnik.id)
    return db.session.scalar(upit) is not None
