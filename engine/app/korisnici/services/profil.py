import logging

from app.extensions import db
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
