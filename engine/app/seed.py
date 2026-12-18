from datetime import date
from decimal import Decimal

import click
from flask.cli import with_appcontext

from .auth.services.lozinka import hesiraj_lozinku
from .extensions import db
from .models import (
    DodatnoOznacava, Korisnik, Lokacija, Oznaka, PripadaLokaciji, Riba,
)
from .models.enums import (
    DobaDana, Pol, PreporucenaSezona, TezinaRibolova, TipVode, Uloga,
)


RIBE = [
    'Šaran', 'Štuka', 'Som', 'Smuđ', 'Klen', 'Babuška',
    'Karaš', 'Linjak', 'Mrena', 'Plotica', 'Deverika',
]

OZNAKE = [
    'noćni ribolov', 'besplatno', 
    'pogodno za decu', 'potrebna dozvola'
]

# Ista lozinka za sve test naloge, da se na odbrani lako prijavimo.
TEST_LOZINKA = 'lozinka123'

# (uloga, ime, prezime, email, datum rodjenja, pol)
KORISNICI = [
    (Uloga.ADMIN, 'Ana', 'Admin', 'admin@primer.rs', date(1990, 1, 15), Pol.ZENSKO),
    (Uloga.AUTOR, 'Marko', 'Ilić', 'marko@primer.rs', date(1985, 3, 2), Pol.MUSKO),
    (Uloga.AUTOR, 'Jelena', 'Savić', 'jelena@primer.rs', date(1992, 7, 21), Pol.ZENSKO),
    (Uloga.AUTOR, 'Nikola', 'Perić', 'nikola@primer.rs', date(1979, 11, 9), Pol.MUSKO),
    (Uloga.AUTOR, 'Milica', 'Kovač', 'milica@primer.rs', date(1998, 5, 30), Pol.ZENSKO),
    (Uloga.AUTOR, 'Stefan', 'Lukić', 'stefan@primer.rs', date(1988, 9, 12), Pol.MUSKO),
    (Uloga.AUTOR, 'Ivana', 'Tomić', 'ivana@primer.rs', date(1995, 2, 18), Pol.ZENSKO),
    (Uloga.RIBOLOVAC, 'Petar', 'Jović', 'petar@primer.rs', date(2000, 4, 4), Pol.MUSKO),
    (Uloga.RIBOLOVAC, 'Sara', 'Babić', 'sara@primer.rs', date(2001, 12, 25), Pol.ZENSKO),
    (Uloga.RIBOLOVAC, 'Luka', 'Simić', 'luka@primer.rs', date(1993, 6, 7), Pol.MUSKO),
    (Uloga.RIBOLOVAC, 'Maja', 'Nikolić', 'maja@primer.rs', date(1999, 8, 14), Pol.ZENSKO),
]

