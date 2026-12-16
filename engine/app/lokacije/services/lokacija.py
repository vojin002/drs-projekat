"""Poslovna logika za lokacije (rute samo primaju zahtev i vraćaju odgovor)."""
from marshmallow import ValidationError

from app.extensions import db
from app.greske import ApiGreska
from app.models import DodatnoOznacava, Lokacija, Oznaka, PripadaLokaciji, Riba
from app.sifarnici.sema import StavkaSifarnikaSema
from ..sema import LokacijaIzlazSema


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

    for id_ribe in ribe:
        db.session.add(PripadaLokaciji(id_ribe=id_ribe, id_lokacije=lokacija.id))
    for id_oznake in oznake:
        db.session.add(DodatnoOznacava(id_oznake=id_oznake, id_lokacije=lokacija.id))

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
    """Lokacija zajedno sa ribama i oznakama, spremna za slanje klijentu."""
    izlaz = LokacijaIzlazSema().dump(lokacija)
    izlaz['ribe'] = _stavke_lokacije(Riba, PripadaLokaciji, PripadaLokaciji.id_ribe, lokacija.id)
    izlaz['oznake'] = _stavke_lokacije(Oznaka, DodatnoOznacava, DodatnoOznacava.id_oznake, lokacija.id)
    return izlaz
