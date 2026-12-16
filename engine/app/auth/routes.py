from flask import request

from app.greske import ApiGreska
from . import auth_bp
from .schemas import KorisnikSchema, RegistracijaSchema
from .services.korisnici import registruj_korisnika

korisnik_schema = KorisnikSchema()


def _json_telo():
    podaci = request.get_json(silent=True)
    if podaci is None:
        raise ApiGreska('Telo zahteva mora biti JSON.', 400)
    return podaci


@auth_bp.post('/registracija')
def registracija():
    podaci = RegistracijaSchema().load(_json_telo())
    korisnik = registruj_korisnika(podaci)
    return korisnik_schema.dump(korisnik), 201