# Kljucevi 'autor', 'ribe' i 'oznake' nisu kolone tabele lokacija;
# po njima se traze id-jevi u drugim tabelama.
LOKACIJE = [
    {
        'naziv': 'Dunav kod Banatske Palanke',
        'geo_sirina': Decimal('44.840000'),
        'geo_duzina': Decimal('21.340000'),
        'tip_vode': TipVode.REKA,
        'preporucena_sezona': PreporucenaSezona.LETO,
        'doba_dana': DobaDana.JUTRO,
        'tezina_ribolova': TezinaRibolova.SREDNJI,
        'broj_ribolovaca': 2,
        'preporuceno_trajanje_izleta_u_satima': 6,
        'oprema_i_mamci': 'Feeder štap, gliste i crvi',
        'autor': 'marko@primer.rs',
        'ribe': ['Som', 'Šaran', 'Smuđ'],
        'oznake': ['noćni ribolov', 'potrebna dozvola'],
    },
    {
        'naziv': 'Tisa kod Sente',
        'geo_sirina': Decimal('45.927000'),
        'geo_duzina': Decimal('20.090000'),
        'tip_vode': TipVode.REKA,
        'preporucena_sezona': PreporucenaSezona.JESEN,
        'doba_dana': DobaDana.VECE,
        'tezina_ribolova': TezinaRibolova.NAPREDNI,
        'broj_ribolovaca': 2,
        'preporuceno_trajanje_izleta_u_satima': 8,
        'oprema_i_mamci': 'Spining štap, varalice',
        'autor': 'marko@primer.rs',
        'ribe': ['Smuđ', 'Štuka'],
        'oznake': ['potrebna dozvola'],
    },
    {
        'naziv': 'Srebrno jezero',
        'geo_sirina': Decimal('44.757000'),
        'geo_duzina': Decimal('21.385000'),
        'tip_vode': TipVode.JEZERO,
        'preporucena_sezona': PreporucenaSezona.LETO,
        'doba_dana': DobaDana.JUTRO,
        'tezina_ribolova': TezinaRibolova.POCETNIK,
        'broj_ribolovaca': 4,
        'preporuceno_trajanje_izleta_u_satima': 5,
        'oprema_i_mamci': 'Štap na plovak, kukuruz',
        'autor': 'jelena@primer.rs',
        'ribe': ['Šaran', 'Babuška'],
        'oznake': ['pogodno za decu', 'potrebna dozvola'],
    },
    {
        'naziv': 'Belocrkvanska jezera',
        'geo_sirina': Decimal('44.897000'),
        'geo_duzina': Decimal('21.417000'),
        'tip_vode': TipVode.SLJUNCARA,
        'preporucena_sezona': PreporucenaSezona.PROLECE,
        'doba_dana': DobaDana.DAN,
        'tezina_ribolova': TezinaRibolova.SREDNJI,
        'broj_ribolovaca': 3,
        'preporuceno_trajanje_izleta_u_satima': 7,
        'oprema_i_mamci': 'Feeder štap, boile',
        'autor': 'nikola@primer.rs',
        'ribe': ['Šaran', 'Linjak', 'Karaš'],
        'oznake': ['noćni ribolov'],
    },
    {
        'naziv': 'Kanal DTD kod Vrbasa',
        'geo_sirina': Decimal('45.571000'),
        'geo_duzina': Decimal('19.640000'),
        'tip_vode': TipVode.KANAL,
        'preporucena_sezona': PreporucenaSezona.PROLECE,
        'doba_dana': DobaDana.JUTRO,
        'tezina_ribolova': TezinaRibolova.POCETNIK,
        'broj_ribolovaca': 2,
        'preporuceno_trajanje_izleta_u_satima': 4,
        'oprema_i_mamci': 'Štap na plovak, gliste',
        'autor': 'milica@primer.rs',
        'ribe': ['Babuška', 'Karaš', 'Plotica'],
        'oznake': ['besplatno', 'pogodno za decu'],
    },
    {
        'naziv': 'Drina kod Ljubovije',
        'geo_sirina': Decimal('44.189000'),
        'geo_duzina': Decimal('19.377000'),
        'tip_vode': TipVode.REKA,
        'preporucena_sezona': PreporucenaSezona.LETO,
        'doba_dana': DobaDana.VECE,
        'tezina_ribolova': TezinaRibolova.NAPREDNI,
        'broj_ribolovaca': 2,
        'preporuceno_trajanje_izleta_u_satima': 6,
        'oprema_i_mamci': 'Spining štap, male varalice',
        'autor': 'stefan@primer.rs',
        'ribe': ['Klen', 'Mrena'],
        'oznake': ['potrebna dozvola'],
    },
    {
        'naziv': 'Vlasinsko jezero',
        'geo_sirina': Decimal('42.713000'),
        'geo_duzina': Decimal('22.344000'),
        'tip_vode': TipVode.JEZERO,
        'preporucena_sezona': PreporucenaSezona.JESEN,
        'doba_dana': DobaDana.DAN,
        'tezina_ribolova': TezinaRibolova.SREDNJI,
        'broj_ribolovaca': 3,
        'preporuceno_trajanje_izleta_u_satima': 8,
        'oprema_i_mamci': 'Spining štap, silikonci',
        'autor': 'ivana@primer.rs',
        'ribe': ['Štuka', 'Klen'],
        'oznake': ['potrebna dozvola'],
    },
    {
        'naziv': 'Sava kod Šapca',
        'geo_sirina': Decimal('44.766000'),
        'geo_duzina': Decimal('19.700000'),
        'tip_vode': TipVode.REKA,
        'preporucena_sezona': PreporucenaSezona.CELA_GODINA,
        'doba_dana': DobaDana.NOC,
        'tezina_ribolova': TezinaRibolova.SREDNJI,
        'broj_ribolovaca': 2,
        'preporuceno_trajanje_izleta_u_satima': 10,
        'oprema_i_mamci': 'Dubinski štap, živa riba',
        'autor': 'ivana@primer.rs',
        'ribe': ['Som', 'Deverika'],
        'oznake': ['noćni ribolov', 'besplatno'],
    },
]


