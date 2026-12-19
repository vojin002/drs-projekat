"""Poslovna logika za komentare na lokaciju."""
from app.extensions import db
from app.models import Komentar, Korisnik
from ..sema import AutorKomentaraSema, KomentarIzlazSema


def napravi_komentar(podaci, lokacija, korisnik):
    """Snima komentar. Datum upisuje baza."""
    komentar = Komentar(**podaci, id_korisnika=korisnik.id, id_lokacije=lokacija.id)
    db.session.add(komentar)
    db.session.commit()
    return komentar


def lista_komentara(lokacija, stranica, po_stranici):
    """Jedna stranica komentara na lokaciju, od najnovijeg."""
    upit = (
        db.select(Komentar)
        .where(Komentar.id_lokacije == lokacija.id)
        .order_by(Komentar.datum.desc(), Komentar.id.desc())
    )
    # error_out=False: stranica posle poslednje je prazna lista, a ne greška
    rezultat = db.paginate(upit, page=stranica, per_page=po_stranici, error_out=False)
    korisnici = _korisnici_po_id({k.id_korisnika for k in rezultat.items})
    return {
        'komentari': [prikaz_komentara(k, korisnici[k.id_korisnika]) for k in rezultat.items],
        'stranica': stranica,
        'po_stranici': po_stranici,
        'ukupno': rezultat.total,
        'broj_stranica': rezultat.pages,
    }


def _korisnici_po_id(ids):
    """Svi potrebni korisnici jednim upitom, umesto po jedan upit za svaki komentar."""
    korisnici = db.session.scalars(db.select(Korisnik).where(Korisnik.id.in_(ids)))
    return {korisnik.id: korisnik for korisnik in korisnici}


def prikaz_komentara(komentar, korisnik):
    """Komentar zajedno sa onim ko ga je napisao, spreman za slanje klijentu."""
    izlaz = KomentarIzlazSema().dump(komentar)
    izlaz['korisnik'] = AutorKomentaraSema().dump(korisnik)
    return izlaz
