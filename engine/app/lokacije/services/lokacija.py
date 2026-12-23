"""Poslovna logika za lokacije (rute samo primaju zahtev i vraćaju odgovor)."""
from marshmallow import ValidationError

from app.extensions import db
from app.greske import ApiGreska
from app.slike.servis import obrisi_sliku, sacuvaj_sliku
from app.models import DodatnoOznacava, Komentar, Lokacija, Omiljena, Oznaka, PripadaLokaciji, Riba
from app.sifarnici.sema import StavkaSifarnikaSema
from ..sema import LokacijaIzlazSema
from .ocena import prosek_ocena
from .omiljena import broj_omiljenih
from .ulov import rekordni_ulov


def _nepostojeci(model, ids):
    """Vraća id-jeve koji ne postoje u tabeli datog modela."""
    if not ids:
        return []
    postojeci = set(db.session.scalars(db.select(model.id).where(model.id.in_(ids))))
    return sorted(set(ids) - postojeci)


def _proveri_ribe_i_oznake(ribe, oznake):
    greske = {}
    for polje, model, ids in (('ribe', Riba, ribe), ('oznake', Oznaka, oznake)):
        nepostojeci = _nepostojeci(model, ids)
        if nepostojeci:
            greske[polje] = f'Ne postoje: {", ".join(map(str, nepostojeci))}.'
    if greske:
        raise ValidationError(greske)


def nadji_lokaciju(id_lokacije):
    """Vraća lokaciju ili 404 ako ne postoji."""
    lokacija = db.session.get(Lokacija, id_lokacije)
    if lokacija is None:
        raise ApiGreska('Lokacija nije pronađena.', 404)
    return lokacija


def lista_lokacija(stranica, po_stranici):
    """Jedna stranica lokacija, od najnovije. Bez riba i oznaka (one su u detaljima)."""
    upit = db.select(Lokacija).order_by(Lokacija.datum_objavljivanja.desc(), Lokacija.id.desc())
    return _stranica_lokacija(upit, stranica, po_stranici)


def lista_omiljenih(korisnik, stranica, po_stranici):
    """Jedna stranica omiljenih lokacija korisnika, od poslednje dodate."""
    upit = (
        db.select(Lokacija)
        .join(Omiljena, Omiljena.id_lokacije == Lokacija.id)
        .where(Omiljena.id_korisnika == korisnik.id)
        .order_by(Omiljena.id.desc())
    )
    return _stranica_lokacija(upit, stranica, po_stranici)


def _stranica_lokacija(upit, stranica, po_stranici):
    # error_out=False: stranica posle poslednje je prazna lista, a ne greška
    rezultat = db.paginate(upit, page=stranica, per_page=po_stranici, error_out=False)
    return {
        'lokacije': LokacijaIzlazSema(many=True).dump(rezultat.items),
        'stranica': stranica,
        'po_stranici': po_stranici,
        'ukupno': rezultat.total,
        'broj_stranica': rezultat.pages,
    }


def napravi_lokaciju(podaci, autor):
    """Snima lokaciju i njene ribe i oznake. Ili se snimi sve, ili ništa."""
    ribe = podaci.pop('ribe')
    oznake = podaci.pop('oznake')
    _proveri_ribe_i_oznake(ribe, oznake)

    lokacija = Lokacija(**podaci, id_korisnika_objave=autor.id)
    db.session.add(lokacija)
    db.session.flush()  # baza dodeljuje id, a ništa još nije trajno snimljeno
    _dodaj_veze(lokacija.id, ribe, oznake)

    db.session.commit()
    return lokacija


def _dodaj_veze(id_lokacije, ribe, oznake):
    """Dodaje redove u vezne tabele. Commit radi pozivalac."""
    for id_ribe in ribe:
        db.session.add(PripadaLokaciji(id_ribe=id_ribe, id_lokacije=id_lokacije))
    for id_oznake in oznake:
        db.session.add(DodatnoOznacava(id_oznake=id_oznake, id_lokacije=id_lokacije))


