"""Poslovna logika za dnevnik ulova."""
from marshmallow import ValidationError

from app.extensions import db
from app.greske import ApiGreska
from app.models import DnevnikUlova, Korisnik, Lokacija, Riba
from app.slike.servis import obrisi_sliku
from app.sifarnici.sema import StavkaSifarnikaSema
from ..sema import JavniKorisnikSema, UlovIzlazSema
from .pomocno import postavi_sliku_na, redovi_po_id, ukloni_sliku_sa


def _proveri_ribu(id_ribe):
    """Riba može biti bilo koja iz šifarnika, ne samo ciljna riba lokacije."""
    if db.session.get(Riba, id_ribe) is None:
        raise ValidationError({'id_ribe': 'Ne postoji.'})


def napravi_ulov(podaci, lokacija, korisnik):
    """Snima ulov."""
    _proveri_ribu(podaci['id_ribe'])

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
    return _stranica_ulova(upit, stranica, po_stranici)


def moji_ulovi(korisnik, stranica, po_stranici):
    """Jedna stranica ulova korisnika sa svih lokacija, od najskorijeg.
    Uz svaki ulov ide i lokacija (id i naziv), jer su sa različitih mesta."""
    upit = (
        db.select(DnevnikUlova)
        .where(DnevnikUlova.id_korisnika == korisnik.id)
        .order_by(DnevnikUlova.datum_ulova.desc(), DnevnikUlova.id.desc())
    )
    return _stranica_ulova(upit, stranica, po_stranici, sa_lokacijom=True)


def _stranica_ulova(upit, stranica, po_stranici, sa_lokacijom=False):
    # error_out=False: stranica posle poslednje je prazna lista, a ne greška
    rezultat = db.paginate(upit, page=stranica, per_page=po_stranici, error_out=False)
    ulovi = rezultat.items
    ribe = redovi_po_id(Riba, {u.id_ribe for u in ulovi})
    korisnici = redovi_po_id(Korisnik, {u.id_korisnika for u in ulovi})
    izlaz = [_prikaz(u, ribe[u.id_ribe], korisnici[u.id_korisnika]) for u in ulovi]
    if sa_lokacijom:
        lokacije = redovi_po_id(Lokacija, {u.id_lokacije for u in ulovi})
        for ulov, prikaz in zip(ulovi, izlaz):
            lokacija = lokacije[ulov.id_lokacije]
            prikaz['lokacija'] = {'id': lokacija.id, 'naziv': lokacija.naziv}
    return {
        'ulovi': izlaz,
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


def nadji_ulov(lokacija, id_ulova):
    """Vraća ulov, ili 404 ako ne postoji ili je na drugoj lokaciji."""
    ulov = db.session.get(DnevnikUlova, id_ulova)
    if ulov is None or ulov.id_lokacije != lokacija.id:
        raise ApiGreska('Ulov nije pronađen.', 404)
    return ulov


def proveri_vlasnika_ulova(ulov, korisnik):
    """Ulov menja i briše samo onaj ko ga je zabeležio (ni admin, ni autor lokacije)."""
    if ulov.id_korisnika != korisnik.id:
        raise ApiGreska('Samo onaj ko je zabeležio ulov može da ga menja ili obriše.', 403)


def izmeni_ulov(ulov, podaci):
    """Zamenjuje sve podatke ulova. Slika ostaje ista."""
    _proveri_ribu(podaci['id_ribe'])
    for polje, vrednost in podaci.items():
        setattr(ulov, polje, vrednost)
    db.session.commit()
    return ulov


def obrisi_ulov(ulov):
    """Briše ulov, pa tek posle uspešnog commit-a i njegovu sliku sa diska."""
    slika = ulov.slika_ulova_url
    db.session.delete(ulov)
    db.session.commit()
    obrisi_sliku(slika)


def postavi_sliku_ulova(ulov, fajl):
    """Postavlja ili zamenjuje sliku ulova."""
    return postavi_sliku_na(ulov, 'slika_ulova_url', fajl)


def ukloni_sliku_ulova(ulov):
    """Bez greške i kad ulov nema sliku."""
    return ukloni_sliku_sa(ulov, 'slika_ulova_url')
