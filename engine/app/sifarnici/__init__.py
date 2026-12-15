"""Šifarnici: gotove liste vrednosti (ribe, oznake) iz kojih korisnik bira."""
from flask import Blueprint

sifarnici_bp = Blueprint('sifarnici', __name__, url_prefix='/api')

from . import routes  # noqa: E402,F401  (registruje rute na blueprintu)
