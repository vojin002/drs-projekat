from datetime import date, datetime
from decimal import Decimal

import click
from flask.cli import with_appcontext

from .auth.services.lozinka import hesiraj_lozinku
from .extensions import db
from .models import (
    DnevnikUlova, DodatnoOznacava, Komentar, Korisnik, Lokacija, Ocena,
    Omiljena, Oznaka, Pracenje, PripadaLokaciji, Riba, ZahtevZaUlogu,
)
from .models.enums import (
    DobaDana, Pol, PreporucenaSezona, TezinaRibolova, TipVode, Uloga,
    ZahtevStatus,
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
        'koraci_tehnika': 'Zabaci dubinski štap uz ivicu struje i sačekaj ubod uz upaljenu svetlost na vrhu štapa. Mamac menjaj na sat vremena. Za soma koristi jače predvezove.',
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
        'koraci_tehnika': 'Vodi varalicu polako uz obalu i oko potopljenog drveća. Smuđ najčešće udara pri samom dnu, pa pusti varalicu da potone pre vođenja.',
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
        'koraci_tehnika': 'Postavi plovak tako da mamac stoji tik iznad dna. Povremeno dobaci šaku kukuruza na isto mesto. Za početnike je dovoljan jedan štap.',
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
        'koraci_tehnika': 'Dobaci feeder sa hranjivom smešom na istu tačku više puta zaredom da se napravi mesto za hranjenje. Boile ostavi preko noći.',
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
        'koraci_tehnika': 'Pecaj kratkim štapom uz trsku, na dubini od jednog do dva metra. Hrani sitno i često, a ubod prepoznaj po lakom pomeranju plovka.',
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
        'koraci_tehnika': 'Pecaj niz vodu spiningom i male varalice vodi preko brzaka. Klen je najaktivniji uveče, na mestima gde se brza voda smiruje.',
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
        'koraci_tehnika': 'Šetaj uz obalu i bacaj silikonce oko trske i potopljenog rastinja. Vodi mamac sa kratkim pauzama, jer štuka često napada baš tada.',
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
        'koraci_tehnika': 'Postavi dubinski štap sa živom ribom ili crvima na dno, izvan glavne struje. Noću koristi svetleći signalizator uboda.',
        'autor': 'ivana@primer.rs',
        'ribe': ['Som', 'Deverika'],
        'oznake': ['noćni ribolov', 'besplatno'],
    },
]

# Odluku donosi ovaj admin.
ADMIN_EMAIL = 'admin@primer.rs'

# (email, status, razlog odbijanja, datum slanja, datum odluke)
ZAHTEVI = [
    ('marko@primer.rs', ZahtevStatus.ODOBREN, None,
     datetime(2026, 11, 2, 10, 0), datetime(2026, 11, 3, 9, 30)),
    ('luka@primer.rs', ZahtevStatus.ODBIJEN, 'Profil nije dovoljno popunjen.',
     datetime(2026, 11, 20, 18, 15), datetime(2026, 11, 21, 8, 45)),
    ('petar@primer.rs', ZahtevStatus.NA_CEKANJU, None,
     datetime(2026, 12, 14, 12, 0), None),
    ('sara@primer.rs', ZahtevStatus.NA_CEKANJU, None,
     datetime(2026, 12, 16, 20, 30), None),
]

# Kraci nazivi lokacija, da liste ispod budu citljivije.
DUNAV = 'Dunav kod Banatske Palanke'
TISA = 'Tisa kod Sente'
SREBRNO = 'Srebrno jezero'
BELA_CRKVA = 'Belocrkvanska jezera'
KANAL = 'Kanal DTD kod Vrbasa'
DRINA = 'Drina kod Ljubovije'
VLASINA = 'Vlasinsko jezero'
SAVA = 'Sava kod Šapca'

