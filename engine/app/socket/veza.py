"""Uspostavljanje veze: token se šalje u auth delu ({"token": "..."}) i proverava
kao za REST: potpis i istek, crna lista (odjava) i postojanje korisnika u bazi."""
from flask_jwt_extended import decode_token
from flask_socketio import ConnectionRefusedError, emit, join_room
from jwt import ExpiredSignatureError

from app.auth.services.tokeni import je_opozvan
from app.extensions import db, socketio
from app.models import Korisnik
from app.models.enums import Uloga
from .obavestenja import ADMINI, soba_korisnika, soba_tokena


def proveri_token(auth):
    """Vraća (korisnik, podaci_tokena) ili baca ConnectionRefusedError sa porukom kao u REST-u."""
    token = auth.get('token') if isinstance(auth, dict) else None
    if not isinstance(token, str) or not token.strip():
        raise ConnectionRefusedError('Potrebna je prijava.')
    token = token.strip()
    if token.lower().startswith('bearer '):
        token = token[7:].strip()

    try:
        podaci = decode_token(token)
    except ExpiredSignatureError:
        raise ConnectionRefusedError('Token je istekao. Prijavite se ponovo.')
    except Exception:
        raise ConnectionRefusedError('Neispravan token.')

    if podaci.get('type') != 'access':
        raise ConnectionRefusedError('Neispravan token.')
    if je_opozvan(podaci['jti']):
        raise ConnectionRefusedError('Token je opozvan. Prijavite se ponovo.')

    try:
        korisnik = db.session.get(Korisnik, int(podaci['sub']))
    except (KeyError, TypeError, ValueError):
        korisnik = None
    if korisnik is None:
        raise ConnectionRefusedError('Korisnik ne postoji.')
    return korisnik, podaci


@socketio.on('connect')
def povezi(auth=None):
    korisnik, podaci = proveri_token(auth)
    join_room(soba_korisnika(korisnik.id))
    join_room(soba_tokena(podaci['jti']))
    # Uloga iz baze, ne iz tokena (isto kao dekorator uloga za REST).
    admin = korisnik.uloga == Uloga.ADMIN
    if admin:
        join_room(ADMINI)
    emit('veza:ok', {'id': korisnik.id, 'uloga': korisnik.uloga.value, 'admin': admin})
