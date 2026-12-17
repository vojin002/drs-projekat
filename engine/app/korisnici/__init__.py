from flask import Blueprint

korisnici_bp = Blueprint('korisnici', __name__, url_prefix='/api/korisnici')

from . import routes  # noqa: E402,F401
