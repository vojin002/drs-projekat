from marshmallow import EXCLUDE, Schema, ValidationError, fields, pre_load, validate

from app.lokacije.sema import StranicenjeSema
from app.models.enums import ZahtevStatus

STATUSI_FILTERA = [s.value for s in ZahtevStatus] + ['svi']
MAKS_RAZLOG = 1000


class FilterZahtevaSema(StranicenjeSema):
    """?status=na_cekanju|odobren|odbijen|svi (podrazumevano na_cekanju) + straničenje."""
    status = fields.String(
        load_default=ZahtevStatus.NA_CEKANJU.value,
        validate=validate.OneOf(STATUSI_FILTERA, error=f"Status mora biti jedan od: {', '.join(STATUSI_FILTERA)}."),
    )


class OdbijanjeSema(Schema):
    class Meta:
        unknown = EXCLUDE

    razlog = fields.String(
        required=True,
        validate=[
            validate.Length(min=1, error='Razlog odbijanja je obavezan.'),
            validate.Length(max=MAKS_RAZLOG, error=f'Najviše {MAKS_RAZLOG} znakova.'),
        ],
        error_messages={'required': 'Razlog odbijanja je obavezan.', 'null': 'Razlog odbijanja je obavezan.',
                        'invalid': 'Mora biti tekst.'},
    )

    @pre_load
    def ocisti(self, podaci, **kwargs):
        if not isinstance(podaci, dict):
            raise ValidationError('Telo zahteva mora biti JSON objekat.')
        podaci = dict(podaci)
        if isinstance(podaci.get('razlog'), str):
            podaci['razlog'] = podaci['razlog'].strip()
        return podaci


class KorisnikUZahtevuSema(Schema):
    id = fields.Integer()
    ime = fields.String()
    prezime = fields.String()
    email = fields.String()
    uloga = fields.Function(lambda k: k.uloga.value)


class AdminUZahtevuSema(Schema):
    """Bez emaila: korisnik vidi samo ko je odlučio."""
    id = fields.Integer()
    ime = fields.String()
    prezime = fields.String()


class ZahtevIzlazSema(Schema):
    id = fields.Integer()
    status = fields.String()
    razlog_odbijanja = fields.String(allow_none=True)
    datum_slanja = fields.DateTime()
    datum_odluke = fields.DateTime(allow_none=True)
    korisnik = fields.Nested(KorisnikUZahtevuSema, allow_none=True)
    admin = fields.Nested(AdminUZahtevuSema, allow_none=True)
