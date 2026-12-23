"""Pomoćne funkcije za više servisa."""
from app.extensions import db


def redovi_po_id(model, ids):
    """Svi traženi redovi jednim upitom, kao rečnik {id: red}.

    Za listu od 20 komentara to je jedan upit za korisnike, umesto 20.
    """
    if not ids:
        return {}
    return {red.id: red for red in db.session.scalars(db.select(model).where(model.id.in_(ids)))}