# (email, lokacija, ocena). Proseci po autorima su namerno razliciti,
# da izvestaj "top 5 autora" ima jasan redosled.
OCENE = [
    ('petar@primer.rs', DUNAV, 5), ('sara@primer.rs', DUNAV, 5), ('luka@primer.rs', DUNAV, 5),
    ('petar@primer.rs', TISA, 5), ('maja@primer.rs', TISA, 5),
    ('sara@primer.rs', SREBRNO, 5), ('maja@primer.rs', SREBRNO, 4),
    ('petar@primer.rs', BELA_CRKVA, 4), ('luka@primer.rs', BELA_CRKVA, 4),
    ('sara@primer.rs', KANAL, 4), ('maja@primer.rs', KANAL, 3),
    ('luka@primer.rs', DRINA, 3), ('petar@primer.rs', DRINA, 3),
    ('maja@primer.rs', VLASINA, 3), ('sara@primer.rs', VLASINA, 2),
    ('luka@primer.rs', SAVA, 2), ('petar@primer.rs', SAVA, 3),
]

# (email, lokacija). Razlicit broj po lokaciji, za listu popularnih.
OMILJENE = [
    ('petar@primer.rs', DUNAV), ('sara@primer.rs', DUNAV),
    ('luka@primer.rs', DUNAV), ('maja@primer.rs', DUNAV),
    ('petar@primer.rs', SREBRNO), ('sara@primer.rs', SREBRNO), ('maja@primer.rs', SREBRNO),
    ('luka@primer.rs', TISA), ('petar@primer.rs', TISA),
    ('sara@primer.rs', BELA_CRKVA),
]

# (email, lokacija) - ko prati lokaciju i dobija obavestenje o novom ulovu
PRACENJA = [
    ('petar@primer.rs', DUNAV), ('sara@primer.rs', DUNAV),
    ('maja@primer.rs', SREBRNO), ('luka@primer.rs', TISA),
]

# (email, lokacija, naslov, tekst)
KOMENTARI = [
    ('petar@primer.rs', DUNAV, 'Odlično mesto', 'Som je radio celo veče.'),
    ('sara@primer.rs', DUNAV, 'Lak pristup', 'Ima gde da se parkira uz obalu.'),
    ('maja@primer.rs', SREBRNO, 'Za porodicu', 'Deci je bilo zanimljivo, obala je uređena.'),
    ('luka@primer.rs', TISA, 'Jaka struja', 'Ponesite teža olova.'),
    ('petar@primer.rs', SAVA, 'Slab dan', 'Bez ijednog udarca do ponoći.'),
]

