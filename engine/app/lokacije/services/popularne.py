"""Najpopularnije lokacije, keširane u Redis-u.

Ključ: lokacije:popularne (JSON lista), TTL 10 minuta.
Invalidacija: ključ se briše posle svake promene koja utiče na listu (dodavanje,
izmena i brisanje lokacije, promena slike, ocena, dodavanje i uklanjanje omiljenih).
Sledeći zahtev ponovo računa listu iz baze. Ako Redis ne radi, lista se računa
iz baze, a stranica radi normalno.
"""
import json
import logging

from redis.exceptions import RedisError

from app.extensions import db, redis_klijent
from app.models import Lokacija, Ocena, Omiljena
from ..sema import LokacijaIzlazSema

log = logging.getLogger(__name__)

KLJUC = 'lokacije:popularne'
TTL_SEKUNDI = 10 * 60
BROJ_LOKACIJA = 10


def popularne_lokacije():
    """Lista iz keša, a ako je nema, iz baze (i upisuje se u keš)."""
    try:
        sacuvano = redis_klijent.get(KLJUC)
        if sacuvano is not None:
            return json.loads(sacuvano)
    except RedisError:
        log.warning('Redis nije dostupan; popularne lokacije se čitaju iz baze.')
        return _iz_baze()

    lokacije = _iz_baze()
    try:
        redis_klijent.set(KLJUC, json.dumps(lokacije, ensure_ascii=False), ex=TTL_SEKUNDI)
    except RedisError:
        log.warning('Redis nije dostupan; popularne lokacije nisu keširane.')
    return lokacije


def obrisi_kes_popularnih():
    """Poziva se posle commit-a svake promene koja menja listu. Ne baca grešku."""
    try:
        redis_klijent.delete(KLJUC)
    except RedisError:
        # Ako brisanje ne uspe, stara lista ostaje najduže do isteka TTL-a.
        log.warning('Redis nije dostupan; keš popularnih lokacija nije obrisan.')


def _iz_baze():
    """Redosled: prosečna ocena, pa broj omiljenih, pa novija lokacija.
    Lokacije bez ocena idu posle ocenjenih."""
    ocene = (
        db.select(
            Ocena.id_lokacije,
            db.func.avg(Ocena.vrednost).label('prosek'),
            db.func.count().label('broj'),
        )
        .group_by(Ocena.id_lokacije)
        .subquery()
    )
    omiljene = (
        db.select(Omiljena.id_lokacije, db.func.count().label('broj'))
        .group_by(Omiljena.id_lokacije)
        .subquery()
    )
    broj_omiljenih = db.func.coalesce(omiljene.c.broj, 0)
    upit = (
        db.select(Lokacija, ocene.c.prosek, db.func.coalesce(ocene.c.broj, 0), broj_omiljenih)
        .outerjoin(ocene, ocene.c.id_lokacije == Lokacija.id)
        .outerjoin(omiljene, omiljene.c.id_lokacije == Lokacija.id)
        .order_by(
            ocene.c.prosek.is_(None),  # bez ocena na kraj
            ocene.c.prosek.desc(),
            broj_omiljenih.desc(),
            Lokacija.datum_objavljivanja.desc(),
            Lokacija.id.desc(),
        )
        .limit(BROJ_LOKACIJA)
    )
    rezultat = []
    for lokacija, prosek, broj_ocena, omiljenih in db.session.execute(upit):
        izlaz = LokacijaIzlazSema().dump(lokacija)
        izlaz['prosecna_ocena'] = None if prosek is None else round(float(prosek), 2)
        izlaz['broj_ocena'] = broj_ocena
        izlaz['broj_omiljenih'] = omiljenih
        rezultat.append(izlaz)
    return rezultat
