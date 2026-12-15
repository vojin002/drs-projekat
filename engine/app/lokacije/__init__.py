from flask import Blueprint

lokacije_bp = Blueprint('lokacije', __name__, url_prefix='/api/lokacije')

from . import routes  # noqa: E402,F401  (registruje rute na blueprintu)
