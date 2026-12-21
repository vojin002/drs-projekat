from flask import request
from flask_jwt_extended import current_user, get_jwt, jwt_required

from app.greske import ApiGreska
from app.socket.obavestenja import prekini_veze_tokena
from . import auth_bp
from .schemas import KorisnikSchema, PrijavaSchema, RegistracijaSchema
from .services.korisnici import autentifikuj, registruj_korisnika
from .services.tokeni import napravi_token, opozovi_token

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


@auth_bp.post('/prijava')
def prijava():
    podaci = PrijavaSchema().load(_json_telo())
    korisnik = autentifikuj(podaci['email'], podaci['lozinka'])
    return {
        'access_token': napravi_token(korisnik),
        'korisnik': korisnik_schema.dump(korisnik),
    }, 200


@auth_bp.post('/odjava')
@jwt_required()
def odjava():
    podaci = get_jwt()
    opozovi_token(podaci)
    prekini_veze_tokena(podaci['jti'])  # WebSocket otvoren ovim tokenom se zatvara
    return {'poruka': 'Uspešno ste se odjavili.'}, 200


@auth_bp.get('/ja')
@jwt_required()
def ja():
    return korisnik_schema.dump(current_user), 200
