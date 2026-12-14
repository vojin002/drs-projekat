"""Praćenje neuspešnih prijava po emailu u Redisu.

- prijava:promasaji:{email}  brojač promašaja, ističe posle PERIOD_SEKUNDI od prvog promašaja
- prijava:blokada:{email}    postoji dok traje blokada (TTL = TRAJANJE_BLOKADE_SEKUNDI)
"""
import math

from app.extensions import redis_klijent

MAKS_PROMASAJA = 3
TRAJANJE_BLOKADE_SEKUNDI = 15 * 60
PERIOD_SEKUNDI = 15 * 60


def normalizuj_email(email: str) -> str:
    return (email or '').strip().lower()


def _kljuc_promasaji(email):
    return f'prijava:promasaji:{normalizuj_email(email)}'


def _kljuc_blokada(email):
    return f'prijava:blokada:{normalizuj_email(email)}'


def je_blokiran(email):
    """Vraća (blokiran, preostali_minuti)."""
    ttl = redis_klijent.ttl(_kljuc_blokada(email))
    if ttl is None or ttl < 0:
        # -2: ključ ne postoji; -1: ne bi smelo da se desi, ali se ne tretira kao blokada.
        return False, 0
    return True, max(1, math.ceil(ttl / 60))


def zabelezi_promasaj(email):
    """Beleži promašaj. Vraća True ako je ovim promašajem nalog blokiran."""
    kljuc = _kljuc_promasaji(email)
    broj = redis_klijent.incr(kljuc)
    if broj == 1:
        redis_klijent.expire(kljuc, PERIOD_SEKUNDI)
    if broj >= MAKS_PROMASAJA:
        redis_klijent.set(_kljuc_blokada(email), 1, ex=TRAJANJE_BLOKADE_SEKUNDI)
        redis_klijent.delete(kljuc)
        return True
    return False


def resetuj(email):
    redis_klijent.delete(_kljuc_promasaji(email))
