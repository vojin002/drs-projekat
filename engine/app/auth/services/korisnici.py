from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.greske import ApiGreska
from app.models import Korisnik
from app.models.enums import Uloga
from .lozinka import hesiraj_lozinku

PORUKA_EMAIL_POSTOJI = 'Korisnik sa ovim emailom već postoji.'


def nadji_po_emailu(email: str):
    return db.session.scalar(select(Korisnik).where(Korisnik.email == email))


def registruj_korisnika(podaci: dict) -> Korisnik:
    """podaci su već validirani (RegistracijaSchema)."""
    if nadji_po_emailu(podaci['email']) is not None:
        raise ApiGreska(PORUKA_EMAIL_POSTOJI, 409)

    korisnik = Korisnik(
        ime=podaci['ime'],
        prezime=podaci['prezime'],
        email=podaci['email'],
        lozinka=hesiraj_lozinku(podaci['lozinka']),
        datum_rodjenja=podaci['datum_rodjenja'],
        pol=podaci['pol'],
        drzava=podaci['drzava'],
        ulica=podaci['ulica'],
        broj=podaci['broj'],
        uloga=Uloga.RIBOLOVAC,  # uvek, bez obzira šta klijent pošalje
    )
    db.session.add(korisnik)
    try:
        db.session.commit()
    except IntegrityError:
        # Dva istovremena zahteva sa istim emailom: drugi pada na UNIQUE.
        db.session.rollback()
        raise ApiGreska(PORUKA_EMAIL_POSTOJI, 409)
    return korisnik
