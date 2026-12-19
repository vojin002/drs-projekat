"""Poslovna logika za komentare na lokaciju."""
from app.extensions import db
from app.models import Komentar
from ..sema import AutorKomentaraSema, KomentarIzlazSema


def napravi_komentar(podaci, lokacija, korisnik):
    """Snima komentar. Datum upisuje baza."""
    komentar = Komentar(**podaci, id_korisnika=korisnik.id, id_lokacije=lokacija.id)
    db.session.add(komentar)
    db.session.commit()
    return komentar


def prikaz_komentara(komentar, korisnik):
    """Komentar zajedno sa onim ko ga je napisao, spreman za slanje klijentu."""
    izlaz = KomentarIzlazSema().dump(komentar)
    izlaz['korisnik'] = AutorKomentaraSema().dump(korisnik)
    return izlaz
