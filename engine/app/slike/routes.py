from flask import send_from_directory

from app.greske import ApiGreska
from . import slike_bp
from .servis import folder, ispravno_ime

GODINA_SEKUNDI = 365 * 24 * 60 * 60


@slike_bp.get('/<ime>')
def prikazi_sliku(ime):
    """Javno: ime je nasumičan uuid, a <img src> ne može da pošalje token."""
    # Samo imena koja modul pravi; ovo odbija i ../, \ i apsolutne putanje.
    if not ispravno_ime(ime):
        raise ApiGreska('Slika nije pronađena.', 404)
    # send_from_directory (safe_join) je druga linija odbrane i daje 404 za nepostojeći fajl.
    odgovor = send_from_directory(folder(), ime, max_age=GODINA_SEKUNDI)
    odgovor.headers['X-Content-Type-Options'] = 'nosniff'
    return odgovor
