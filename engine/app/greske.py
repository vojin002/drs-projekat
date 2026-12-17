"""Jedinstven format grešaka: {"error": "poruka"} ili {"error": "...", "fields": {...}}."""
import logging

from flask import jsonify
from marshmallow import ValidationError
from werkzeug.exceptions import BadRequest, HTTPException

log = logging.getLogger(__name__)

PORUKE = {
    400: 'Neispravan zahtev.',
    401: 'Potrebna je prijava.',
    403: 'Nemate dozvolu za ovu akciju.',
    404: 'Resurs nije pronađen.',
    405: 'Metoda nije dozvoljena.',
    409: 'Konflikt.',
    413: 'Zahtev je prevelik.',
    415: 'Telo zahteva mora biti JSON.',
    429: 'Previše zahteva.',
    500: 'Greška na serveru.',
}


class ApiGreska(Exception):
    def __init__(self, poruka, status=400, polja=None):
        super().__init__(poruka)
        self.poruka = poruka
        self.status = status
        self.polja = polja


def odgovor_greske(poruka, status, polja=None):
    telo = {'error': poruka}
    if polja:
        telo['fields'] = polja
    return jsonify(telo), status


def _sredi_polja(poruke):
    """Marshmallow vraća liste poruka po polju; zadržava se prva."""
    polja = {}
    for polje, poruka in poruke.items():
        if isinstance(poruka, list):
            poruka = poruka[0] if poruka else 'Neispravna vrednost.'
        elif isinstance(poruka, dict):
            poruka = next(iter(_sredi_polja(poruka).values()), 'Neispravna vrednost.')
        polja[polje] = str(poruka)
    return polja


def registruj_handlere(app):
    @app.errorhandler(ApiGreska)
    def api_greska(e):
        return odgovor_greske(e.poruka, e.status, e.polja)

    @app.errorhandler(ValidationError)
    def greska_validacije(e):
        poruke = e.messages if isinstance(e.messages, dict) else {'_schema': e.messages}
        return odgovor_greske('Neispravni podaci.', 400, _sredi_polja(poruke))

    @app.errorhandler(BadRequest)
    def los_zahtev(e):
        return odgovor_greske(PORUKE[400], 400)

    @app.errorhandler(HTTPException)
    def http_greska(e):
        return odgovor_greske(PORUKE.get(e.code, e.name), e.code)

    @app.errorhandler(Exception)
    def neocekivana_greska(e):
        log.exception('Neočekivana greška')
        return odgovor_greske(PORUKE[500], 500)
