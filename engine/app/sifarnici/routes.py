from flask import jsonify
from flask_jwt_extended import jwt_required

from app.extensions import db
from app.models import Oznaka, Riba
from . import sifarnici_bp
from .sema import StavkaSifarnikaSema


def _sve_sortirano(model):
    return db.session.scalars(db.select(model).order_by(model.vrsta)).all()


@sifarnici_bp.get('/ribe')
@jwt_required()
def lista_riba():
    """Sve vrste riba, po abecedi. Dostupno svakom prijavljenom korisniku."""
    return jsonify(StavkaSifarnikaSema(many=True).dump(_sve_sortirano(Riba)))


@sifarnici_bp.get('/oznake')
@jwt_required()
def lista_oznaka():
    """Sve dodatne oznake lokacija, po abecedi."""
    return jsonify(StavkaSifarnikaSema(many=True).dump(_sve_sortirano(Oznaka)))
