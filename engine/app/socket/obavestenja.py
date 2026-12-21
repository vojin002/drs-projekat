"""Slanje događaja povezanim klijentima. Nijedna funkcija ne baca izuzetak:
greška oko WebSocket-a ne sme da pokvari HTTP zahtev. Istorija se ne čuva:
događaj dobijaju samo oni koji su povezani u tom trenutku."""
import logging

from app.extensions import socketio

log = logging.getLogger(__name__)

ADMINI = 'admini'
NAMESPACE = '/'


def soba_korisnika(id_korisnika):
    return f'korisnik:{id_korisnika}'


def soba_tokena(jti):
    return f'token:{jti}'


def obavesti(soba, dogadjaj, podaci):
    try:
        socketio.emit(dogadjaj, podaci, to=soba, namespace=NAMESPACE)
    except Exception:
        log.exception('Događaj %s nije poslat u sobu %s.', dogadjaj, soba)


def obavesti_admine(dogadjaj, podaci):
    obavesti(ADMINI, dogadjaj, podaci)


def obavesti_korisnika(id_korisnika, dogadjaj, podaci):
    obavesti(soba_korisnika(id_korisnika), dogadjaj, podaci)


def _prekini_vezu_sobe(soba):
    try:
        if socketio.server is None:
            return
        for sid, _ in list(socketio.server.manager.get_participants(NAMESPACE, soba)):
            socketio.server.disconnect(sid, namespace=NAMESPACE)
    except Exception:
        log.exception('Veze u sobi %s nisu prekinute.', soba)


def prekini_veze_tokena(jti):
    """Posle odjave: veze otvorene tim tokenom se zatvaraju."""
    _prekini_vezu_sobe(soba_tokena(jti))


def prekini_veze_korisnika(id_korisnika):
    """Posle brisanja naloga: sve veze tog korisnika se zatvaraju."""
    _prekini_vezu_sobe(soba_korisnika(id_korisnika))
