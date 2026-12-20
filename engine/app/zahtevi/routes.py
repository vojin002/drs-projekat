from flask import request
from flask_jwt_extended import current_user, jwt_required

from app.auth.dekoratori import uloga_potrebna
from app.greske import ApiGreska
from app.models.enums import Uloga
from . import zahtevi_bp
from .sema import FilterZahtevaSema, OdbijanjeSema
from .services.zahtevi import (
    lista_zahteva, moji_zahtevi, odbij_zahtev, odobri_zahtev, podnesi_zahtev, u_izlaz,
)


@zahtevi_bp.post('')
@jwt_required()
def podnesi():
    """Ribolovac traži ulogu autora. Telo zahteva nije potrebno."""
    return u_izlaz([podnesi_zahtev(current_user)])[0], 201


@zahtevi_bp.get('/moji')
@jwt_required()
def moji():
    return {'zahtevi': moji_zahtevi(current_user)}, 200


@zahtevi_bp.get('')
@uloga_potrebna(Uloga.ADMIN)
def lista():
    """?status=na_cekanju|odobren|odbijen|svi&stranica=1&po_stranici=20"""
    parametri = FilterZahtevaSema().load(request.args.to_dict())
    return lista_zahteva(**parametri), 200


@zahtevi_bp.post('/<int:id_zahteva>/odobri')
@uloga_potrebna(Uloga.ADMIN)
def odobri(id_zahteva):
    return u_izlaz([odobri_zahtev(id_zahteva, current_user)])[0], 200


@zahtevi_bp.post('/<int:id_zahteva>/odbij')
@uloga_potrebna(Uloga.ADMIN)
def odbij(id_zahteva):
    """JSON: {"razlog": "..."} (obavezno)."""
    telo = request.get_json(silent=True)
    if telo is None:
        raise ApiGreska('Telo zahteva mora biti JSON.', 400)
    razlog = OdbijanjeSema().load(telo)['razlog']
    return u_izlaz([odbij_zahtev(id_zahteva, current_user, razlog)])[0], 200
