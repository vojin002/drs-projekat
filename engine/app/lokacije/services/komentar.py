"""Poslovna logika za komentare na lokaciju."""
from app.extensions import db
from app.greske import ApiGreska
from app.mejl import posalji_mejl
from app.models import Komentar, Korisnik
from app.slike.servis import obrisi_sliku, sacuvaj_sliku
from ..sema import AutorKomentaraSema, KomentarIzlazSema


def napravi_komentar(podaci, lokacija, korisnik):
    """Snima komentar i obaveštava autora lokacije. Datum upisuje baza."""
    komentar = Komentar(**podaci, id_korisnika=korisnik.id, id_lokacije=lokacija.id)
    db.session.add(komentar)
    db.session.commit()
    _obavesti_autora_lokacije(komentar, lokacija, korisnik)  # tek kad je komentar sigurno snimljen
    return komentar


def _obavesti_autora_lokacije(komentar, lokacija, korisnik):
    """Šalje mejl autoru lokacije, osim kad komentariše svoju lokaciju."""
    if lokacija.id_korisnika_objave == korisnik.id:
        return
    autor = db.session.get(Korisnik, lokacija.id_korisnika_objave)
    # posalji_mejl ne čeka slanje i ne baca grešku, pa ne može da pokvari zahtev.
    posalji_mejl(
        autor.email,
        f'Novi komentar na lokaciji {lokacija.naziv}',
        f'{korisnik.ime} {korisnik.prezime} je ostavio/la komentar na lokaciji "{lokacija.naziv}".\n\n'
        f'Naslov: {komentar.naslov}\n\n'
        f'{komentar.tekst}\n',
    )


def nadji_komentar(lokacija, id_komentara):
    """Vraća komentar, ili 404 ako ne postoji ili je na drugoj lokaciji."""
    komentar = db.session.get(Komentar, id_komentara)
    if komentar is None or komentar.id_lokacije != lokacija.id:
        raise ApiGreska('Komentar nije pronađen.', 404)
    return komentar


def proveri_autora_komentara(komentar, korisnik):
    """Sliku dodaje samo onaj ko je napisao komentar (ni admin, ni autor lokacije)."""
    if komentar.id_korisnika != korisnik.id:
        raise ApiGreska('Samo autor komentara može da doda sliku.', 403)


def postavi_sliku_komentara(komentar, fajl):
    """Čuva novu sliku, pa tek posle uspešnog commit-a briše staru sa diska."""
    nova = sacuvaj_sliku(fajl)
    stara = komentar.slika_ulova_url
    komentar.slika_ulova_url = nova
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        obrisi_sliku(nova)  # da ne ostane fajl bez zapisa u bazi
        raise
    obrisi_sliku(stara)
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
