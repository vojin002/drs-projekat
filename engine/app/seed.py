import click
from flask.cli import with_appcontext
from .extensions import db
from .models import Riba, Oznaka


RIBE = [
    'Šaran', 'Štuka', 'Som', 'Smuđ', 'Klen', 'Babuška',
    'Karaš', 'Linjak', 'Mrena', 'Plotica', 'Deverika',
]

OZNAKE = [
    'noćni ribolov', 'besplatno', 
    'pogodno za decu', 'potrebna dozvola'
]

    
def dodaj_stavke(Model, vrste):
    """Add initial data to the database."""

    for vrsta in vrste:
        upit = db.select(Model).where(Model.vrsta == vrsta)
        postojeca = db.session.scalar(upit)

        if postojeca is None:
            db.session.add(Model(vrsta=vrsta))


@click.command('seed')
@with_appcontext
def seed():
    """Seed the database with initial data."""
    click.echo("Seeding the database with initial data...")

    dodaj_stavke(Riba, RIBE)
    dodaj_stavke(Oznaka, OZNAKE)
    db.session.commit()

