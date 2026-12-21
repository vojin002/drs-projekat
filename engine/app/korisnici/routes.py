from flask import request
from flask_jwt_extended import current_user, jwt_required

from app.auth.dekoratori import uloga_potrebna
from app.auth.schemas import KorisnikSchema, ProfilSchema, PromenaEmailaSchema, PromenaLozinkeSchema
from app.greske import ApiGreska
from app.models.enums import Uloga
from app.slike.servis import fajl_iz_zahteva
from . import korisnici_bp
from .sema import FilterKorisnikaSema
from .services.admin import lista_korisnika, obrisi_korisnika
from .services.profil import izmeni_profil, postavi_sliku, promeni_email, promeni_lozinku, ukloni_sliku

korisnik_schema = KorisnikSchema()


def _json_telo():
    telo = request.get_json(silent=True)
    if telo is None:
        raise ApiGreska('Telo zahteva mora biti JSON.', 400)
    return telo


@korisnici_bp.get('/profil')
@jwt_required()
def prikazi_profil():
    return korisnik_schema.dump(current_user), 200


@korisnici_bp.put('/profil')
@jwt_required()
def izmeni():
    """Šalju se svi podaci profila, kao pri registraciji (bez emaila i lozinke)."""
    podaci = ProfilSchema().load(_json_telo())
    return korisnik_schema.dump(izmeni_profil(current_user, podaci)), 200


@korisnici_bp.put('/profil/lozinka')
@jwt_required()
def izmeni_lozinku():
    """{"stara_lozinka", "nova_lozinka"}; nova lozinka ima ista pravila kao pri registraciji."""
    podaci = PromenaLozinkeSchema().load(_json_telo())
    promeni_lozinku(current_user, podaci['stara_lozinka'], podaci['nova_lozinka'])
    return {'poruka': 'Lozinka je promenjena.'}, 200


@korisnici_bp.put('/profil/email')
@jwt_required()
def izmeni_email():
    """{"email", "lozinka"}: novi email i trenutna lozinka za potvrdu."""
    podaci = PromenaEmailaSchema().load(_json_telo())
    return korisnik_schema.dump(promeni_email(current_user, podaci['email'], podaci['lozinka'])), 200


@korisnici_bp.put('/profil/slika')
@jwt_required()
def promeni_sliku():
    """multipart/form-data sa poljem "slika"."""
    return korisnik_schema.dump(postavi_sliku(current_user, fajl_iz_zahteva())), 200


@korisnici_bp.delete('/profil/slika')
@jwt_required()
def obrisi_sliku():
    return korisnik_schema.dump(ukloni_sliku(current_user)), 200


# ---------- admin ----------

@korisnici_bp.get('')
@uloga_potrebna(Uloga.ADMIN)
def lista():
    """?uloga=ribolovac|autor|admin&pretraga=tekst&stranica=1&po_stranici=20"""
    parametri = FilterKorisnikaSema().load(request.args.to_dict())
    return lista_korisnika(**parametri), 200


@korisnici_bp.delete('/<int:id_korisnika>')
@uloga_potrebna(Uloga.ADMIN)
def obrisi(id_korisnika):
    """Briše nalog i sve vezano za njega (lokacije, komentare, ulove...) zajedno sa slikama."""
    obrisi_korisnika(id_korisnika, current_user)
    return '', 204
