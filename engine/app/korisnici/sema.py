from marshmallow import fields, validate

from app.lokacije.sema import StranicenjeSema
from app.models.enums import Uloga


class FilterKorisnikaSema(StranicenjeSema):
    """?uloga=ribolovac|autor|admin&pretraga=tekst + straničenje (kao kod lokacija i zahteva)."""
    uloga = fields.Enum(
        Uloga, by_value=True, load_default=None,
        error_messages={'unknown': f"Uloga mora biti jedna od: {', '.join(u.value for u in Uloga)}."},
    )
    pretraga = fields.String(
        load_default=None,
        validate=validate.Length(max=100, error='Najviše 100 znakova.'),
    )
