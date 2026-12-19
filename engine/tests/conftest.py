"""Zajednički fixture-i.

Baza: posebna MySQL baza iz TEST_DATABASE_URL (ime mora da se završava na _test),
šema se pravi Alembic migracijama. Redis: fakeredis.
"""
from datetime import date
from pathlib import Path

import fakeredis
import pytest
from flask import Blueprint, jsonify
from flask_migrate import upgrade
from sqlalchemy import text
from sqlalchemy.engine import make_url

from app import create_app
from app.auth.dekoratori import uloga_potrebna
from app.auth.services.lozinka import hesiraj_lozinku
from app.auth.services.tokeni import napravi_token
from app.config import TestConfig
from app.extensions import db, redis_klijent
from app.models import Korisnik
from app.models.enums import Pol, Uloga
from app.mejl import posalji_mejl
from app.slike.servis import fajl_iz_zahteva, sacuvaj_sliku

MIGRACIJE = str(Path(__file__).resolve().parent.parent / 'migrations')
LOZINKA = 'tajna-lozinka-123'


def _proveri_test_bazu():
    url = TestConfig.SQLALCHEMY_DATABASE_URI
    if not url:
        pytest.exit('TEST_DATABASE_URL nije podešen u engine/.env.', returncode=1)
    ime_baze = make_url(url).database or ''
    if not ime_baze.endswith('_test'):
        pytest.exit(f'Testovi odbijaju bazu "{ime_baze}": ime mora da se završava na _test.', returncode=1)


def _isprazni_bazu():
    with db.engine.begin() as veza:
        veza.execute(text('SET FOREIGN_KEY_CHECKS = 0'))
        tabele = [red[0] for red in veza.execute(text('SHOW TABLES'))]
        for tabela in tabele:
            veza.execute(text(f'DROP TABLE `{tabela}`'))
        veza.execute(text('SET FOREIGN_KEY_CHECKS = 1'))


def _pomocne_rute():
    """Rute samo za testove dekoratora uloga."""
    bp = Blueprint('test_pomocne', __name__, url_prefix='/api/test')

    @bp.get('/admin')
    @uloga_potrebna(Uloga.ADMIN)
    def samo_admin():
        return jsonify({'ok': True})

    @bp.get('/autor-ili-admin')
    @uloga_potrebna(Uloga.AUTOR, Uloga.ADMIN)
    def autor_ili_admin():
        return jsonify({'ok': True})

    @bp.post('/slika')
    def otpremi_sliku():
        return jsonify({'putanja': sacuvaj_sliku(fajl_iz_zahteva())}), 201

    @bp.post('/mejl')
    def mejl():
        predat = posalji_mejl('primalac@primer.rs', 'Naslov', 'Tekst')
        return jsonify({'predat': predat}), 200

    return bp


@pytest.fixture(scope='session')
def app():
    _proveri_test_bazu()
    app = create_app(TestConfig)
    app.register_blueprint(_pomocne_rute())
    with app.app_context():
        _isprazni_bazu()
        upgrade(directory=MIGRACIJE)
    yield app


@pytest.fixture(autouse=True)
def lazni_redis(app):
    pravi = redis_klijent.klijent
    redis_klijent.klijent = fakeredis.FakeRedis(decode_responses=True)
    yield redis_klijent.klijent
    redis_klijent.klijent = pravi


@pytest.fixture(autouse=True)
def upload_folder(app, tmp_path):
    """Svaki test ima svoj privremeni folder za slike; engine/uploads se ne dira."""
    staro = app.config['UPLOAD_FOLDER']
    folder = tmp_path / 'uploads'
    app.config['UPLOAD_FOLDER'] = str(folder)
    yield folder
    app.config['UPLOAD_FOLDER'] = staro


@pytest.fixture(autouse=True)
def app_kontekst(app):
    with app.app_context():
        yield
        db.session.rollback()
        for tabela in reversed(db.metadata.sorted_tables):
            db.session.execute(tabela.delete())
        db.session.commit()
        db.session.remove()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def napravi_korisnika():
    brojac = {'n': 0}

    def _napravi(uloga=Uloga.RIBOLOVAC, email=None, lozinka=LOZINKA):
        brojac['n'] += 1
        korisnik = Korisnik(
            ime='Pera',
            prezime='Perić',
            email=email or f'korisnik{brojac["n"]}@primer.rs',
            lozinka=hesiraj_lozinku(lozinka),
            datum_rodjenja=date(1990, 5, 17),
            pol=Pol.MUSKO,
            drzava='Srbija',
            ulica='Dunavska',
            broj='12a',
            uloga=uloga,
        )
        db.session.add(korisnik)
        db.session.commit()
        return korisnik

    return _napravi


@pytest.fixture
def token_za():
    def _token(korisnik):
        return napravi_token(korisnik)
    return _token


def zaglavlje(token):
    return {'Authorization': f'Bearer {token}'}
