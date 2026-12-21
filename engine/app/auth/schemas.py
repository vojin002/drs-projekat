from datetime import date

from marshmallow import EXCLUDE, Schema, ValidationError, fields, pre_load, validate, validates, validates_schema

from app.models.enums import Pol

OBAVEZNO = 'Polje je obavezno.'
PRAZNO = 'Polje ne sme biti prazno.'
MAKS_BAJTOVA_LOZINKE = 72  # bcrypt ograničenje


def _tekst(maks):
    return fields.String(
        required=True,
        validate=[
            validate.Length(min=1, error=PRAZNO),
            validate.Length(max=maks, error=f'Najviše {maks} znakova.'),
        ],
        error_messages={'required': OBAVEZNO, 'null': OBAVEZNO, 'invalid': 'Mora biti tekst.'},
    )


class ProfilSchema(Schema):
    """Lični podaci korisnika: zajednička pravila za registraciju i izmenu profila."""

    class Meta:
        unknown = EXCLUDE  # npr. "uloga", "email" ili "lozinka" pri izmeni profila se ignorišu

    ime = _tekst(45)
    prezime = _tekst(45)
    datum_rodjenja = fields.Date(
        required=True,
        error_messages={
            'required': OBAVEZNO, 'null': OBAVEZNO,
            'invalid': 'Neispravan datum, očekuje se format GGGG-MM-DD.',
        },
    )
    pol = fields.Enum(
        Pol,
        by_value=True,
        required=True,
        error_messages={
            'required': OBAVEZNO, 'null': OBAVEZNO,
            'unknown': f"Pol mora biti jedan od: {', '.join(p.value for p in Pol)}.",
        },
    )
    drzava = _tekst(45)
    ulica = _tekst(100)
    broj = _tekst(20)

    @pre_load
    def ocisti(self, podaci, **kwargs):
        if not isinstance(podaci, dict):
            raise ValidationError('Telo zahteva mora biti JSON objekat.')
        podaci = dict(podaci)
        for kljuc, vrednost in podaci.items():
            if isinstance(vrednost, str) and kljuc != 'lozinka':
                podaci[kljuc] = vrednost.strip()
        if isinstance(podaci.get('email'), str):
            podaci['email'] = podaci['email'].lower()
        return podaci

    @validates('datum_rodjenja')
    def datum_u_proslosti(self, vrednost, **kwargs):
        if vrednost >= date.today():
            raise ValidationError('Datum rođenja mora biti u prošlosti.')


def _lozinka_nije_preduga(vrednost):
    if len(vrednost.encode('utf-8')) > MAKS_BAJTOVA_LOZINKE:
        raise ValidationError(f'Lozinka sme imati najviše {MAKS_BAJTOVA_LOZINKE} bajta.')


def _nova_lozinka():
    """Pravila za lozinku koja se postavlja (registracija i promena lozinke)."""
    return fields.String(
        required=True,
        validate=[
            validate.Length(min=8, error='Lozinka mora imati najmanje 8 znakova.'),
            _lozinka_nije_preduga,
        ],
        error_messages={'required': OBAVEZNO, 'null': OBAVEZNO, 'invalid': 'Mora biti tekst.'},
    )


def _trenutna_lozinka():
    """Lozinka za potvrdu: bez pravila o dužini, pogrešna lozinka nije greška formata."""
    return fields.String(
        required=True,
        validate=validate.Length(min=1, error=PRAZNO),
        error_messages={'required': OBAVEZNO, 'null': OBAVEZNO, 'invalid': 'Mora biti tekst.'},
    )


def _email():
    return fields.Email(
        required=True,
        validate=validate.Length(max=100, error='Najviše 100 znakova.'),
        error_messages={'required': OBAVEZNO, 'null': OBAVEZNO, 'invalid': 'Neispravan format emaila.'},
    )


def _proveri_objekat(podaci):
    if not isinstance(podaci, dict):
        raise ValidationError('Telo zahteva mora biti JSON objekat.')
    return dict(podaci)


class RegistracijaSchema(ProfilSchema):
    email = _email()
    lozinka = _nova_lozinka()


class PromenaLozinkeSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    stara_lozinka = _trenutna_lozinka()
    nova_lozinka = _nova_lozinka()

    @pre_load
    def ocisti(self, podaci, **kwargs):
        return _proveri_objekat(podaci)  # lozinke se ne skraćuju

    @validates_schema
    def nova_razlicita_od_stare(self, podaci, **kwargs):
        if podaci['stara_lozinka'] == podaci['nova_lozinka']:
            raise ValidationError('Nova lozinka mora biti različita od stare.', 'nova_lozinka')


class PromenaEmailaSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    email = _email()
    lozinka = _trenutna_lozinka()

    @pre_load
    def ocisti(self, podaci, **kwargs):
        podaci = _proveri_objekat(podaci)
        if isinstance(podaci.get('email'), str):
            podaci['email'] = podaci['email'].strip().lower()  # isto kao pri registraciji
        return podaci


class PrijavaSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    email = fields.Email(
        required=True,
        error_messages={'required': OBAVEZNO, 'null': OBAVEZNO, 'invalid': 'Neispravan format emaila.'},
    )
    # Bez pravila o dužini: pogrešna lozinka bilo koje dužine je promašaj (401), ne greška validacije.
    lozinka = fields.String(
        required=True,
        validate=validate.Length(min=1, error=PRAZNO),
        error_messages={'required': OBAVEZNO, 'null': OBAVEZNO, 'invalid': 'Mora biti tekst.'},
    )

    @pre_load
    def ocisti(self, podaci, **kwargs):
        if not isinstance(podaci, dict):
            raise ValidationError('Telo zahteva mora biti JSON objekat.')
        podaci = dict(podaci)
        if isinstance(podaci.get('email'), str):
            podaci['email'] = podaci['email'].strip().lower()
        return podaci


class KorisnikSchema(Schema):
    id = fields.Integer()
    ime = fields.String()
    prezime = fields.String()
    email = fields.String()
    datum_rodjenja = fields.Date()
    pol = fields.Enum(Pol, by_value=True)
    drzava = fields.String()
    ulica = fields.String()
    broj = fields.String()
    uloga = fields.Function(lambda k: k.uloga.value)
    profilna_slika_url = fields.String(allow_none=True)
    datum_pridruzivanja = fields.DateTime()
