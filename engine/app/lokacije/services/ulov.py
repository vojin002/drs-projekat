"""Poslovna logika za dnevnik ulova."""
from marshmallow import ValidationError

from app.extensions import db
from app.models import DnevnikUlova, Korisnik, Riba
from app.sifarnici.sema import StavkaSifarnikaSema
from ..sema import JavniKorisnikSema, UlovIzlazSema
from .pomocno import redovi_po_id


def napravi_ulov(podaci, lokacija, korisnik):
    """Snima ulov. Riba može biti bilo koja iz šifarnika, ne samo ciljna riba lokacije."""
    if db.session.get(Riba, podaci['id_ribe']) is None:
        raise ValidationError({'id_ribe': 'Ne postoji.'})

    ulov = DnevnikUlova(**podaci, id_korisnika=korisnik.id, id_lokacije=lokacija.id)
    db.session.add(ulov)
    db.session.commit()
    return ulov


def lista_ulova(lokacija, stranica, po_stranici):
    """Jedna stranica ulova na lokaciji, od najskorije ulovljene ribe."""
    upit = (
        db.select(DnevnikUlova)
        .where(DnevnikUlova.id_lokacije == lokacija.id)
        .order_by(DnevnikUlova.datum_ulova.desc(), DnevnikUlova.id.desc())
    )
    # error_out=False: stranica posle poslednje je prazna lista, a ne greška
    rezultat = db.paginate(upit, page=stranica, per_page=po_stranici, error_out=False)
    ribe = redovi_po_id(Riba, {u.id_ribe for u in rezultat.items})
    korisnici = redovi_po_id(Korisnik, {u.id_korisnika for u in rezultat.items})
    return {
        'ulovi': [_prikaz(u, ribe[u.id_ribe], korisnici[u.id_korisnika]) for u in rezultat.items],
        'stranica': stranica,
        'po_stranici': po_stranici,
        'ukupno': rezultat.total,
        'broj_stranica': rezultat.pages,
    }


def rekordni_ulov(id_lokacije):
    """Najteža riba uhvaćena na lokaciji, ili None ako nema ulova.
    Kod iste težine rekord je onaj koji je ranije ulovljen (prvi je postigao tu težinu)."""
    upit = (
        db.select(DnevnikUlova)
        .where(DnevnikUlova.id_lokacije == id_lokacije)
        .order_by(DnevnikUlova.tezina.desc(), DnevnikUlova.datum_ulova.asc(), DnevnikUlova.id.asc())
        .limit(1)
    )
    ulov = db.session.scalar(upit)
    return None if ulov is None else prikaz_ulova(ulov)


def prikaz_ulova(ulov):
    """Jedan ulov sa ribom i korisnikom koji ga je zabeležio, spreman za slanje klijentu."""
    return _prikaz(ulov, db.session.get(Riba, ulov.id_ribe), db.session.get(Korisnik, ulov.id_korisnika))


def _prikaz(ulov, riba, korisnik):
    izlaz = UlovIzlazSema().dump(ulov)
    izlaz['riba'] = StavkaSifarnikaSema().dump(riba)
    izlaz['korisnik'] = JavniKorisnikSema().dump(korisnik)
    return izlaz
