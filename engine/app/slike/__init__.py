from flask import Blueprint

slike_bp = Blueprint('slike', __name__, url_prefix='/api/slike')

from . import routes  # noqa: E402,F401