def proveri_vlasnika(lokacija, korisnik):
    """Lokaciju sme da menja i briše samo autor koji ju je objavio (ni admin)."""
    if lokacija.id_korisnika_objave != korisnik.id:
        raise ApiGreska('Samo autor lokacije može da je menja ili obriše.', 403)


def obrisi_lokaciju(lokacija):
    """Briše lokaciju. Baza sama briše sve vezano za nju (ON DELETE CASCADE):
    ribe i oznake lokacije, ocene, omiljene, praćenja, komentare i ulove."""
    # Baza briše samo redove, a ne i fajlove, pa se putanje slika pamte pre brisanja.
    slike = [lokacija.slika_lokacije_url, *_slike_komentara(lokacija.id)]
    db.session.delete(lokacija)
    db.session.commit()
    for slika in slike:
        obrisi_sliku(slika)  # tek kad su redovi obrisani, da zapis ne ostane bez fajla


def _slike_komentara(id_lokacije):
    """Putanje slika ulova iz svih komentara na lokaciji."""
    upit = db.select(Komentar.slika_ulova_url).where(
        Komentar.id_lokacije == id_lokacije,
        Komentar.slika_ulova_url.is_not(None),
    )
    return db.session.scalars(upit).all()


def postavi_sliku(lokacija, fajl):
    """Čuva novu sliku, pa tek posle uspešnog commit-a briše staru sa diska."""
    nova = sacuvaj_sliku(fajl)
    stara = lokacija.slika_lokacije_url
    lokacija.slika_lokacije_url = nova
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        obrisi_sliku(nova)  # da ne ostane fajl bez zapisa u bazi
        raise
    obrisi_sliku(stara)
    return lokacija


def ukloni_sliku(lokacija):
    """Bez greške i kad lokacija nema sliku."""
    stara = lokacija.slika_lokacije_url
    if stara is not None:
        lokacija.slika_lokacije_url = None
        db.session.commit()
        obrisi_sliku(stara)
    return lokacija


def izmeni_lokaciju(lokacija, podaci):
    """Zamenjuje sve podatke lokacije, uključujući ribe i oznake."""
    ribe = podaci.pop('ribe')
    oznake = podaci.pop('oznake')
    _proveri_ribe_i_oznake(ribe, oznake)

    for polje, vrednost in podaci.items():
        setattr(lokacija, polje, vrednost)

    # Stare veze se brišu i upisuju nove; sve u istom commit-u.
    for vezna_tabela in (PripadaLokaciji, DodatnoOznacava):
        db.session.execute(db.delete(vezna_tabela).where(vezna_tabela.id_lokacije == lokacija.id))
    _dodaj_veze(lokacija.id, ribe, oznake)

    db.session.commit()
    return lokacija


def _stavke_lokacije(model, vezna_tabela, id_u_veznoj, id_lokacije):
    """Ribe (ili oznake) jedne lokacije: spaja šifarnik sa veznom tabelom."""
    upit = (
        db.select(model)
        .join(vezna_tabela, id_u_veznoj == model.id)
        .where(vezna_tabela.id_lokacije == id_lokacije)
        .order_by(model.vrsta)
    )
    return StavkaSifarnikaSema(many=True).dump(db.session.scalars(upit).all())


def detalji_lokacije(lokacija):
    """Lokacija zajedno sa ribama, oznakama, ocenom, brojem omiljenih i rekordnim ulovom, spremna za slanje klijentu."""
    izlaz = LokacijaIzlazSema().dump(lokacija)
    izlaz['ribe'] = _stavke_lokacije(Riba, PripadaLokaciji, PripadaLokaciji.id_ribe, lokacija.id)
    izlaz['oznake'] = _stavke_lokacije(Oznaka, DodatnoOznacava, DodatnoOznacava.id_oznake, lokacija.id)
    izlaz.update(prosek_ocena(lokacija.id))
    izlaz['broj_omiljenih'] = broj_omiljenih(lokacija.id)
    izlaz['rekordni_ulov'] = rekordni_ulov(lokacija.id)
    return izlaz
