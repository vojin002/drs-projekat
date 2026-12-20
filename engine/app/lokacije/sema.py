"""Validacija podataka o ribolovnoj lokaciji."""
from marshmallow import Schema, ValidationError, fields, pre_load, validate

from app.models.enums import DobaDana, PreporucenaSezona, TezinaRibolova, TipVode

OBAVEZNO = {'required': 'Polje je obavezno.', 'null': 'Polje je obavezno.'}


def _tekst(najvise, obavezno=True):
    """Tekstualno polje sa najvećom dozvoljenom dužinom."""
    pravila = [validate.Length(max=najvise, error=f'Najviše {najvise} znakova.')]
    if obavezno:
        pravila.insert(0, validate.Length(min=1, error='Polje je obavezno.'))
    # Neobavezno polje koje nije poslato postaje None, pa ga PUT briše.
    podrazumevano = {'required': True} if obavezno else {'load_default': None, 'allow_none': True}
    return fields.String(
        validate=pravila,
        error_messages={**OBAVEZNO, 'invalid': 'Mora biti tekst.'},
        **podrazumevano,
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


def _bez_duplikata(lista):
    if len(set(lista)) != len(lista):
        raise ValidationError('Isti izbor je naveden više puta.')


def _lista_id(obavezna):
    """Lista id-jeva iz šifarnika (npr. ribe: [1, 4]). Da li id-jevi postoje, proverava server u bazi."""
    pravila = [validate.Length(max=50, error='Najviše 50 izbora.'), _bez_duplikata]
    if obavezna:
        pravila.insert(0, validate.Length(min=1, error='Izaberite bar jednu stavku.'))
    jedan_id = fields.Integer(
        strict=True,
        validate=validate.Range(min=1, error='Neispravan id.'),
        error_messages={'invalid': 'Id mora biti ceo broj.', 'null': 'Id mora biti ceo broj.'},
    )
    # Neobavezna lista (oznake): kada je nema, podrazumeva se prazna lista.
    podrazumevano = {'required': True} if obavezna else {'load_default': list}
    return fields.List(
        jedan_id,
        validate=pravila,
        error_messages={**OBAVEZNO, 'invalid': 'Mora biti lista.'},
        **podrazumevano,
    )


class UlaznaSema(Schema):
    """Zajedničko za podatke koje šalje klijent."""
    error_messages = {'unknown': 'Nepoznato polje.', 'type': 'Neispravan format podataka.'}

    @pre_load
    def skrati_razmake(self, podaci, **kwargs):
        """Uklanja razmake sa početka i kraja, da "   " ne prođe kao naziv."""
        if not isinstance(podaci, dict):
            return podaci  # marshmallow sam prijavljuje neispravan format
        return {k: v.strip() if isinstance(v, str) else v for k, v in podaci.items()}


class LokacijaSema(UlaznaSema):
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
    ribe = _lista_id(obavezna=True)
    oznake = _lista_id(obavezna=False)


class KomentarSema(UlaznaSema):
    naslov = _tekst(100)
    tekst = _tekst(5000)


class OcenaSema(UlaznaSema):
    ocena = _ceo_broj(5)


def _parametar(podrazumevano, najvise):
    """Broj iz adrese (?stranica=2). Nije strict, jer iz adrese sve stiže kao tekst."""
    return fields.Integer(
        load_default=podrazumevano,
        validate=validate.Range(min=1, max=najvise, error=f'Mora biti od 1 do {najvise}.'),
        error_messages={'invalid': 'Mora biti ceo broj.'},
    )


class StranicenjeSema(Schema):
    error_messages = {'unknown': 'Nepoznat parametar.'}

    stranica = _parametar(1, 1_000_000)
    po_stranici = _parametar(20, 100)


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
    slika_lokacije_url = fields.String()
    datum_objavljivanja = fields.DateTime()
    id_korisnika_objave = fields.Integer()


class AutorKomentaraSema(Schema):
    """Samo javni podaci: mejl se ne šalje klijentu."""
    id = fields.Integer()
    ime = fields.String()
    prezime = fields.String()


class KomentarIzlazSema(Schema):
    id = fields.Integer()
    naslov = fields.String()
    tekst = fields.String()
    slika_ulova_url = fields.String()
    datum = fields.DateTime()
