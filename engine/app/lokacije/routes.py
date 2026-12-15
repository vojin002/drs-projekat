from flask import jsonify, request
from flask_jwt_extended import current_user

from app.auth.dekoratori import uloga_potrebna
from app.models.enums import Uloga
from . import lokacije_bp
from .sema import LokacijaSema
from .services.lokacija import detalji_lokacije, napravi_lokaciju


@lokacije_bp.post('')
@uloga_potrebna(Uloga.AUTOR)
def dodaj_lokaciju():
    """Autor objavljuje novu lokaciju."""
    # Neispravni podaci bacaju ValidationError, koji greske.py pretvara u 400.
    podaci = LokacijaSema().load(request.get_json())

    # Autor se uzima iz tokena, nikad iz zahteva.
    lokacija = napravi_lokaciju(podaci, current_user)

    return jsonify(detalji_lokacije(lokacija)), 201
