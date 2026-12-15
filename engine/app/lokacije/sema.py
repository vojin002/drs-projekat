"""Validacija podataka o ribolovnoj lokaciji."""
from marshmallow import Schema, fields, pre_load, validate

from app.models.enums import DobaDana, PreporucenaSezona, TezinaRibolova, TipVode

OBAVEZNO = {'required': 'Polje je obavezno.', 'null': 'Polje je obavezno.'}


def _tekst(najvise, obavezno=True):
    """Tekstualno polje sa najvećom dozvoljenom dužinom."""
    pravila = [validate.Length(max=najvise, error=f'Najviše {najvise} znakova.')]
    if obavezno:
        pravila.insert(0, validate.Length(min=1, error='Polje je obavezno.'))
    return fields.String(
        required=obavezno,
        allow_none=not obavezno,
        validate=pravila,
        error_messages={**OBAVEZNO, 'invalid': 'Mora biti tekst.'},
    )


def _koordinata(najmanje, najvise):
    return fields.Decimal(
        required=True,
        places=6,  # isto kao kolona u bazi
        validate=validate.Range(min=najmanje, max=najvise, error=f'Mora biti od {najmanje} do {najvise}.'),
        error_messages={**OBAVEZNO, 'invalid': 'Mora biti broj.', 'special': 'Mora biti broj.'},
    )


def _ceo_broj(najvise):
    return fields.Integer(
        required=True,
        strict=True,  # 2.5 se odbija, a ne zaokružuje
        validate=validate.Range(min=1, max=najvise, error=f'Mora biti od 1 do {najvise}.'),
        error_messages={**OBAVEZNO, 'invalid': 'Mora biti ceo broj.'},
    )


def _izbor(enum):
    """Polje koje prima samo vrednosti iz datog enum-a."""
    dozvoljeno = ', '.join(e.value for e in enum)
    return fields.Enum(
        enum,
        by_value=True,
        required=True,
        error_messages={**OBAVEZNO, 'unknown': f'Dozvoljene vrednosti: {dozvoljeno}.'},
    )


class LokacijaSema(Schema):
    error_messages = {'unknown': 'Nepoznato polje.', 'type': 'Neispravan format podataka.'}

    naziv = _tekst(100)
    geo_sirina = _koordinata(-90, 90)
    geo_duzina = _koordinata(-180, 180)
    tip_vode = _izbor(TipVode)
    preporucena_sezona = _izbor(PreporucenaSezona)
    doba_dana = _izbor(DobaDana)
    tezina_ribolova = _izbor(TezinaRibolova)
    preporuceno_trajanje_izleta_u_satima = _ceo_broj(720)
    broj_ribolovaca = _ceo_broj(100)
    oprema_i_mamci = _tekst(5000)
    koraci_tehnika = _tekst(5000, obavezno=False)

    @pre_load
    def skrati_razmake(self, podaci, **kwargs):
        """Uklanja razmake sa početka i kraja, da "   " ne prođe kao naziv."""
        if not isinstance(podaci, dict):
            return podaci  # marshmallow sam prijavljuje neispravan format
        return {k: v.strip() if isinstance(v, str) else v for k, v in podaci.items()}


class LokacijaIzlazSema(Schema):
    """Šta se vraća klijentu. Koordinate idu kao brojevi, a ne kao tekst."""
    id = fields.Integer()
    naziv = fields.String()
    geo_sirina = fields.Float()
    geo_duzina = fields.Float()
    tip_vode = fields.Enum(TipVode, by_value=True)
    preporucena_sezona = fields.Enum(PreporucenaSezona, by_value=True)
    doba_dana = fields.Enum(DobaDana, by_value=True)
    tezina_ribolova = fields.Enum(TezinaRibolova, by_value=True)
    preporuceno_trajanje_izleta_u_satima = fields.Integer()
    broj_ribolovaca = fields.Integer()
    oprema_i_mamci = fields.String()
    koraci_tehnika = fields.String()
    datum_objavljivanja = fields.DateTime()
    id_korisnika_objave = fields.Integer()
