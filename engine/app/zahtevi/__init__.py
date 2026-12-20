from flask import Blueprint

zahtevi_bp = Blueprint('zahtevi', __name__, url_prefix='/api/zahtevi-za-ulogu')

from . import routes  # noqa: E402,F401
