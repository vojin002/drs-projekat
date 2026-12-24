"""Pomoćne funkcije za više servisa."""
from app.extensions import db
from app.slike.servis import obrisi_sliku, sacuvaj_sliku


def redovi_po_id(model, ids):
    """Svi traženi redovi jednim upitom, kao rečnik {id: red}.

    Za listu od 20 komentara to je jedan upit za korisnike, umesto 20.
    """
    if not ids:
        return {}
    return {red.id: red for red in db.session.scalars(db.select(model).where(model.id.in_(ids)))}


def postavi_sliku_na(red, polje, fajl):
    """Čuva novu sliku u dato polje reda (npr. lokacija.slika_lokacije_url).

    Stara slika se briše sa diska tek posle uspešnog commit-a, a ako commit
    ne uspe, briše se nova, da ne ostane fajl bez zapisa u bazi.
    """
    nova = sacuvaj_sliku(fajl)
    stara = getattr(red, polje)
    setattr(red, polje, nova)
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        obrisi_sliku(nova)
        raise
    obrisi_sliku(stara)
    return red


def ukloni_sliku_sa(red, polje):
    """Uklanja sliku iz datog polja reda i sa diska. Bez greške i kad slike nema."""
    stara = getattr(red, polje)
    if stara is not None:
        setattr(red, polje, None)
        db.session.commit()
        obrisi_sliku(stara)
    return red
