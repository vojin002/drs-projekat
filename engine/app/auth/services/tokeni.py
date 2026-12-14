"""JWT tokeni, crna lista u Redisu i callbackovi flask-jwt-extended-a."""
from datetime import datetime, timezone

from flask_jwt_extended import create_access_token

from app.extensions import db, redis_klijent
from app.greske import odgovor_greske
from app.models import Korisnik


def _kljuc_crne_liste(jti):
    return f'jwt:crna_lista:{jti}'


def napravi_token(korisnik: Korisnik) -> str:
    return create_access_token(
        identity=str(korisnik.id),
        additional_claims={'uloga': korisnik.uloga.value},
    )


def opozovi_token(jwt_payload: dict):
    """Stavlja jti na crnu listu do isteka tokena."""
    preostalo = int(jwt_payload['exp'] - datetime.now(timezone.utc).timestamp())
    redis_klijent.set(_kljuc_crne_liste(jwt_payload['jti']), 1, ex=max(1, preostalo))


def je_opozvan(jti: str) -> bool:
    return redis_klijent.exists(_kljuc_crne_liste(jti)) > 0


def registruj_jwt_callbackove(jwt):
    @jwt.token_in_blocklist_loader
    def provera_crne_liste(jwt_header, jwt_payload):
        return je_opozvan(jwt_payload['jti'])

    @jwt.user_lookup_loader
    def ucitaj_korisnika(jwt_header, jwt_payload):
        try:
            korisnik_id = int(jwt_payload['sub'])
        except (TypeError, ValueError):
            return None
        return db.session.get(Korisnik, korisnik_id)

    @jwt.user_lookup_error_loader
    def korisnik_ne_postoji(jwt_header, jwt_payload):
        return odgovor_greske('Korisnik ne postoji.', 401)

    @jwt.unauthorized_loader
    def nema_tokena(razlog):
        return odgovor_greske('Potrebna je prijava.', 401)

    @jwt.expired_token_loader
    def istekao_token(jwt_header, jwt_payload):
        return odgovor_greske('Token je istekao. Prijavite se ponovo.', 401)

    @jwt.invalid_token_loader
    def neispravan_token(razlog):
        return odgovor_greske('Neispravan token.', 401)

    @jwt.revoked_token_loader
    def opozvan_token(jwt_header, jwt_payload):
        return odgovor_greske('Token je opozvan. Prijavite se ponovo.', 401)

    @jwt.needs_fresh_token_loader
    def potreban_svez_token(jwt_header, jwt_payload):
        return odgovor_greske('Potrebna je ponovna prijava.', 401)
