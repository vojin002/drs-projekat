"""Poslovna logika za dnevnik ulova."""
from marshmallow import ValidationError

from app.extensions import db
from app.models import DnevnikUlova, Korisnik, Riba
from app.sifarnici.sema import StavkaSifarnikaSema
from ..sema import JavniKorisnikSema, UlovIzlazSema


def napravi_ulov(podaci, lokacija, korisnik):
    """Snima ulov. Riba može biti bilo koja iz šifarnika, ne samo ciljna riba lokacije."""
    if db.session.get(Riba, podaci['id_ribe']) is None:
        raise ValidationError({'id_ribe': 'Ne postoji.'})

    ulov = DnevnikUlova(**podaci, id_korisnika=korisnik.id, id_lokacije=lokacija.id)
    db.session.add(ulov)
    db.session.commit()
    return ulov


def prikaz_ulova(ulov):
    """Ulov sa ribom i korisnikom koji ga je zabeležio, spreman za slanje klijentu."""
    izlaz = UlovIzlazSema().dump(ulov)
    izlaz['riba'] = StavkaSifarnikaSema().dump(db.session.get(Riba, ulov.id_ribe))
    izlaz['korisnik'] = JavniKorisnikSema().dump(db.session.get(Korisnik, ulov.id_korisnika))
    return izlaz
