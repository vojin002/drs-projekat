import logging

from flask import jsonify
from sqlalchemy import text

from app.extensions import db, redis_klijent
from . import health_bp

log = logging.getLogger(__name__)


@health_bp.get('/health')
def health():
    stanje = {'baza': 'ok', 'redis': 'ok'}

    try:
        db.session.execute(text('SELECT 1'))
    except Exception:
        log.exception('Baza nije dostupna')
        db.session.rollback()
        stanje['baza'] = 'greska'

    try:
        redis_klijent.ping()
    except Exception:
        log.exception('Redis nije dostupan')
        stanje['redis'] = 'greska'

    ispravno = all(v == 'ok' for v in stanje.values())
    stanje['status'] = 'ok' if ispravno else 'greska'
    return jsonify(stanje), 200 if ispravno else 503
