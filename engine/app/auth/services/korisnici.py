from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.greske import ApiGreska
from app.models import Korisnik
from app.models.enums import Uloga
from . import neuspesne_prijave
from .lozinka import hesiraj_lozinku, proveri_lozinku

PORUKA_EMAIL_POSTOJI = 'Korisnik sa ovim emailom već postoji.'
PORUKA_POGRESNI_PODACI = 'Pogrešan email ili lozinka.'

# Za nepostojeći email ipak se radi bcrypt provera, da se po vremenu odgovora
# ne bi moglo zaključiti da li nalog postoji.
_LAZNI_HES = None


def _lazni_hes():
    global _LAZNI_HES
    if _LAZNI_HES is None:
        _LAZNI_HES = hesiraj_lozinku('lozinka-koja-ne-pripada-nikome')
    return _LAZNI_HES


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


def autentifikuj(email: str, lozinka: str) -> Korisnik:
    """Proverava kredencijale uz blokadu posle 3 promašaja.

    429 dok traje blokada (lozinka se tada ne proverava), 401 za pogrešan email
    ili lozinku (ista poruka u oba slučaja, broji se kao promašaj).
    """
    blokiran, minuti = neuspesne_prijave.je_blokiran(email)
    if blokiran:
        raise ApiGreska(f'Previše neuspešnih pokušaja. Pokušajte ponovo za {minuti} min.', 429)

    korisnik = nadji_po_emailu(email)
    if korisnik is None:
        proveri_lozinku(lozinka, _lazni_hes())
        ispravno = False
    else:
        ispravno = proveri_lozinku(lozinka, korisnik.lozinka)

    if not ispravno:
        neuspesne_prijave.zabelezi_promasaj(email)
        raise ApiGreska(PORUKA_POGRESNI_PODACI, 401)

    neuspesne_prijave.resetuj(email)
    return korisnik
