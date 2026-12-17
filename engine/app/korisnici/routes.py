from flask import request
from flask_jwt_extended import current_user, jwt_required

from app.auth.schemas import KorisnikSchema, ProfilSchema
from app.greske import ApiGreska
from app.slike.servis import fajl_iz_zahteva
from . import korisnici_bp
from .services.profil import izmeni_profil, postavi_sliku, ukloni_sliku

korisnik_schema = KorisnikSchema()


@korisnici_bp.get('/profil')
@jwt_required()
def prikazi_profil():
    return korisnik_schema.dump(current_user), 200


@korisnici_bp.put('/profil')
@jwt_required()
def izmeni():
    """Šalju se svi podaci profila, kao pri registraciji (bez emaila i lozinke)."""
    telo = request.get_json(silent=True)
    if telo is None:
        raise ApiGreska('Telo zahteva mora biti JSON.', 400)
    podaci = ProfilSchema().load(telo)
    return korisnik_schema.dump(izmeni_profil(current_user, podaci)), 200


@korisnici_bp.put('/profil/slika')
@jwt_required()
def promeni_sliku():
    """multipart/form-data sa poljem "slika"."""
    return korisnik_schema.dump(postavi_sliku(current_user, fajl_iz_zahteva())), 200


@korisnici_bp.delete('/profil/slika')
@jwt_required()
def obrisi_sliku():
    return korisnik_schema.dump(ukloni_sliku(current_user)), 200