# (email, lokacija, riba, tezina u kg, duzina u cm, datum ulova)
ULOVI = [
    ('petar@primer.rs', DUNAV, 'Som', '18.50', '132.00', datetime(2026, 7, 12, 22, 10)),
    ('sara@primer.rs', DUNAV, 'Šaran', '7.20', '68.00', datetime(2026, 8, 3, 6, 45)),
    ('marko@primer.rs', DUNAV, 'Smuđ', '3.10', '61.00', datetime(2026, 9, 15, 7, 20)),
    ('maja@primer.rs', SREBRNO, 'Šaran', '5.40', '62.00', datetime(2026, 6, 20, 5, 50)),
    ('petar@primer.rs', SREBRNO, 'Babuška', '0.90', '31.00', datetime(2026, 6, 21, 9, 0)),
    ('luka@primer.rs', BELA_CRKVA, 'Šaran', '9.80', '76.00', datetime(2026, 5, 9, 14, 30)),
    ('sara@primer.rs', BELA_CRKVA, 'Linjak', '1.60', '42.00', datetime(2026, 5, 10, 11, 15)),
    ('maja@primer.rs', BELA_CRKVA, 'Šaran', '4.30', '55.00', datetime(2026, 5, 24, 8, 5)),
    ('luka@primer.rs', TISA, 'Štuka', '6.70', '94.00', datetime(2026, 10, 4, 17, 40)),
    ('petar@primer.rs', KANAL, 'Karaš', '0.60', '27.00', datetime(2026, 4, 18, 7, 0)),
    ('sara@primer.rs', DRINA, 'Klen', '1.90', '45.00', datetime(2026, 8, 22, 19, 25)),
    ('maja@primer.rs', VLASINA, 'Štuka', '4.80', '83.00', datetime(2026, 10, 17, 12, 0)),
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
        postojeca = db.session.scalar(upit)
        if postojeca is not None:
            # Lokacija je napravljena pre nego sto je tehnika postala obavezna.
            if postojeca.koraci_tehnika is None:
                postojeca.koraci_tehnika = stavka['koraci_tehnika']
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


def dodaj_zahteve():
    """Dodaje zahteve za ulogu autora (provera po korisniku)."""

    upit = db.select(Korisnik.id).where(Korisnik.email == ADMIN_EMAIL)
    id_admina = db.session.scalars(upit).one()

    for email, status, razlog, poslat, odlucen in ZAHTEVI:
        upit = db.select(Korisnik.id).where(Korisnik.email == email)
        id_korisnika = db.session.scalars(upit).one()

        upit = db.select(ZahtevZaUlogu).where(ZahtevZaUlogu.id_korisnika == id_korisnika)
        if db.session.scalars(upit).first() is not None:
            continue

        zahtev = ZahtevZaUlogu(
            id_korisnika=id_korisnika,
            zahtev_status=status,
            razlog_odbijanja=razlog,
            datum_slanja=poslat,
            datum_odluke=odlucen,
            # zahtev na cekanju jos nema admina
            id_admina=None if status is ZahtevStatus.NA_CEKANJU else id_admina,
        )
        db.session.add(zahtev)


def postoji(Model, **uslovi):
    """Da li u tabeli vec postoji red sa ovim vrednostima."""
    upit = db.select(Model).filter_by(**uslovi)
    return db.session.scalars(upit).first() is not None


def dodaj_aktivnosti():
    """Dodaje ocene, omiljene, pracenja, komentare i ulove."""

    # Recnici za brzo nalazenje id-jeva, npr. korisnici['petar@primer.rs']
    korisnici = dict(db.session.execute(db.select(Korisnik.email, Korisnik.id)).all())
    lokacije = dict(db.session.execute(db.select(Lokacija.naziv, Lokacija.id)).all())
    ribe = dict(db.session.execute(db.select(Riba.vrsta, Riba.id)).all())

    for email, naziv, vrednost in OCENE:
        veza = {'id_korisnika': korisnici[email], 'id_lokacije': lokacije[naziv]}
        if not postoji(Ocena, **veza):
            db.session.add(Ocena(vrednost=vrednost, **veza))

    for Model, parovi in ((Omiljena, OMILJENE), (Pracenje, PRACENJA)):
        for email, naziv in parovi:
            veza = {'id_korisnika': korisnici[email], 'id_lokacije': lokacije[naziv]}
            if not postoji(Model, **veza):
                db.session.add(Model(**veza))

    for email, naziv, naslov, tekst in KOMENTARI:
        veza = {'id_korisnika': korisnici[email], 'id_lokacije': lokacije[naziv]}
        if not postoji(Komentar, naslov=naslov, **veza):
            db.session.add(Komentar(naslov=naslov, tekst=tekst, **veza))

    for email, naziv, vrsta, tezina, duzina, datum in ULOVI:
        veza = {'id_korisnika': korisnici[email], 'id_lokacije': lokacije[naziv]}
        if not postoji(DnevnikUlova, datum_ulova=datum, **veza):
            db.session.add(DnevnikUlova(
                id_ribe=ribe[vrsta],
                tezina=Decimal(tezina),
                duzina=Decimal(duzina),
                datum_ulova=datum,
                **veza,
            ))


@click.command('seed')
@with_appcontext
def seed():
    """Seed the database with initial data."""
    click.echo("Seeding the database with initial data...")

    dodaj_stavke(Riba, RIBE)
    dodaj_stavke(Oznaka, OZNAKE)
    dodaj_korisnike()
    dodaj_lokacije()
    dodaj_zahteve()
    dodaj_aktivnosti()
    db.session.commit()
    click.echo('Gotovo.')