def dodaj_stavke(Model, vrste):
    """Add initial data to the database."""

    for vrsta in vrste:
        upit = db.select(Model).where(Model.vrsta == vrsta)
        postojeca = db.session.scalar(upit)

        if postojeca is None:
            db.session.add(Model(vrsta=vrsta))


def dodaj_korisnike():
    """Dodaje test korisnike koji jos ne postoje (provera po emailu)."""

    for uloga, ime, prezime, email, datum_rodjenja, pol in KORISNICI:
        upit = db.select(Korisnik).where(Korisnik.email == email)
        postojeci = db.session.scalar(upit)

        if postojeci is None:
            korisnik = Korisnik(
                uloga=uloga,
                ime=ime,
                prezime=prezime,
                email=email,
                datum_rodjenja=datum_rodjenja,
                pol=pol,
                lozinka=hesiraj_lozinku(TEST_LOZINKA),
                drzava='Srbija',
                ulica='Dunavska',
                broj='1',
            )
            db.session.add(korisnik)


def dodaj_lokacije():
    """Dodaje test lokacije sa ribama i oznakama (provera po nazivu)."""

    for stavka in LOKACIJE:
        upit = db.select(Lokacija).where(Lokacija.naziv == stavka['naziv'])
        if db.session.scalar(upit) is not None:
            continue

        podaci = dict(stavka)  # kopija, da lista LOKACIJE ostane cela
        email = podaci.pop('autor')
        ribe = podaci.pop('ribe')
        oznake = podaci.pop('oznake')

        upit = db.select(Korisnik.id).where(Korisnik.email == email)
        id_autora = db.session.scalars(upit).one()

        lokacija = Lokacija(**podaci, id_korisnika_objave=id_autora)
        db.session.add(lokacija)
        db.session.flush()  # posle ovoga lokacija.id ima vrednost

        for vrsta in ribe:
            upit = db.select(Riba.id).where(Riba.vrsta == vrsta)
            id_ribe = db.session.scalars(upit).one()
            db.session.add(PripadaLokaciji(id_ribe=id_ribe, id_lokacije=lokacija.id))

        for vrsta in oznake:
            upit = db.select(Oznaka.id).where(Oznaka.vrsta == vrsta)
            id_oznake = db.session.scalars(upit).one()
            db.session.add(DodatnoOznacava(id_oznake=id_oznake, id_lokacije=lokacija.id))


@click.command('seed')
@with_appcontext
def seed():
    """Seed the database with initial data."""
    click.echo("Seeding the database with initial data...")

    dodaj_stavke(Riba, RIBE)
    dodaj_stavke(Oznaka, OZNAKE)
    dodaj_korisnike()
    dodaj_lokacije()
    db.session.commit()

