import logging

from sqlalchemy.exc import IntegrityError

from app.auth.services.korisnici import PORUKA_EMAIL_POSTOJI, nadji_po_emailu
from app.auth.services.lozinka import hesiraj_lozinku, proveri_lozinku
from app.extensions import db
from app.greske import ApiGreska
from app.models import Korisnik
from app.slike.servis import obrisi_sliku, sacuvaj_sliku

log = logging.getLogger(__name__)

POLJA_PROFILA = ('ime', 'prezime', 'datum_rodjenja', 'pol', 'drzava', 'ulica', 'broj')


def izmeni_profil(korisnik: Korisnik, podaci: dict) -> Korisnik:
    """podaci su validirani (ProfilSchema). Email, lozinka i uloga se ovde ne menjaju."""
    for polje in POLJA_PROFILA:
        setattr(korisnik, polje, podaci[polje])
    db.session.commit()
    return korisnik


def _potvrdi_lozinku(korisnik: Korisnik, lozinka: str, polje: str):
    """Pogrešna lozinka je greška u podacima (400 sa fields), ne prijava: token ostaje važeći."""
    if not proveri_lozinku(lozinka, korisnik.lozinka):
        raise ApiGreska('Neispravni podaci.', 400, {polje: 'Pogrešna lozinka.'})


def promeni_lozinku(korisnik: Korisnik, stara: str, nova: str) -> None:
    """Trenutni token ostaje važeći; ostali tokeni se ne opozivaju."""
    _potvrdi_lozinku(korisnik, stara, 'stara_lozinka')
    korisnik.lozinka = hesiraj_lozinku(nova)
    db.session.commit()


def promeni_email(korisnik: Korisnik, email: str, lozinka: str) -> Korisnik:
    """email je već normalizovan (PromenaEmailaSchema). Token ostaje važeći jer nosi id, ne email."""
    _potvrdi_lozinku(korisnik, lozinka, 'lozinka')
    if email == korisnik.email:
        raise ApiGreska('Neispravni podaci.', 400, {'email': 'Novi email je isti kao trenutni.'})
    if nadji_po_emailu(email) is not None:
        raise ApiGreska(PORUKA_EMAIL_POSTOJI, 409)

    korisnik.email = email
    try:
        db.session.commit()
    except IntegrityError:
        # Isti email zauzet u međuvremenu (UNIQUE u bazi).
        db.session.rollback()
        raise ApiGreska(PORUKA_EMAIL_POSTOJI, 409)
    return korisnik


def postavi_sliku(korisnik: Korisnik, fajl) -> Korisnik:
    """Čuva novu sliku, pa tek posle uspešnog commita briše staru sa diska."""
    nova = sacuvaj_sliku(fajl)
    stara = korisnik.profilna_slika_url
    korisnik.profilna_slika_url = nova
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        obrisi_sliku(nova)  # da ne ostane fajl bez zapisa u bazi
        raise
    obrisi_sliku(stara)
    return korisnik


def ukloni_sliku(korisnik: Korisnik) -> Korisnik:
    """Idempotentno: bez greške i kad korisnik nema sliku."""
    stara = korisnik.profilna_slika_url
    if stara is None:
        return korisnik
    korisnik.profilna_slika_url = None
    db.session.commit()
    obrisi_sliku(stara)
    return korisnik
