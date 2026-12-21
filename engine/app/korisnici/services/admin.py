"""Admin upravljanje korisnicima: lista i brisanje naloga."""
from sqlalchemy import or_, select

from app.auth.schemas import KorisnikSchema
from app.extensions import db
from app.greske import ApiGreska
from app.models import DnevnikUlova, Komentar, Korisnik, Lokacija
from app.models.enums import Uloga
from app.slike.servis import obrisi_sliku
from app.socket.obavestenja import prekini_veze_korisnika


def lista_korisnika(stranica, po_stranici, uloga=None, pretraga=None):
    """Od najnovijeg naloga. Pretraga: svaka reč mora da se nađe u imenu, prezimenu ili emailu.

    Kolacija baze (utf8mb4_0900_ai_ci) ne razlikuje velika slova ni kvačice,
    pa "peric" nalazi i "Perić".
    """
    upit = select(Korisnik).order_by(Korisnik.datum_pridruzivanja.desc(), Korisnik.id.desc())
    if uloga is not None:
        upit = upit.where(Korisnik.uloga == uloga)
    for rec in (pretraga or '').split():
        upit = upit.where(or_(
            Korisnik.ime.contains(rec, autoescape=True),
            Korisnik.prezime.contains(rec, autoescape=True),
            Korisnik.email.contains(rec, autoescape=True),
        ))

    rezultat = db.paginate(upit, page=stranica, per_page=po_stranici, error_out=False)
    return {
        'korisnici': KorisnikSchema(many=True).dump(rezultat.items),
        'stranica': stranica,
        'po_stranici': po_stranici,
        'ukupno': rezultat.total,
        'broj_stranica': rezultat.pages,
    }


def _slike_koje_nestaju(id_korisnika):
    """Putanje svih slika čiji redovi nestaju kad baza (CASCADE) obriše korisnika:

    - profilna slika korisnika
    - slike njegovih lokacija
    - slike iz komentara i ulova koje je on napisao/zabeležio
    - slike iz komentara i ulova DRUGIH korisnika na njegovim lokacijama
      (i oni se brišu, jer se brišu lokacije)
    """
    njegove_lokacije = select(Lokacija.id).where(Lokacija.id_korisnika_objave == id_korisnika)
    upiti = [
        select(Korisnik.profilna_slika_url).where(Korisnik.id == id_korisnika),
        select(Lokacija.slika_lokacije_url).where(Lokacija.id_korisnika_objave == id_korisnika),
        select(Komentar.slika_ulova_url).where(or_(
            Komentar.id_korisnika == id_korisnika, Komentar.id_lokacije.in_(njegove_lokacije))),
        select(DnevnikUlova.slika_ulova_url).where(or_(
            DnevnikUlova.id_korisnika == id_korisnika, DnevnikUlova.id_lokacije.in_(njegove_lokacije))),
    ]
    slike = set()
    for upit in upiti:
        slike.update(p for p in db.session.scalars(upit) if p)
    return slike


def obrisi_korisnika(id_korisnika, admin):
    """Briše nalog; baza briše sve vezano za njega (ON DELETE CASCADE), a kod briše fajlove slika."""
    # Zaključan red: dok traje brisanje, korisnik ne može da menja sliku ni ulogu.
    upit = (select(Korisnik).where(Korisnik.id == id_korisnika)
            .with_for_update().execution_options(populate_existing=True))
    korisnik = db.session.scalar(upit)
    if korisnik is None:
        raise ApiGreska('Korisnik nije pronađen.', 404)
    if korisnik.id == admin.id:
        raise ApiGreska('Ne možete da obrišete sopstveni nalog.', 409)
    if korisnik.uloga == Uloga.ADMIN:
        raise ApiGreska('Administratorski nalog ne može da se obriše.', 409)

    slike = _slike_koje_nestaju(korisnik.id)
    db.session.delete(korisnik)
    db.session.commit()

    # Fajlovi tek posle uspešnog commita: ako brisanje u bazi padne, slike ostaju uz svoje redove.
    for slika in slike:
        obrisi_sliku(slika)
    prekini_veze_korisnika(id_korisnika)  # otvoren WebSocket obrisanog korisnika se zatvara
