from flask import jsonify, request
from flask_jwt_extended import current_user

from app.auth.dekoratori import uloga_potrebna
from app.extensions import db
from app.models import Lokacija
from app.models.enums import Uloga
from . import lokacije_bp
from .sema import LokacijaIzlazSema, LokacijaSema


@lokacije_bp.post('')
@uloga_potrebna(Uloga.AUTOR)
def dodaj_lokaciju():
    """Autor objavljuje novu lokaciju."""
    # Neispravni podaci bacaju ValidationError, koji greske.py pretvara u 400.
    podaci = LokacijaSema().load(request.get_json())

    # Autor se uzima iz tokena, nikad iz zahteva.
    lokacija = Lokacija(**podaci, id_korisnika_objave=current_user.id)
    db.session.add(lokacija)
    db.session.commit()

    return jsonify(LokacijaIzlazSema().dump(lokacija)), 201
